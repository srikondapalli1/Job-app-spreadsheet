"""Stage 3: merge listings + details + events into auditable tables.
Outputs (data/): events.json, events.csv, projects.jsonl.gz (full text), projects.csv (flat, no long text), coverage.json"""
import sys, os, json, gzip, re, csv, collections
sys.path.insert(0, os.path.dirname(__file__))
from common import DATA
from outcomes import project_outcome, event_status, sponsor_of, classify_prize, split_award

SEL = json.load(open(f"{DATA}/events_selected.json"))
CRIT_KEYS = {  # criteria-name keyword -> event-level emphasis dimension
    "innovation": r"innovat|creativ|original|novel|uniq",
    "technical": r"technic|implement|engineer|architect|execution|quality|reliab|complex|depth",
    "impact": r"impact|real[- ]world|value|problem|usefulness|relevance|social|business|market|viab|feasib|scal",
    "design_ux": r"design|ux|usab|user experience|polish|interface",
    "presentation": r"demo|present|pitch|communicat|storytell|video",
    "sponsor_tech": r"use of|usage|integrat|sponsor|\bapi\b|platform|tool|stack|ao\b|gemini|aws|google|openai|claude|nimble|cognee|mongodb",
}
def crit_profile(crit):
    prof = {k: None for k in CRIT_KEYS}
    if not crit: return prof
    has_w = any(c.get("weight_pct") for c in crit)
    for k, rx in CRIT_KEYS.items():
        tot = 0.0; hit = False
        for c in crit:
            if re.search(rx, c["name"], re.I):
                hit = True; tot += (c["weight_pct"] or 0) if has_w else 100.0 / len(crit)
        prof[k] = round(tot, 1) if hit else 0.0
    return prof

events, projects = {}, []
detail = {}
dp = f"{DATA}/projects_detail.jsonl.gz"
if os.path.exists(dp):
    try:
        for l in gzip.open(dp, "rt", encoding="utf-8"):
            d = json.loads(l); detail[(d["event"], d["url"])] = d
    except EOFError: print("WARNING: detail file truncated (collection still running?) - using rows read so far")

for slug, sel in SEL.items():
    L = json.load(open(f"{DATA}/listings/{slug}.json")); ev = L["event"]; items = L["items"]
    outs = [project_outcome(i) for i in items]
    n_badges = sum(1 for i in items if i["winner_badge"])
    n_prize = sum(o["tier"] >= 2 for o in outs); n_place = sum(o["tier"] == 3 for o in outs); n_overall = sum(o["overall"] for o in outs)
    status = event_status(len(items), n_badges, n_prize, sel.get("api_winners_announced"))
    exp_prize_slots = sum((p["n_winners"] or 1) for p in ev.get("prizes", []) if classify_prize(re.sub(r"^.*?(?=\b(?:1st|2nd|3rd|first|second|third|grand|best)\b)", "", p["name"], flags=re.I) or p["name"]) >= 2) if ev.get("prizes") else None
    crit = ev.get("criteria") or []
    events[slug] = dict(slug=slug, title=sel["title"], group=sel["group"], select_reason=sel["reason"], url=sel["url"],
        start=sel.get("start"), end=sel.get("end"), dates_text=sel.get("api_dates"), themes=sel["themes"],
        api_registrations=sel.get("api_registrations"), participants_page=ev.get("participants"),
        api_winners_announced=sel.get("api_winners_announced"), n_listed=len(items), n_badges=n_badges,
        n_prize_winners=n_prize, n_placement_winners=n_place, n_overall_winners=n_overall, n_minor_only=n_badges - n_prize,
        outcome_status=status, prize_rate=(n_prize / len(items) if items and status == "results_marked" else None),
        any_badge_rate=(n_badges / len(items) if items and n_badges else None),
        prize_slots_listed=exp_prize_slots, n_prizes_listed=len(ev.get("prizes") or []),
        criteria=crit, criteria_profile=crit_profile(crit), has_criteria=bool(crit), has_criteria_weights=any(c.get("weight_pct") for c in crit),
        sponsors=ev.get("sponsors") or [], judges=ev.get("judges") or [], prizes=ev.get("prizes") or [],
        requirements=ev.get("requirements"), overview=ev.get("overview"))
    for i, o in zip(items, outs):
        d = detail.get((slug, i["url"])) or {}
        got = d.get("fetch_status") == 200
        projects.append(dict(pid=f"{slug}::{i['id'] or i['url'].rsplit('/',1)[-1]}", event=slug, group=sel["group"], url=i["url"],
            title=i["title"], tagline=i["tagline"], gallery_rank=i["gallery_rank"], team_size_gallery=i["team_size_gallery"],
            any_badge=bool(i["winner_badge"]), tier=o["tier"], tier_name=o["tier_name"], prize=o["tier"] >= 2, placement=o["tier"] == 3, overall=bool(o["overall"]),
            awards=o["awards"], sponsor_prizes=o["sponsor_prizes"], event_status=status,
            outcome_label=("unknown" if status.startswith("unknown") or status in ("no_projects",) else
                           "winner_" + o["tier_name"] if i["winner_badge"] else "confirmed_non_winner"),
            detail_fetched=got, sampling_prob=d.get("sampling_prob"),
            description=d.get("description") if got else None, sections=d.get("sections") if got else None,
            fields=d.get("fields") if got else None, built_with=d.get("built_with") if got else None,
            links=d.get("links") if got else None, video=d.get("video") if got else None,
            team_size=d.get("team_size") if got else None, n_images=d.get("n_images") if got else None,
            likes=d.get("likes") if got else None, desc_words=d.get("desc_words") if got else None,
            other_submissions=[s for s in (d.get("submissions") or []) if not s["event_url"].startswith(f"https://{slug}.")] if got else None))
json.dump(events, open(f"{DATA}/events.json", "w"), indent=1)
with gzip.open(f"{DATA}/projects.jsonl.gz", "wt", encoding="utf-8") as f:
    for p in projects: f.write(json.dumps(p) + "\n")
flat = [k for k in projects[0] if k not in ("description", "sections", "fields", "built_with", "links", "video", "awards", "sponsor_prizes", "other_submissions")]
with open(f"{DATA}/projects.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=flat + ["awards", "built_with_n"]); w.writeheader()
    for p in projects:
        r = {k: p[k] for k in flat}; r["awards"] = " | ".join(p["awards"]); r["built_with_n"] = len(p["built_with"]) if p["built_with"] else None; w.writerow(r)
ek = ["slug", "title", "group", "start", "end", "themes", "n_listed", "n_badges", "n_prize_winners", "n_placement_winners", "n_overall_winners", "n_minor_only", "outcome_status", "prize_rate", "any_badge_rate", "has_criteria", "has_criteria_weights", "participants_page", "api_registrations", "url"]
with open(f"{DATA}/events.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=ek); w.writeheader()
    for e in events.values(): w.writerow({k: ("|".join(e[k]) if isinstance(e[k], list) else e[k]) for k in ek})

# ---- coverage report ----
P = projects; D = [p for p in P if p["detail_fetched"]]
pct = lambda a, b: round(100 * a / b, 1) if b else None
cov = dict(n_events=len(events), n_projects_listed=len(P), n_projects_with_detail=len(D),
    outcome_status_counts=collections.Counter(e["outcome_status"] for e in events.values()),
    projects_by_outcome=collections.Counter(p["outcome_label"] for p in P),
    group_counts=collections.Counter(e["group"] for e in events.values()),
    event_fields={k: pct(sum(bool(e[k]) for e in events.values()), len(events)) for k in ["start", "criteria", "sponsors", "judges", "prizes", "requirements", "overview", "participants_page", "has_criteria_weights"]},
    project_fields_listed={"title_url": 100.0, "tagline": pct(sum(bool(p["tagline"]) for p in P), len(P)), "team_size_gallery": pct(sum(bool(p["team_size_gallery"]) for p in P), len(P))},
    project_fields_detail={k: pct(sum((p[k] is not None and p[k] != [] and p[k] != "") for p in D), len(D)) for k in ["description", "built_with", "links", "video", "team_size", "likes", "n_images"]},
    detail_sections={k: pct(sum(bool((p["fields"] or {}).get(k)) for p in D), len(D)) for k in ["problem", "solution", "technical", "challenges", "accomplishments", "learned", "next"]},
    detail_description_words_median=sorted(p["desc_words"] or 0 for p in D)[len(D) // 2] if D else None,
    winners_detail_coverage=pct(sum(p["detail_fetched"] for p in P if p["any_badge"]), sum(p["any_badge"] for p in P)))
json.dump(cov, open(f"{DATA}/coverage.json", "w"), indent=1, default=dict)
print(json.dumps(cov, indent=1, default=dict))
