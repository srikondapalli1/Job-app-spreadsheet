"""Stage 1c: explicit, auditable event selection. Writes data/events_selected.json with a reason per event."""
import json, re, os, sys
sys.path.insert(0, os.path.dirname(__file__))
from common import DATA
rows = {r["slug"]: r for r in json.load(open(f"{DATA}/_rows.json"))}
cand = json.load(open(f"{DATA}/events_prefilter.json"))
old = [l.strip() for l in open(os.path.join(os.path.dirname(DATA), "legacy/events.txt")).read().split()]
FIN_ADD = ["finhacks-2025", "bunq-hackathon", "finbilim25", "nus-fintech-summit-2026", "the-fintech-hackathon",
           "datathon-polyfinances-2025", "xstocks-market-open", "wisestart-2026-tll"]
strong = re.compile(r"agent|mcp|a2a|autonom", re.I)
sel = {}
legacy_h = {re.match(r"https?://([^.]+)\.devpost", h["url"]).group(1): h for h in json.load(open(os.path.join(os.path.dirname(DATA), "legacy/hackathons_all.json")))}
for s in old: sel[s] = dict(group="finance", reason="v1 curated finance event")
for s in FIN_ADD:
    if s in rows: sel[s] = dict(group="finance", reason="finance-titled event found in v2 discovery (Fintech theme + finance purpose)")
for s, r in rows.items():
    if s in sel: continue
    if strong.search(r["title"]) and r["w"] > 0 and r["est"] >= 25 and not r["fin"]:
        sel[s] = dict(group="agent", reason="agent-focused title; winners marked; >=25 projects")
for s, v in sel.items():
    c = cand.get(s) or legacy_h.get(s) or {}
    if c and "start" not in c:
        from collect_events import parse_dates; c["start"], c["end"] = parse_dates(c.get("submission_period_dates"))
    v.update(slug=s, title=(c.get("title") or rows.get(s, {}).get("title") or s), api_dates=c.get("submission_period_dates"),
             start=c.get("start"), end=c.get("end"), themes=[t["name"] for t in c.get("themes", [])],
             api_winners_announced=c.get("winners_announced"), api_registrations=c.get("registrations_count"),
             url=c.get("url") or f"https://{s}.devpost.com/")
json.dump(sel, open(f"{DATA}/events_selected.json", "w"), indent=1)
import collections; print(collections.Counter(v["group"] for v in sel.values()), len(sel))
