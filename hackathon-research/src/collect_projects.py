"""Stage 2: event pages, full gallery listings (every project), and detail pages (winners + sampled non-winners).
Sampling is recorded per project (detail_fetched, sampling_prob) so downstream stats can re-weight. Seeded, deterministic."""
import sys, os, json, random, gzip, hashlib
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(__file__))
import httpx
from common import get, DATA, UA
from parse import parse_gallery, parse_project, parse_event

SEL = json.load(open(f"{DATA}/events_selected.json"))
CAP_NONWIN = {"finance": 260, "agent": 100}      # detail pages for non-winners per event, if event is bigger than cap
os.makedirs(f"{DATA}/listings", exist_ok=True)
CL = lambda: httpx.Client(headers={"User-Agent": UA}, timeout=40, follow_redirects=True)

def do_event(slug):
    c = CL()
    st, html = get(f"https://{slug}.devpost.com/", client=c)
    ev = parse_event(html) if st == 200 else {}
    ev["page_status"] = st
    items, seen = [], set()
    for page in range(1, 400):
        st, html = get(f"https://{slug}.devpost.com/project-gallery?page={page}", client=c)
        if st != 200: break
        got = [i for i in parse_gallery(html) if i["url"] not in seen]
        if not got: break
        for i in got: seen.add(i["url"]); i["gallery_rank"] = len(items); items.append(i)
    json.dump(dict(slug=slug, event=ev, items=items), open(f"{DATA}/listings/{slug}.json", "w"))
    return slug, len(items), sum(i["winner_badge"] for i in items)

def pick_detail(slug, group, items):
    rng = random.Random(int(hashlib.md5(slug.encode()).hexdigest()[:8], 16))
    win = [i for i in items if i["winner_badge"]]; non = [i for i in items if not i["winner_badge"]]
    cap = CAP_NONWIN[group]
    chosen = non if len(non) <= cap else rng.sample(non, cap)
    p = 1.0 if len(non) <= cap else cap / len(non)
    return win, chosen, p

def do_project(args):
    url, = args
    st, html = get(url, client=CL())
    if st != 200: return url, dict(fetch_status=st)
    d = parse_project(html, url); d["fetch_status"] = 200
    return url, d

if __name__ == "__main__":
    if "--events" in sys.argv or "--all" in sys.argv:
        with ThreadPoolExecutor(6) as ex:
            for slug, n, w in ex.map(do_event, list(SEL)):
                print(f"{slug:42s} projects={n:5d} winner_badges={w}", flush=True)
    if "--details" in sys.argv or "--all" in sys.argv:
        todo, meta = [], {}
        for slug, v in SEL.items():
            L = json.load(open(f"{DATA}/listings/{slug}.json"))["items"]
            win, non, p = pick_detail(slug, v["group"], L)
            for i in win + non: todo.append(i["url"]); meta[i["url"]] = dict(event=slug, sampling_prob=1.0 if i["winner_badge"] else p)
        todo = list(dict.fromkeys(todo)); print("detail pages to fetch:", len(todo), flush=True)
        out = gzip.open(f"{DATA}/projects_detail.jsonl.gz", "wt", encoding="utf-8")
        with ThreadPoolExecutor(8) as ex:
            for k, (url, d) in enumerate(ex.map(do_project, [(u,) for u in todo])):
                d.update(meta[url]); d["url"] = url; out.write(json.dumps(d) + "\n")
                if k % 250 == 0: print(k, "/", len(todo), flush=True)
        out.close()
