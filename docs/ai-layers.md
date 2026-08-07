# Local text-to-SQL layer

## Design

A local model (Ollama, qwen2.5-coder:1.5b) generates DuckDB SQL against the
marts layer. Schema context comes from dbt's `manifest.json`, so the model
sees exactly the tables and column descriptions declared in `_marts.yml`.
Staging models are hidden — curated exposure improves output and limits blast
radius.

Runs on-device: the warehouse holds league data and this runs on a schedule,
so an on-device model means no API bill and no key in cron.

## Guardrails

Layered, because any one alone is insufficient:
read-only connection · statement-type check · keyword blocklist · row limit.

## Documentation is a measurable input

Same question, same model, three iterations — only the YAML changed:

| Docs state | Generated SQL |
|---|---|
| 3 of 5 tables `(undocumented)` | Invented a `usage_trend` column that doesn't exist |
| Columns documented | Correct columns, but joined two tables on mismatched keys |
| Table described as flat, "do NOT join" | Correct single-table query |

Three techniques that worked: **negative instructions** ("do NOT join it")
beat positive descriptions; **phrase mapping** (listing how a person might
phrase the question) helps route to the right table; **stating absence**
("contains no id columns") stops the model inventing join keys.