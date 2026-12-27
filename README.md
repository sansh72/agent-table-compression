# table-compress

**Fit more SQL results into your agent’s context window.**

`table-compress` turns CSV or a list of Python dictionaries into compact text an LLM can read directly. It writes repeated values once and explains the shortcuts inline. No extra model call or decoder is needed.

If your agent sends the same 2,000-token table in five requests, that table accounts for 10,000 input tokens across those requests. Compress it once, before it enters the conversation history, and you save tokens on every replay.

## Benchmark results

In our [SQL agent evaluation](paper/paper.pdf), **total input tokens fell 12.5%** (28.50M to 24.93M). Both versions passed 35 of the 40 runs with paired verdicts.

| | Result |
|---|---|
| Fuzzed tables that round-trip exactly | 2,937 / 2,937 |
| Rows a model (Claude Haiku 5.5) rebuilt exactly | 1,019 / 1,019, reading 51% fewer tokens |
| Agent input tokens on a 21-task eval suite | −12.5%, same pass count (35 → 35) |
| Rows that fit under the same size limit | 1.3× to 2.5× more |
| Tables the baseline truncates: follow-up queries | 26 → 0, 33% faster, same accuracy |

## Example

A 48-row table of weekly sales by store and channel:

```
week_start,store,channel,orders,net_sales
2026-09-01,Downtown,web,162,8577.71
2026-09-01,Downtown,app,181,6172.57
2026-09-01,Downtown,phone,98,7552.32
...
```

becomes

```
# week_start values all start with "2026-09-" (written without it)
# a column named measure@X means that measure where week_start=X
# rows are grouped under "## store" headings
channel,orders@01,net_sales@01,orders@08,net_sales@08,...
## Downtown
web,162,8577.71,227,5642.89,...
app,181,6172.57,92,8807.67,...
...
```

46% fewer characters, and `decode_table` rebuilds the original exactly. Run `examples/example.py` to see the full output.

## Four rules

Each fires only when it shortens the table.

| Rule | What it does | Fires when |
|---|---|---|
| Constant | states a single-valued column once | every row has the same value |
| Prefix | states a shared start once (`2026-09-`) | 4+ characters ending at `-/ _:.` |
| Pivot | turns a small column into headers | 2–8 values, unique keys, grid ≥90% full, no blank numbers |
| Grouping | turns a sorted first column into `## headings` | runs of 3+ rows |

## Install

```bash
pip install "git+https://github.com/sansh72/agent-table-compression"
```

No dependencies. Add `[pydantic-ai]` for the Pydantic AI plug-in.

## Use

**Any agent.** Compress a table before returning it from a tool:

```python
from table_compress import encode_table, encode_records

encode_table(csv_text)      # CSV string in, compact text out
encode_records(list_of_dicts)
```

Compress before your tool applies its size limit: that is what lets larger tables arrive whole instead of truncated.

**Pydantic AI.** Compress every table-shaped tool result already in the history:

```python
from pydantic_ai import Agent
from pydantic_ai.capabilities import ProcessHistory
from table_compress.pydantic_ai import compress_tables

agent = Agent(model, capabilities=[ProcessHistory(compress_tables)])
# older Pydantic AI versions: Agent(model, history_processors=[compress_tables])
```

It rewrites tool results that are CSV strings or lists of same-keyed dicts with at least 3 rows, and only when the result is shorter. Output is deterministic, so prompt caching keeps working.

## Check it yourself

```bash
PYTHONPATH=src python bench/fuzz.py       # 2,937 tricky tables, exits non-zero on any mismatch
PYTHONPATH=src python examples/example.py
```

## Limitations

- Tested with Claude Haiku 5.5 only.
- Gains depend on repetition: 77% on long daily series, under 20% on free text or tables with blank cells.
- Very large tables still need truncation or paging.

## License

MIT
