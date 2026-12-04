import json,re,numpy as np
P=json.load(open("projects_tiered.json"))
judged={'syndicate-by-maximor','paris-fintech-hackathon-2026','bunq-hackathon-7-0','lmaedgehackathon','mnee-eth','sdxucsd-agent-hackathon','finance-cybersecurity2026','gqhacks','fetch-ai-hackathon','merrimack-fidhacks-2026','north-carolina-fidhacks-2026','westlake-fidhacks-2026','scoop-ai-hackathon-beta'}
J=[p for p in P if p['event'] in judged]
base={e:sum(p['tier']>0 for p in J if p['event']==e)/max(1,sum(1 for p in J if p['event']==e)) for e in judged}
F={
 'hard number in tagline':r'\d',
 'learns / memory':r'\b(learn|learns|learning|memory|remember|self-improv|improves)',
 'verifies / evidence / deterministic':r'(verif|evidence|deterministic|audit|cite|citation|proof|traceab)',
 'human approval / escalation':r'(human|approv|escalat|review)',
 'fraud / scam / risk':r'(fraud|scam|risk|guard|shield|protect)',
 'voice':r'\b(voice|call|calls|phone)\b',
 'personal finance / students':r'(budget|saving|student|personal finance|spend|goals|women|literacy)',
 'B2B finance ops (AP/AR/close/recon)':r'(invoice|reconcil|month-end|close|ledger|accounts payable|receivable|treasury|cash)',
 'trading / markets':r'(trad|market|portfolio|stock|quant|hedge|price)',
 'payments / checkout':r'(payment|checkout|pay\b|pays|shopping|merchant)',
 'agent infrastructure (for builders)':r'(agents? that|agent engineering|framework|platform|infra|tool)',
 'crypto / blockchain / stablecoin':r'(blockchain|crypto|stablecoin|onchain|on-chain|token|solana|ethereum|web3)',
 '"autonomous" in pitch':r'autonom',
 'empty/vague tagline (<6 words)':None,
}
print(f"judged projects={len(J)} winners={sum(p['tier']>0 for p in J)}")
out=[]
for k,rx in F.items():
    S=[p for p in J if (len((p['tagline'] or '').split())<6 if rx is None else re.search(rx,(p['title']+' '+p['tagline']).lower()))]
    obs=sum(p['tier']>0 for p in S); exp=sum(base[p['event']] for p in S)
    top=sum(p['tier']==2 for p in S)
    out.append((obs/exp if exp else 0,k,len(S),obs,exp,top))
for lift,k,n,o,e,t in sorted(out,reverse=True):
    print(f"{lift:4.2f}x  {k:40s} n={n:4d} wins={o:3d} expected={e:5.1f} top-placed={t}")
