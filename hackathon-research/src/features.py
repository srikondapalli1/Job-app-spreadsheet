"""Stage 4: project-level features. Listing-level tags (title+tagline) for ALL projects; full-text features for projects with details.
Outputs data/features.csv.gz (one row per project; every column documented in docs/DATA_DICTIONARY.md)."""
import sys, os, json, gzip, re, math
import pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
from common import DATA
import codebook as C
from outcomes import sponsor_of, split_award

EV = json.load(open(f"{DATA}/events.json"))
GENERIC_TITLE = {"hackathon", "global", "the", "ai", "agent", "agents", "agentic", "challenge", "build", "with", "by", "for", "of", "and", "a", "x", "2025", "2026", "2024", "ai/ml", "buildathon", "week", "summit", "league", "fintech", "finance", "hack", "hacks", "week", "series", "edition", "virtual", "annual", "powered", "presents", "track", "finals"}
def sponsor_tokens(e):
    toks = set()
    for s in e["sponsors"]: toks.add(s.lower())
    for p in e["prizes"]:
        for m in [sponsor_of(split_award(p["name"])[0] or p["name"])]:
            if m: toks.add(m.lower())
        m = re.search(r"(?:by|from|provided by|presented by|powered by)\s+([A-Z][\w.&'-]+(?: [A-Z][\w.&'-]+){0,2})", p["name"])
        if m: toks.add(m.group(1).lower())
    for w in re.findall(r"[A-Za-z][A-Za-z0-9.+-]{2,}", e["title"]):
        if w.lower() not in GENERIC_TITLE and not w.isdigit(): toks.add(w.lower())
    toks = {t.strip(" .") for t in toks if 3 <= len(t) <= 40 and t.strip() not in C.SPONSOR_STOP}
    return sorted(toks)
ST = {s: sponsor_tokens(e) for s, e in EV.items()}
json.dump(ST, open(f"{DATA}/event_sponsor_tokens.json", "w"), indent=1)

def count_rx(rx, text): return len(rx.findall(text))
def tags(text_short, text_full):
    """domain/tech tags. flag = hit in title+tagline OR >=3 mentions in full text (full text only when available)."""
    out = {}
    for k, rx in C.DOMAINS.items():
        n_s = count_rx(rx, text_short); n_f = count_rx(rx, text_full) if text_full else None
        out[f"dom_{k}"] = int(n_s >= 1 or (n_f is not None and n_f >= 3)); out[f"domn_{k}"] = n_f if n_f is not None else n_s
    for k, rx in C.TECH.items():
        n_s = count_rx(rx, text_short); n_f = count_rx(rx, text_full) if text_full else None
        out[f"tech_{k}"] = int(n_s >= 1 or (n_f is not None and n_f >= 2)); out[f"techn_{k}"] = n_f if n_f is not None else n_s
    return out

def short_tags(text):
    o = {}
    for k, rx in C.DOMAINS.items(): o[f"ldom_{k}"] = int(rx.search(text) is not None)
    for k, rx in C.TECH.items(): o[f"ltech_{k}"] = int(rx.search(text) is not None)
    return o

rows = []
for line in gzip.open(f"{DATA}/projects.jsonl.gz", "rt", encoding="utf-8"):
    p = json.loads(line); e = EV[p["event"]]
    short = f"{p['title']}. {p['tagline']}"
    r = dict(pid=p["pid"], event=p["event"], group=p["group"], title=p["title"], url=p["url"], tier=p["tier"], prize=int(p["prize"]), placement=int(p["placement"]), overall=int(p["overall"]),
             any_badge=int(p["any_badge"]), outcome_label=p["outcome_label"], event_status=p["event_status"], detail=int(p["detail_fetched"]),
             sampling_prob=p["sampling_prob"], team_size=p["team_size"] or p["team_size_gallery"], gallery_rank=p["gallery_rank"])
    d = p["detail_fetched"]
    full = (short + "\n" + (p["description"] or "")[:15000]) if d else None
    r.update(tags(short, full)); r.update(short_tags(short))
    for pre in ("", "l"):   # composites used by the pre-specified combination hypotheses
        g = lambda k, pre=pre: r.get(f"{pre}dom_{k}", 0)
        t = lambda k, pre=pre: r.get(f"{pre}tech_{k}", 0)
        r[f"{pre}dom_finance_ops"] = int(g("ap_invoicing") or g("ar_collections") or g("accounting_close_recon") or g("treasury_cash"))
        r[f"{pre}dom_financial_workflows"] = int(r[f"{pre}dom_finance_ops"] or g("lending_credit") or g("aml_kyc_sanctions") or g("compliance_regulatory"))
        r[f"{pre}dom_compliance"] = int(g("aml_kyc_sanctions") or g("compliance_regulatory"))
        r[f"{pre}dom_agent_infra"] = int(g("identity_authority") or g("micropayments_x402") or g("agent_commerce") or t("mcp_tools"))
        r[f"{pre}dom_quant_finance"] = int(g("quant_research") or g("trading_execution") or g("prediction_markets"))
    if d:
        bw = [b.lower() for b in (p["built_with"] or [])]; bwt = " ".join(bw); f = p["fields"] or {}
        low = full.lower()
        lead = (p["tagline"] or "") + " " + (f.get("problem") or "")[:600] + " " + (f.get("solution") or "")[:600]
        n_dom = sum(r[f"dom_{k}"] for k in C.DOMAINS if k not in ("payments_checkout", "smb_ops"))
        broad_terms = count_rx(C.BROAD, (p["tagline"] or "") + " " + (p["title"] or "")) + (count_rx(C.BROAD, (f.get("solution") or "")[:400]) > 1)
        std_ent = len(set(m.group(0).lower() for m in C.STD_ENT.finditer(full)))
        persona = bool(C.PERSONA.search(lead))
        r.update(n_domains=n_dom, broad_terms=broad_terms, std_entities=std_ent, has_persona=int(persona),
                 scope_broad=int(broad_terms >= 1 or n_dom >= 5), scope_narrow=int(broad_terms == 0 and n_dom <= 3 and (std_ent >= 1 or persona)),
                 specific_problem=int(std_ent >= 2 or (std_ent >= 1 and persona)), generic_problem=int(std_ent == 0 and not persona))
        # agentic implementation evidence vs agent-washing
        ag_tag = bool(C.SELF_AGENT_WORDS.search(short))
        impl = count_rx(re.compile(r"tool[- ]?(?:use|call)|function[- ]call|langgraph|orchestrat|react agent|agent loop|mcp\b|model context protocol|crewai|autogen|adk\b|agent sdk|planner|executor|subagent|sub-agent", re.I), full)
        r.update(agentic_tagline=int(ag_tag), agentic_impl_evidence=impl, agentic_impl=int(impl >= 1 and (r["tech_llm_agent"] == 1)),
                 agent_washing=int(ag_tag and impl == 0))
        # characteristics
        r["has_numeric_claims"] = int(count_rx(C.NUM_CLAIM, (f.get("accomplishments") or "") + " " + (f.get("technical") or "") + " " + (p["description"] or "")[:6000]) >= 2)
        r["n_numeric_claims"] = count_rx(C.NUM_CLAIM, (p["description"] or "")[:10000])
        r["n_built_with"] = len(bw); r["desc_words"] = p["desc_words"]
        r["n_tech_tags"] = sum(r[f"tech_{k}"] for k in C.TECH)
        ext = {m.group(0).lower() for m in C.EXT_API.finditer(bwt)}
        r["n_ext_apis"] = len(ext); r["real_api"] = int(len(ext) >= 1)
        r["models_used"] = "|".join(sorted({m.group(0).lower() for m in C.LLM_MODELS.finditer(bwt)}))
        r["has_video"] = int(bool(p["video"])); r["has_repo"] = int(any("github.com" in l or "gitlab.com" in l for l in (p["links"] or [])))
        r["has_live_demo"] = int(any(not re.search(r"github|gitlab|drive\.google|youtube|youtu\.be|docs\.google|devpost|figma|notion|loom|canva|linkedin", l) for l in (p["links"] or [])))
        r["n_images"] = p["n_images"]; r["likes"] = p["likes"]
        r["user_facing_ui"] = int(bool(C.UI_STACK.search(bwt)) or bool(C.UI_WORDS.search(short)))
        toks = ST[p["event"]]; hay = bwt + " " + low
        spons = [t for t in toks if re.search(r"(?<![a-z0-9])" + re.escape(t) + r"(?![a-z0-9])", hay)]
        r["uses_sponsor_tech"] = int(len(spons) >= 1); r["n_sponsor_hits"] = len(spons)
        tu = [k for k, rx in C.TARGET_USER if rx.search(lead)]
        r["target_user"] = tu[0] if tu else "unspecified"; r["target_users_all"] = "|".join(tu)
        r["multimodal"] = int(r["tech_vision_multimodal"] or r["tech_voice_speech"])
        r["human_in_loop"] = r["tech_human_in_loop"]; r["persistent_memory"] = r["tech_memory_learning"]
        r["text_len"] = len(full)
    rows.append(r)
df = pd.DataFrame(rows)
df.to_csv(f"{DATA}/features.csv.gz", index=False)
print(df.shape, "detailed:", int(df.detail.sum()))
