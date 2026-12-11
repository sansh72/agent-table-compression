import collections
import csv
import io
import random
import sys

from table_compress import decode_table, encode_table

def table_csv(cols, rows):
    b = io.StringIO(); w = csv.writer(b, lineterminator="\n"); w.writerow(cols); w.writerows(rows); return b.getvalue()

def canon(cols, rows):
    order = sorted(range(len(cols)), key=lambda i: cols[i])
    return sorted(tuple((cols[i], r[i]) for i in order) for r in rows)

NASTY = {
 "commas": lambda r: f"Store {r.randint(1,4)}, CA",
 "quotes": lambda r: f'Joe\'s "Pizza" {r.randint(1,3)}',
 "hash": lambda r: f"## heading-like {r.randint(1,3)}",
 "at": lambda r: f"a@b{r.randint(1,3)}",
 "eq": lambda r: f"k={r.randint(1,3)}, x",
}
def gen(r, nasty, empties):
    stores = [f"Store-{i}" for i in range(r.randint(1,5))]
    plats = r.sample(["web","app","phone","kiosk"], r.randint(1,4))
    weeks = [f"2026-09-{d:02d}" for d in r.sample(range(1,29), r.randint(1,4))]
    rows=[]
    for s in stores:
        for p in plats:
            for w in weeks:
                if r.random()<0.15: continue
                o = "" if empties and r.random()<0.2 else str(r.randint(0,400))
                ns_ = "" if empties and r.random()<0.2 else f"{r.uniform(0,9000):.2f}"
                rows.append([w, s, p, o, ns_])
    cols=["week_start","store","channel","orders","net_sales"]
    if nasty:
        f=NASTY[nasty]; c=r.choice([1,2]); 
        for row in rows: row[c]=f(r)
    if r.random()<0.3:
        cols.append("currency"); [row.append("USD") for row in rows]
    r.shuffle(rows) if r.random()<0.3 else rows.sort(key=lambda x:(x[1],x[0]))
    return cols, rows

res=collections.Counter(); examples={}
for seed in range(3000):
    r=random.Random(seed)
    nasty=r.choice([None,None,None,*NASTY]); empties=r.random()<0.3
    cols,rows=gen(r,nasty,empties)
    if len(rows)<2: continue
    text=encode_table(table_csv(cols,rows))
    kind=f"nasty={nasty} empties={empties}"
    try:
        dc,dr=decode_table(text)
        ok = canon(cols,rows)==canon(dc,dr)
    except Exception as e:
        ok=False
    res[(kind,ok)]+=1
    if not ok and kind not in examples: examples[kind]=(cols,rows[:6],text[:600])
for k in sorted({k for k,_ in res}, key=str):
    print(f"{k:35} ok {res[(k,True)]:4}  broken {res[(k,False)]:4}")
broken = sum(v for (k, ok), v in res.items() if not ok)
print(f"total {sum(res.values())}  broken {broken}")
for k,(c,rw,t) in examples.items():
    print("\n=== example", k); print(t)
sys.exit(1 if broken else 0)
