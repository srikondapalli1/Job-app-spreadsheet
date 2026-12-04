"""Shared HTTP helper: polite, cached, resumable. Raw HTML goes to cache/ (git-ignored)."""
import hashlib, gzip, os, time, threading, random
import httpx
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, "cache")
DATA = os.path.join(ROOT, "data")
UA = "Mozilla/5.0 (research-bot; public pages only; contact via repo owner)"
_lock = threading.Lock(); _last = [0.0]
MIN_GAP = float(os.environ.get("MIN_GAP", "0.12"))   # global spacing between requests (s)

def _path(url):
    h = hashlib.sha1(url.encode()).hexdigest()
    return os.path.join(CACHE, h[:2], h + ".gz")

def get(url, client=None, retries=4, force=False):
    """Return (status, text). Cached by URL. Only 200 and 404 are cached."""
    p = _path(url)
    if not force and os.path.exists(p):
        with gzip.open(p, "rt", encoding="utf-8") as f:
            return 200, f.read()
    c = client or httpx.Client(headers={"User-Agent": UA}, timeout=30, follow_redirects=True)
    for a in range(retries):
        with _lock:
            wait = _last[0] + MIN_GAP - time.time()
            if wait > 0: time.sleep(wait)
            _last[0] = time.time()
        try:
            r = c.get(url)
        except Exception:
            time.sleep(1.5 * (a + 1)); continue
        if r.status_code == 200:
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with gzip.open(p, "wt", encoding="utf-8") as f: f.write(r.text)
            return 200, r.text
        if r.status_code in (404, 410): return r.status_code, ""
        if r.status_code in (429, 503): time.sleep(5 * (a + 1) + random.random()); continue
        time.sleep(1.5 * (a + 1))
    return 0, ""
