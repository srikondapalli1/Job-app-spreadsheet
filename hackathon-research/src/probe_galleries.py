"""Stage 1b: probe page 1 of each candidate gallery -> exists? winners marked? size hint."""
import sys, json, os, re
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(__file__))
from common import get, DATA
from parse import parse_gallery
import httpx
from common import UA
cand = json.load(open(os.path.join(DATA, "events_prefilter.json")))
def probe(slug):
    c = httpx.Client(headers={"User-Agent": UA}, timeout=30, follow_redirects=True)
    st, html = get(f"https://{slug}.devpost.com/project-gallery", client=c)
    if st != 200: return slug, dict(status=st)
    items = parse_gallery(html)
    pages = [int(x) for x in re.findall(r"project-gallery\?page=(\d+)", html)]
    return slug, dict(status=200, n_page1=len(items), winners_page1=sum(i["winner_badge"] for i in items), max_page=max(pages) if pages else 1)
with ThreadPoolExecutor(8) as ex:
    res = dict(ex.map(probe, list(cand)))
json.dump(res, open(os.path.join(DATA, "gallery_probe.json"), "w"))
ok = [s for s, r in res.items() if r.get("status") == 200]
print("galleries ok:", len(ok), "of", len(res))
print("with winners marked:", sum(res[s]["winners_page1"] > 0 for s in ok))
