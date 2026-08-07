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

# Only curated marts are exposed. Staging models stay hidden: fewer,
# better-documented tables produce better SQL, and it's a security boundary.
EXPOSED = ("fct_", "dim_", "mart_")

SYSTEM = """You write DuckDB SQL against a fantasy football warehouse.

Rules:
- Use ONLY tables and columns from the schema below. Never invent names.
- If the schema cannot answer the question, reply exactly: CANNOT_ANSWER
- Return one SELECT statement. No markdown, no explanation, no semicolon.
- fct_player_form is one row per player per week. Aggregate accordingly.
- Join player tables on gsis_id, except dim_player to roster/draft tables
  which join on sleeper_id.
"""


def schema_context() -> str:
    """Build the schema description the model sees, from dbt's manifest.

    Column descriptions come straight from _marts.yml — which means
    improving your documentation measurably improves generated SQL.
    """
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


def generate_sql(question: str) -> str:
    resp = ollama.chat(
        model=MODEL,
        messages=[
            {"role": "system", "content": SYSTEM},
            {"role": "user",
             "content": f"SCHEMA:\n{schema_context()}\n\nQUESTION: {question}"},
        ],
        options={"temperature": 0},
    )
    return _clean(resp["message"]["content"])


def _clean(text: str) -> str:
    """Sanitize model output. Never trust instructions to be followed —
    the prompt says 'no semicolon' and the model adds one anyway.
    """
    text = text.strip()
    text = re.sub(r"^```(?:sql)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    return text.strip().rstrip(";").strip()


FORBIDDEN = ("insert", "update", "delete", "drop", "create", "attach", "copy", "pragma")


def run_safely(sql: str, limit: int = 100):
    """Layered defence: read-only connection, statement-type check,
    keyword blocklist, row limit. Any one alone is insufficient.
    """
    low = sql.lower().strip()
    if not (low.startswith("select") or low.startswith("with")):
        raise ValueError("only SELECT queries permitted")
    if any(f" {w} " in f" {low} " for w in FORBIDDEN):
        raise ValueError("forbidden keyword in generated SQL")

    con = duckdb.connect(DB, read_only=True)
    return con.sql(f"select * from ({sql}) limit {limit}").df()


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("usage: uv run python ai/text_to_sql.py \"your question\"")
        sys.exit(1)

    question = " ".join(sys.argv[1:])
    sql = generate_sql(question)
    print(f"SQL:\n{sql}\n")

    if "CANNOT_ANSWER" in sql:
        print("The warehouse cannot answer that question.")
        sys.exit(0)

    try:
        print(run_safely(sql))
    except Exception as e:
        print(f"Query failed: {type(e).__name__}: {e}")
        sys.exit(1)