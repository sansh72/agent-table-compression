import random

from table_compress import decode_table, encode_table

rng = random.Random(7)
lines = ["week_start,store,channel,orders,net_sales"]
for day in ("01", "08", "15", "22"):
    for store in ("Downtown", "Airport", "Harbor", "Uptown"):
        for channel in ("web", "app", "phone"):
            lines.append(f"2026-09-{day},{store},{channel},{rng.randint(80, 320)},{rng.uniform(900, 9000):.2f}")
table = "\n".join(lines)

compact = encode_table(table)
print(compact)
print(f"\n{len(table)} -> {len(compact)} characters ({1 - len(compact) / len(table):.0%} smaller)")

columns, rows = decode_table(compact)
original = sorted(tuple(r.split(",")) for r in lines[1:])
rebuilt = sorted(tuple(row[columns.index(c)] for c in lines[0].split(",")) for row in rows)
print("lossless:", original == rebuilt)
