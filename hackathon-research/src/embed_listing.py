"""Embedding space A: title + tagline for EVERY listed project (same information for winners and non-winners -> no representation bias)."""
import sys, os, json, numpy as np
sys.path.insert(0, os.path.dirname(__file__))
from common import DATA
from fastembed import TextEmbedding
SEL = json.load(open(f"{DATA}/events_selected.json"))
keys, texts = [], []
for slug in SEL:
    for i in json.load(open(f"{DATA}/listings/{slug}.json"))["items"]:
        keys.append(f"{slug}::{i['id'] or i['url'].rsplit('/',1)[-1]}"); texts.append(f"{i['title']}. {i['tagline']}"[:600])
m = TextEmbedding("sentence-transformers/all-MiniLM-L6-v2")
import time; t0 = time.time(); out = []
for i in range(0, len(texts), 2000):
    out += list(m.embed(texts[i:i + 2000], batch_size=32)); print(f"{len(out)}/{len(texts)} {time.time()-t0:.0f}s", flush=True)
E = np.array(out, dtype=np.float32); E /= np.linalg.norm(E, axis=1, keepdims=True)
np.save(f"{DATA}/emb_listing.npy", E); json.dump(keys, open(f"{DATA}/emb_listing_keys.json", "w"))
print(E.shape)
