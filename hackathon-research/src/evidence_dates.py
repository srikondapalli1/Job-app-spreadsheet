"""Fetch each evidence URL and extract publication date + title from page metadata. date_basis records where the date came from."""
import sys, os, re, json, httpx
from concurrent.futures import ThreadPoolExecutor
from bs4 import BeautifulSoup
sys.path.insert(0, os.path.dirname(__file__))
from common import DATA
H = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/120 Safari/537.36", "Accept": "text/html,application/pdf"}
DATE = re.compile(r"(20\d\d)-(\d\d)-(\d\d)")
def extract(url):
    try: r = httpx.get(url, headers=H, timeout=25, follow_redirects=True)
    except Exception as e: return dict(url=url, status=0, error=str(e)[:80])
    out = dict(url=url, status=r.status_code, date=None, date_basis=None, title=None)
    if r.status_code != 200 or "pdf" in r.headers.get("content-type", ""):
        m = re.search(r"/(20\d\d)[/-](\d\d)[/-](\d\d)?", url) 
        if m and m.group(3): out.update(date=f"{m[1]}-{m[2]}-{m[3]}", date_basis="url path")
        return out
    s = BeautifulSoup(r.text, "lxml")
    out["title"] = (s.find("meta", property="og:title") or {}).get("content") or (s.title.string.strip() if s.title and s.title.string else None)
    for sel in [("meta", {"property": "article:published_time"}), ("meta", {"name": "article:published_time"}), ("meta", {"name": "date"}), ("meta", {"name": "DC.date"}), ("meta", {"itemprop": "datePublished"}), ("meta", {"name": "publish-date"}), ("meta", {"property": "og:article:published_time"})]:
        t = s.find(*sel)
        if t and t.get("content") and DATE.search(t["content"]): out.update(date=DATE.search(t["content"]).group(0), date_basis="page meta"); break
    if not out["date"]:
        for sc in s.find_all("script", type="application/ld+json"):
            m = re.search(r'"datePublished"\s*:\s*"(20\d\d-\d\d-\d\d)', sc.string or "")
            if m: out.update(date=m.group(1), date_basis="page json-ld"); break
    if not out["date"]:
        t = s.find("time", datetime=True)
        if t and DATE.search(t["datetime"]): out.update(date=DATE.search(t["datetime"]).group(0), date_basis="page <time>")
    if not out["date"]:
        m = re.search(r"/(20\d\d)/(\d\d)/(\d\d)/", url)
        if m: out.update(date=f"{m[1]}-{m[2]}-{m[3]}", date_basis="url path")
    return out
if __name__ == "__main__":
    urls = [l.strip() for l in open(sys.argv[1]) if l.strip()]
    with ThreadPoolExecutor(6) as ex: res = list(ex.map(extract, urls))
    json.dump(res, open(sys.argv[2], "w"), indent=1)
    for r in res: print(r["status"], r.get("date"), r.get("date_basis"), "|", (r.get("title") or "")[:70], "|", r["url"][:90])
