"""Draw a seeded stratified sample of full-text projects for hand-labelling the rule-based proxies (see docs/VALIDATION.md).
usage: python src/validation_sample.py [n_per_stratum]  ->  data/validation_sample.json (project text + predicted flags; labels are added by validation_score.py)"""
import sys, os, json, gzip, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
from common_analysis import *
FEATS = ["agentic_impl", "persistent_memory", "human_in_loop", "real_api", "multimodal", "specific_problem", "scope_narrow", "has_numeric_claims"]
n = int(sys.argv[1]) if len(sys.argv) > 1 else 20
D = pd.read_pickle(f"{DATA}/feat_detail.pkl"); D = D[D.desc_words > 80]
rng = np.random.default_rng(7)
pick = pd.concat([D[D.prize == 1].sample(n, random_state=7), D[(D.any_badge == 0)].sample(n, random_state=8)])
txt = {}
want = set(pick.pid)
for l in gzip.open(f"{DATA}/projects.jsonl.gz", "rt", encoding="utf-8"):
    p = json.loads(l)
    if p["pid"] in want: txt[p["pid"]] = p
out = []
for r in pick.itertuples():
    p = txt[r.pid]
    out.append(dict(pid=r.pid, url=r.url, event=r.event, winner=int(r.prize), title=p["title"], tagline=p["tagline"], built_with=p["built_with"], description=(p["description"] or "")[:1400],
                    predicted={f: int(getattr(r, f)) for f in FEATS}))
json.dump(out, open(f"{DATA}/validation_sample.json", "w"), indent=1, ensure_ascii=False)
for i, o in enumerate(out):
    print(f"#{i} [{o['title'][:50]}] bw={','.join((o['built_with'] or [])[:14])}\n  tag: {(o['tagline'] or '')[:140]}\n  desc: {o['description'][:1100].replace(chr(10), ' ')}\n")
