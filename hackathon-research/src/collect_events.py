"""Stage 1a: discover hackathons via Devpost's public listing API (agent + finance queries)."""
import sys, json, re, os, httpx, time
sys.path.insert(0, os.path.dirname(__file__))
from common import UA, DATA
AGENT_Q = ["agent", "agentic", "ai agents", "multi-agent", "mcp", "autonomous", "claude", "gemini", "llm", "langchain", "crewai", "openai", "agentverse", "voice agent"]
FIN_Q = ["fintech", "finance", "payments", "banking", "trading", "quant", "fraud", "compliance", "accounting", "invoice", "stablecoin", "x402", "paypal", "bunq", "insurance", "wealth", "lending", "investing", "defi"]
def sweep(queries, extra):
    out = {}
    c = httpx.Client(headers={"User-Agent": UA}, timeout=30)
    for q in queries:
        for page in range(1, 60):
            params = {"search": q, "status[]": "ended", "page": page, "order_by": "recently-added", **extra}
            try: r = c.get("https://devpost.com/api/hackathons", params=params)
            except Exception: time.sleep(2); continue
            if r.status_code != 200: break
            hs = r.json().get("hackathons", [])
            if not hs: break
            for h in hs:
                h.setdefault("_queries", []); 
                o = out.setdefault(h["id"], h)
                if q not in o["_queries"]: o["_queries"].append(q)
            time.sleep(0.15)
        print(f"  q={q!r}: total {len(out)}", flush=True)
    return out
MONTHS = {m: i for i, m in enumerate("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(), 1)}
def parse_dates(s):
    """'Oct 19 - 20, 2019' | 'Nov 28 - Dec 01, 2026' | 'Nov 30, 2026' -> (start, end) ISO or (None,None)"""
    s = (s or "").replace("–", "-")
    m = re.match(r"([A-Z][a-z]{2}) (\d+)(?:, (\d{4}))? ?- ?(?:([A-Z][a-z]{2}) )?(\d+), (\d{4})", s)
    if m:
        m1, d1, y1, m2, d2, y2 = m.groups(); m2 = m2 or m1; y1 = y1 or y2
        return f"{y1}-{MONTHS[m1]:02d}-{int(d1):02d}", f"{y2}-{MONTHS[m2]:02d}-{int(d2):02d}"
    m = re.match(r"([A-Z][a-z]{2}) (\d+), (\d{4})", s)
    if m:
        d = f"{m[3]}-{MONTHS[m[1]]:02d}-{int(m[2]):02d}"; return d, d
    return None, None
if __name__ == "__main__":
    allh = {}
    print("agent queries"); a = sweep(AGENT_Q, {})
    print("finance queries"); f = sweep(FIN_Q, {})
    for src, d in (("agent_query", a), ("finance_query", f)):
        for i, h in d.items():
            o = allh.setdefault(i, h); o.setdefault("_src", [])
            if src not in o["_src"]: o["_src"].append(src)
    for h in allh.values(): h["start"], h["end"] = parse_dates(h["submission_period_dates"])
    json.dump(list(allh.values()), open(os.path.join(DATA, "events_candidates.json"), "w"))
    print("candidates:", len(allh))
