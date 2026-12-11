import csv
import io
import json
import re
from collections import OrderedDict
from typing import Any

PIVOT_MAX_VALUES = 8
PIVOT_MIN_FILL = 0.9
GROUP_MIN_RUN = 3
PREFIX_STOPS = "-/ _:."


def _line(values: list[str]) -> str:
    buffer = io.StringIO()
    csv.writer(buffer, lineterminator="").writerow(values)
    return buffer.getvalue()


def _shared_prefix(values: list[str]) -> str:
    if not values or any(v == "" for v in values):
        return ""
    prefix = values[0]
    for value in values[1:]:
        while not value.startswith(prefix):
            prefix = prefix[:-1]
        if not prefix:
            return ""
    cut = max((i + 1 for i, ch in enumerate(prefix) if ch in PREFIX_STOPS), default=0)
    prefix = prefix[:cut]
    return prefix if len(prefix) >= 4 and all(len(v) > len(prefix) for v in values) else ""


def _is_number(value: str) -> bool:
    if value == "":
        return True
    try:
        float(value)
    except ValueError:
        return False
    return True


def _note_value(value: str) -> str:
    plain = value and value == value.strip() and not any(ch in value for ch in ',="')
    return value if plain else json.dumps(value)


def encode_lines(csv_text: str) -> list[str]:
    parsed = list(csv.reader(io.StringIO(csv_text)))
    if len(parsed) < 2:
        return [csv_text]
    cols, data = list(parsed[0]), [list(r) for r in parsed[1:]]
    notes: list[str] = []

    const = [i for i, _ in enumerate(cols) if len({r[i] for r in data}) == 1 and len(data) > 1]
    if const:
        notes.append("every row has: " + ", ".join(f"{cols[i]}={_note_value(data[0][i])}" for i in const))
        keep = [i for i in range(len(cols)) if i not in const]
        cols = [cols[i] for i in keep]
        data = [[r[i] for i in keep] for r in data]

    numeric = [all(_is_number(r[i]) for r in data) for i in range(len(cols))]
    for i, col in enumerate(cols):
        if not numeric[i] and (prefix := _shared_prefix([r[i] for r in data])):
            notes.append(f'{col} values all start with "{prefix}" (written without it)')
            for r in data:
                r[i] = r[i][len(prefix) :]

    measures = [i for i in range(len(cols)) if numeric[i]]
    best = None
    # A blank measure cell after pivoting would read the same as a missing row.
    has_blank_measure = any(r[m] == "" for r in data for m in measures)
    for p in (i for i in range(len(cols)) if not numeric[i] and not has_blank_measure):
        pivot_values = list(OrderedDict.fromkeys(r[p] for r in data))
        if not measures or not 2 <= len(pivot_values) <= PIVOT_MAX_VALUES:
            continue
        index = [i for i in range(len(cols)) if i != p and i not in measures]
        keys = list(OrderedDict.fromkeys(tuple(r[i] for i in index) for r in data))
        if len({(tuple(r[i] for i in index), r[p]) for r in data}) != len(data):
            continue
        if len(data) / (len(keys) * len(pivot_values)) < PIVOT_MIN_FILL:
            continue
        cells = len(keys) * (len(index) + len(pivot_values) * len(measures))
        if cells < len(data) * len(cols) and (best is None or cells < best[0]):
            best = (cells, p, pivot_values, index, keys)
    if best:
        _, p, pivot_values, index, keys = best
        by_key = {(tuple(r[i] for i in index), r[p]): r for r in data}
        if len(measures) == 1:
            new_cols = [cols[i] for i in index] + pivot_values
            notes.append(f"columns {', '.join(pivot_values)} are {cols[p]} values; each cell is {cols[measures[0]]}")
        else:
            new_cols = [cols[i] for i in index] + [f"{cols[m]}@{v}" for v in pivot_values for m in measures]
            notes.append(f"a column named measure@X means that measure where {cols[p]}=X")
        rows = []
        for key in keys:
            row = list(key)
            for value in pivot_values:
                source = by_key.get((key, value))
                row += [source[m] if source else "" for m in measures]
            rows.append(row)
        cols, data = new_cols, rows

    runs = [data[0][0]]
    for r in data[1:]:
        if r[0] != runs[-1]:
            runs.append(r[0])
    grouped = len(runs) == len(set(runs)) and len(data) / len(runs) >= GROUP_MIN_RUN and len(cols) > 1
    if grouped:
        notes.append(f'rows are grouped under "## {cols[0]}" headings')

    out = [f"# {note}" for note in notes]
    if grouped:
        out.append(_line(cols[1:]))
        current: Any = None
        for r in data:
            if r[0] != current:
                out.append(f"## {r[0]}")
                current = r[0]
            out.append(_line(r[1:]))
    else:
        out.append(_line(cols))
        out.extend(_line(r) for r in data)
    return out


def encode_table(csv_text: str) -> str:
    return "\n".join(encode_lines(csv_text))


def encode_records(records: list[dict[str, Any]]) -> str:
    if not records:
        return ""
    columns = list(OrderedDict.fromkeys(k for r in records for k in r))
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(columns)
    writer.writerows(["" if r.get(c) is None else r.get(c) for c in columns] for r in records)
    return encode_table(buffer.getvalue())


def decode_table(text: str) -> tuple[list[str], list[list[str]]]:
    lines = text.split("\n")
    const, prefixes, pivot, grouped = [], {}, None, None
    body = []
    for ln in lines:
        if ln.startswith("# every row has: "):
            const = [[k, json.loads(q) if q else v] for k, q, v in re.findall(r'([^=,]+?)=(?:("(?:[^"\\]|\\.)*")|([^,]*))(?:, |$)', ln[len("# every row has: "):])]
        elif ln.startswith("# ") and " values all start with \"" in ln:
            col, rest = ln[2:].split(" values all start with \"", 1)
            prefixes[col] = rest.split("\" (written", 1)[0]
        elif ln.startswith("# columns ") and " values; each cell is " in ln:
            vals, rest = ln[len("# columns "):].split(" are ", 1)
            pcol, meas = rest.split(" values; each cell is ")
            pivot = ("single", pcol, meas, vals.split(", "))
        elif ln.startswith("# a column named measure@X means that measure where "):
            pivot = ("multi", ln.split("where ", 1)[1].split("=X")[0])
        elif ln.startswith("# rows are grouped under"):
            grouped = ln.split("\"## ", 1)[1].removesuffix("\" headings")
        elif ln.startswith("# "):
            continue
        else:
            body.append(ln)
    hdr = next(csv.reader([body[0]]))
    rows, group_val = [], None
    for ln in body[1:]:
        if ln.startswith("## "):
            group_val = ln[3:]
            continue
        r = next(csv.reader([ln]))
        rows.append(([group_val] if grouped else []) + r)
    cols = ([grouped] if grouped else []) + hdr
    if pivot and pivot[0] == "single":
        _, pcol, meas, pvals = pivot
        idx = cols[: len(cols) - len(pvals)]
        out_cols = idx + [pcol, meas]
        out = [r[: len(idx)] + [v, r[len(idx) + j]] for r in rows for j, v in enumerate(pvals) if r[len(idx) + j] != ""]
        cols, rows = out_cols, out
    elif pivot:
        pcol = pivot[1]
        idx = [c for c in cols if "@" not in c]
        wide = [c for c in cols if "@" in c]
        meas = list(OrderedDict.fromkeys(c.split("@", 1)[0] for c in wide))
        pvals = list(OrderedDict.fromkeys(c.split("@", 1)[1] for c in wide))
        out = []
        for r in rows:
            for v in pvals:
                cells = [r[cols.index(f"{m}@{v}")] for m in meas]
                if any(x != "" for x in cells):
                    out.append(r[: len(idx)] + [v] + cells)
        cols, rows = idx + [pcol] + meas, out
    for c, p in prefixes.items():
        i = cols.index(c)
        for r in rows:
            r[i] = p + r[i]
    for c, v in const:
        cols.append(c)
        for r in rows:
            r.append(v)
    return cols, rows
