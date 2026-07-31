"""LiveCodeBench access probe v2 — bypasses the deprecated loading script.

    pip install huggingface_hub
    python lcb_probe.py

The `livecodebench/code_generation_lite` repo still ships a dataset *script*,
which modern `datasets` refuses to run. The underlying data are plain JSONL
files in the same repo, so we fetch those directly. Diagnostic only: prints
the schema, the public/private test formats, and how many problems are
call-based (usable with the existing function-call harness). Writes nothing.
"""
import base64
import json
import pickle
import zlib

from huggingface_hub import hf_hub_download, list_repo_files

REPO = "livecodebench/code_generation_lite"

files = [f for f in list_repo_files(REPO, repo_type="dataset")
         if f.endswith((".jsonl", ".jsonl.gz", ".parquet"))]
print("data files in repo:")
for f in sorted(files):
    print("   ", f)
if not files:
    raise SystemExit("no data files found — inspect the repo layout manually")

# prefer the newest release file (test6 > test5 > ... > test)
target = sorted(files)[-1]
print(f"\ndownloading {target} ...")
path = hf_hub_download(REPO, target, repo_type="dataset")

rows = []
if target.endswith(".parquet"):
    import pyarrow.parquet as pq
    rows = pq.read_table(path).to_pylist()
else:
    opener = __import__("gzip").open if target.endswith(".gz") else open
    with opener(path, "rt") as fh:
        rows = [json.loads(l) for l in fh]

print("n problems:", len(rows))
r = rows[0]
print("fields:", list(r.keys()))
for k in ("question_id", "question_title", "platform", "difficulty",
          "contest_date", "starter_code"):
    if k in r:
        print(f"{k}: {str(r[k])[:120]}")
print("metadata:", str(r.get("metadata"))[:200])

pub = r.get("public_test_cases")
try:
    p = json.loads(pub) if isinstance(pub, str) else pub
    print("n public tests:", len(p))
    print("public[0]:", str(p[0])[:250])
except Exception as e:
    print("public parse failed:", type(e).__name__, e)

priv = r.get("private_test_cases")
try:
    dec = json.loads(priv)
    print("private: plain json, n =", len(dec))
except Exception:
    try:
        dec = json.loads(pickle.loads(zlib.decompress(
            base64.b64decode(priv.encode("utf-8")))))
        print("private: base64+zlib+pickle, n =", len(dec))
        print("private[0]:", str(dec[0])[:200])
    except Exception as e:
        print("private decode failed:", type(e).__name__, e)

call_based = sum(1 for x in rows if (x.get("starter_code") or "").strip())
print(f"\ncall-based (has starter_code): {call_based}/{len(rows)}")
dates = sorted({str(x.get("contest_date"))[:10] for x in rows if x.get("contest_date")})
if dates:
    print("contest_date range:", dates[0], "->", dates[-1])
diff = {}
for x in rows:
    diff[x.get("difficulty")] = diff.get(x.get("difficulty"), 0) + 1
print("difficulty counts:", diff)