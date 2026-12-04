"""HTML parsers for Devpost gallery, project and hackathon pages. Missing fields -> None / [] (never guessed)."""
import re, json
from bs4 import BeautifulSoup

def _txt(el):
    return re.sub(r"[ \t]+", " ", re.sub(r"\n\s*\n+", "\n", el.get_text("\n", strip=True))).strip() if el else ""

# ---------------- gallery ----------------
def parse_gallery(html):
    s = BeautifulSoup(html, "lxml")
    items = []
    for it in s.select("div.gallery-item"):
        a = it.select_one("a.link-to-software")
        if not a: continue
        title = _txt(it.select_one("h5")); tag = _txt(it.select_one("p.tagline"))
        awards = []
        ld = it.find("script", type="application/ld+json")
        if ld:
            try: awards = json.loads(ld.string).get("award", []) or []
            except Exception: pass
        if isinstance(awards, str): awards = [awards]
        members = it.select("span.user-profile-link")
        likes = it.select_one(".software-likes-count, .like-count, span.count")
        items.append(dict(id=it.get("data-software-id"), url=a["href"].split("?")[0], title=title, tagline=tag,
                          winner_badge=bool(it.select_one("aside.entry-badge img.winner")), awards=awards,
                          team_size_gallery=len(members) or None))
    return items

# ---------------- project ----------------
SECTION_MAP = [  # heading regex -> canonical field
    ("problem",   r"inspiration|problem|motivation|the issue|why|background|challenge"),
    ("solution",  r"what it does|what we built|solution|what is|overview|the idea|about|our product|what.s it"),
    ("technical", r"how we built|how i built|built|technical|architecture|tech stack|implementation|under the hood|how it works|how we made"),
    ("challenges",r"challenges|difficult|obstacles"),
    ("accomplishments", r"accomplish|proud|achievement|results|impact|evaluation|metrics"),
    ("learned",   r"learn"),
    ("next",      r"what.s next|next steps|future|roadmap|what next|what's next"),
]
def _map_heading(h):
    h = h.lower()
    # order matters: 'what we learned' etc. checked before generic words
    for key in ("next", "learned", "challenges", "accomplishments", "technical", "problem", "solution"):
        rx = dict(SECTION_MAP)[key]
        if re.search(rx, h): return key
    return None

def parse_project(html, url=None):
    s = BeautifulSoup(html, "lxml")
    left = s.select_one("#app-details-left")
    title = _txt(s.select_one("#app-title")); tagline = _txt(s.select_one("#software-header p.large"))
    sections = []
    if left:
        cur = None
        for el in left.find_all(["h1", "h2", "h3", "p", "ul", "ol", "pre", "blockquote", "table"], recursive=True):
            if el.find_parent(id="built-with") or el.find_parent(class_="app-links") or el.find_parent(id="gallery"): continue
            if el.name in ("h1", "h2", "h3"):
                cur = dict(heading=_txt(el), text=[]); sections.append(cur)
            else:
                # skip nested lists duplicated by parent walking
                if el.name in ("p",) and el.find_parent(["ul", "ol", "blockquote"]) : pass
                if cur is None: cur = dict(heading="(intro)", text=[]); sections.append(cur)
                t = _txt(el)
                if t: cur["text"].append(t)
        for sec in sections: sec["text"] = "\n".join(dict.fromkeys(sec["text"]))
        sections = [x for x in sections if x["text"]]
    fields = {k: None for k, _ in SECTION_MAP}
    for sec in sections:
        k = _map_heading(sec["heading"])
        if k and not fields[k]: fields[k] = sec["text"]
    desc = "\n\n".join((f"## {x['heading']}\n" if x["heading"] != "(intro)" else "") + x["text"] for x in sections)
    built = [_txt(x) for x in s.select("#built-with span.cp-tag")]
    links = [a["href"] for a in s.select("div.app-links a[href]")]
    video = [i["src"] for i in s.select("#software-header iframe, #gallery iframe, iframe.video-embed") if i.get("src")]
    subs = []
    for li in s.select("#submissions li.software-list-item, #submissions li"):
        ev = li.select_one(".software-list-content a")
        if not ev: continue
        prizes = [_txt(x).replace("Winner", "").strip() for x in li.select("ul li")]
        subs.append(dict(event_name=_txt(ev), event_url=ev.get("href"), winner=bool(li.select_one(".winner.label")), prizes=[p for p in prizes if p]))
    team = s.select("li.software-team-member")
    imgs = s.select("#gallery img, #gallery .software_photo_image")
    likes = comments = None
    lk = s.select_one(".software-likes")
    if lk:
        c = lk.select_one(".side-count"); likes = int(c.get_text(strip=True)) if c and c.get_text(strip=True).isdigit() else 0
    cb = s.select_one("#software-comment-button")
    if cb:
        c = cb.select_one(".side-count"); comments = int(c.get_text(strip=True)) if c and c.get_text(strip=True).isdigit() else 0
    return dict(url=url, title=title, tagline=tagline, sections=sections, description=desc, fields=fields,
                built_with=built, links=links, video=video, submissions=subs, team_size=len(team) or None,
                n_images=len(imgs), likes=likes, comments=comments, desc_words=len(desc.split()))

# ---------------- hackathon ----------------
def parse_event(html):
    s = BeautifulSoup(html, "lxml")
    out = {}
    # judging criteria: <article id="judging-criteria"><ul><li><strong>Name (25%)</strong><br>description
    crit = []
    a = s.find(id="judging-criteria")
    if a:
        for li in a.select("li"):
            st = li.find("strong"); name = _txt(st) if st else ""
            full = _txt(li); desc = full[len(name):].strip() if name and full.startswith(name) else full
            m = re.search(r"\(?(\d{1,3})\s*%\)?", name)
            crit.append(dict(name=re.sub(r"\s*\(?\d{1,3}\s*%\)?\s*", " ", name).strip() or full[:80],
                             weight_pct=int(m.group(1)) if m else None, description=desc[:700]))
    out["criteria"] = crit
    prizes = []
    for d in s.select("div[id^=prize_]"):
        t = _txt(d)
        amt = re.search(r"[\$€£₹]\s*[\d,]+(?:\.\d+)?", t.replace("\n", " "))
        cnt = re.search(r"(\d+)\s+winners?", t)
        prizes.append(dict(name=t.split("\n")[0][:200], amount=re.sub(r"\s+", "", amt.group(0)) if amt else None,
                           n_winners=int(cnt.group(1)) if cnt else None, text=t[:600]))
    out["prizes"] = prizes
    sp = set()
    for x in s.select("img.sponsor_logo_img, #challenge-sponsors-side a, #challenge-sponsors-mobile a, #sponsor-tiles a"):
        n = (x.get("alt") or x.get("title") or _txt(x) or "").strip()
        n = re.sub(r"^Go to |\s+page$", "", n).strip()
        if n and len(n) < 80: sp.add(n)
    out["sponsors"] = sorted(sp)
    judges = []
    ja = s.find(id="judges")
    if ja:
        for j in ja.select(".challenge_judge"):
            nm = _txt(j.find("strong")); role = _txt(j.find("i"))
            if nm: judges.append(dict(name=nm, role=role or None))
    out["judges"] = judges
    for key, i in (("requirements", "challenge-requirements"), ("overview", "challenge-description")):
        a = s.find(id=i); out[key] = _txt(a)[:6000] if a else None
    txt = s.get_text(" ")
    m = re.search(r"([\d,]+)\s+participants", txt); out["participants"] = int(m.group(1).replace(",", "")) if m else None
    out["has_gallery"] = bool(s.select_one("a[href*='project-gallery']"))
    return out
