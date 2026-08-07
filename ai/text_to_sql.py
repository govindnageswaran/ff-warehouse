"""Schema-grounded text-to-SQL over the fantasy warehouse.

Local model only. The warehouse holds league data and this runs on a
scheduled job — an on-device model means no API bill and no key in cron.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import duckdb
import ollama

MANIFEST = Path("ff_warehouse/target/manifest.json")
DB = "ff.duckdb"
MODEL = "qwen2.5-coder:1.5b"

EXPOSED = ("fct_", "dim_", "mart_")

SYSTEM = """You write DuckDB SQL against a fantasy football warehouse.

Rules:
- Use ONLY tables and columns from the schema below. Never invent names.
- Return one SELECT statement. No markdown, no explanation, no semicolon.
- Prefer mart_ tables: they are flat and pre-joined. Only join fct_ and dim_
  tables when no mart answers the question.
- When the question is plural ("which players", "which running backs") or uses
  a superlative ("biggest", "highest", "most"), return the top 10 rows, not 1.
- Join player tables on gsis_id, except dim_player to draft tables which join
  on sleeper_id.
- CANNOT_ANSWER is the correct answer more often than you expect. The
  warehouse contains ONLY: current fantasy rankings, weekly player stats
  since 2010, usage trends, and injury designations. It has NO career
  totals, NO championships or awards, NO weather, NO game schedules, NO
  opponent projections, NO Hall of Fame or historical honors. If a question
  needs anything outside that list, reply exactly CANNOT_ANSWER and nothing
  else. Do not guess. Do not substitute a related question you can answer.
Examples of correct refusals:
Q: "How many touchdowns did Mahomes score in his career?"
A: CANNOT_ANSWER
Q: "What is my opponent's projected score?"
A: CANNOT_ANSWER
Q: "Which players won MVP?"
A: CANNOT_ANSWER
"""


def schema_context() -> str:
    """Schema description from dbt's manifest. Column descriptions come from
    _marts.yml, so better documentation measurably improves generated SQL."""
    manifest = json.loads(MANIFEST.read_text())
    blocks = []
    for node in manifest["nodes"].values():
        name = node["name"]
        if not name.startswith(EXPOSED):
            continue
        cols = []
        for col_name, col in node["columns"].items():
            desc = (col.get("description") or "").strip()
            cols.append(f"{col_name} ({desc})" if desc else col_name)
        purpose = (node.get("description") or "").strip() or "no description"
        col_list = ", ".join(cols) or "(undocumented)"
        blocks.append(f"TABLE {name}\n  purpose: {purpose}\n  columns: {col_list}")
    return "\n\n".join(blocks)


def _clean(text: str) -> str:
    """Sanitize output. Never trust instructions to be followed."""
    text = text.strip()
    text = re.sub(r"^```(?:sql)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    return text.strip().rstrip(";").strip()


def generate_sql(question: str) -> str:
    resp = ollama.chat(
        model=MODEL,
        messages=[
            {"role": "system", "content": SYSTEM},
            {"role": "user",
             "content": f"SCHEMA:\n{schema_context()}\n\nQUESTION: {question}"},
        ],
        options={"temperature": 0},
        keep_alive=0,
    )
    return _clean(resp["message"]["content"])


FORBIDDEN = ("insert", "update", "delete", "drop", "create", "attach", "copy", "pragma")


def run_safely(sql: str, limit: int = 100):
    """Layered defence: read-only connection, statement check, keyword
    blocklist, row limit. Any one alone is insufficient."""
    low = sql.lower().strip()
    if not (low.startswith("select") or low.startswith("with")):
        raise ValueError("only SELECT queries permitted")
    if any(f" {w} " in f" {low} " for w in FORBIDDEN):
        raise ValueError("forbidden keyword in generated SQL")
    con = duckdb.connect(DB, read_only=True)
    return con.sql(f"select * from ({sql}) limit {limit}").df()


def ask(question: str):
    """Returns (sql, dataframe, error) so the eval harness can reuse this."""
    sql = generate_sql(question)
    if "CANNOT_ANSWER" in sql:
        return sql, None, None
    try:
        return sql, run_safely(sql), None
    except Exception as e:
        return sql, None, f"{type(e).__name__}: {e}"


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print('usage: uv run python ai/text_to_sql.py "your question"')
        sys.exit(1)

    sql, df, err = ask(" ".join(sys.argv[1:]))
    print(f"SQL:\n{sql}\n")
    if "CANNOT_ANSWER" in sql:
        print("The warehouse cannot answer that question.")
    elif err:
        print(f"Query failed: {err}")
        sys.exit(1)
    else:
        print(df)