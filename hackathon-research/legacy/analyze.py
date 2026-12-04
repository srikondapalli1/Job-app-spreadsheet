import json,sys,re,numpy as np
from fastembed import TextEmbedding
from sklearn.cluster import KMeans
from sklearn.feature_extraction.text import TfidfVectorizer
P=[p for p in json.load(open("projects.json")) if p['title'].strip() not in ('-','') and (p['tagline'] or p['title'])]
W={w['url']:w for w in json.load(open("winners_detail.json"))}
def tier(p):
    if not p['winner']: return 0
    pr=" ".join(W.get(p['url'],{}).get('prizes',[])).lower()
    if re.search(r'(1st|first|2nd|second|3rd|third|grand|champion|nexus|trailblazer|best ai / agent|best commerce|systematic trading|place)',pr) and 'honourable' not in pr: return 2
    return 1
for p in P: p['tier']=tier(p)
texts=[f"{p['title']} :: {p['tagline']}" for p in P]
m=TextEmbedding("BAAI/bge-small-en-v1.5")
E=np.array(list(m.embed(texts))); E/=np.linalg.norm(E,axis=1,keepdims=True)
np.save("E.npy",E)
K=28
km=KMeans(n_clusters=K,n_init=10,random_state=0).fit(E)
lab=km.labels_
tf=TfidfVectorizer(stop_words='english',max_features=6000,ngram_range=(1,2),min_df=3)
X=tf.fit_transform(texts); vocab=np.array(tf.get_feature_names_out())
judged={'syndicate-by-maximor','paris-fintech-hackathon-2026','bunq-hackathon-7-0','lmaedgehackathon','mnee-eth','sdxucsd-agent-hackathon','finance-cybersecurity2026','gqhacks','fetch-ai-hackathon','merrimack-fidhacks-2026','north-carolina-fidhacks-2026','westlake-fidhacks-2026','scoop-ai-hackathon-beta'}
rows=[]
for c in range(K):
    idx=np.where(lab==c)[0]
    terms=vocab[np.asarray(X[idx].mean(0)).ravel().argsort()[::-1][:6]]
    j=[i for i in idx if P[i]['event'] in judged]
    w=[i for i in idx if P[i]['tier']>0]; w2=[i for i in idx if P[i]['tier']==2]
    pp=sum(P[i]['event']=='paypalaihackathon' for i in idx)
    cen=km.cluster_centers_[c]; ex=idx[np.argsort(-(E[idx]@cen))[:3]]
    rows.append(dict(c=c,n=len(idx),paypal=pp,judged=len(j),wins=len(w),top=len(w2),rate=(len(w)/len(j) if j else None),terms=list(terms),examples=[P[i]['title'][:40] for i in ex],winners=[P[i]['title'][:30]+(" ★" if P[i]['tier']==2 else "") for i in w][:8]))
rows.sort(key=lambda r:-r['n'])
json.dump(dict(rows=rows,labels=lab.tolist()),open("clusters.json","w"),indent=1)
json.dump(P,open("projects_tiered.json","w"))
for r in rows:
    rate=f"{r['rate']*100:4.0f}%" if r['rate'] is not None else "  - "
    print(f"C{r['c']:02d} n={r['n']:4d} paypal={r['paypal']:4d} judged={r['judged']:3d} wins={r['wins']:2d} top={r['top']} rate={rate} | {', '.join(r['terms'])}\n      ex: {r['examples']}\n      W: {r['winners']}")
print("baseline win rate in judged events:", sum(p['tier']>0 for p in P)/sum(p['event'] in judged for p in P))
