import json,io,re,sys
sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0,'.')
from src.config import CONFIG
meta=json.load(io.open(CONFIG.index_dir/CONFIG.metadata_file,encoding='utf-8'))
chunks=meta['chunks'] if isinstance(meta,dict) else meta
T={
 "ECOG performance status":r"(?:ECOG|Eastern Cooperative Oncology Group)[^.]{0,140}(?:scale|ranges? from|fully active|ambulatory|measure of|describes|0 (?:to|-|–) [45])|performance status (?:is|describes|measures)[^.]{0,160}",
 "measurable residual disease":r"(?:measurable|minimal) residual disease(?: \(MRD\))?,? (?:is|refers|means|describes|which)[^.]{0,200}|(?:measurable|minimal) residual disease[^.]{0,80}(?:small number|cells that remain|below the level)[^.]{0,120}",
 "double-blind":r"double[- ]blind(?:ed)?[^.]{0,80}(?:neither|means|both the|nor the)[^.]{0,160}|neither the (?:patients?|participants?|subjects?)[^.]{0,60}nor[^.]{0,120}",
 "contraindication":r"contraindications? (?:is|are|means|refers)[^.]{0,200}|\bcontraindicat\w+[^.]{0,30}(?:means|that is|i\.e\.)[^.]{0,160}",
 "p-value":r"[pP][- ]values? (?:is|are|represents?|indicates?|measures?|of less than|less than|below|<)[^.]{0,200}",
 "RP2D":r"recommended [Pp]hase (?:2|II) dose(?:s)? \(RP2D\)[^.]{0,200}",
 "CD3":r"\bCD3\b[^.]{0,20}(?:,| is| are|\()[^.]{0,30}(?:T[- ]cell|co-?receptor|protein|complex|antigen)[^.]{0,160}",
 "CD8":r"\bCD8\+?\b[^.]{0,30}(?:cytotoxic|killer)[^.]{0,160}|cytotoxic[^.]{0,30}\(?CD8",
 "CD34":r"\bCD34\+?\b[^.]{0,80}(?:stem cells?|progenitor|marker of)[^.]{0,140}",
 "CD45":r"\bCD45\b[^.]{0,80}(?:leukocyte|common antigen|pan-|hematopoietic|tyrosine phosphatase)[^.]{0,140}",
 "CDK4":r"cyclin[- ]dependent kinases? ?(?:4|\(CDK\) ?4|4 and 6|4/6)[^.]{0,220}",
 "IDH1":r"isocitrate dehydrogenase[- ]?(?:1|type 1)? ?\(IDH1?\)[^.]{0,220}",
 "IgG1":r"immunoglobulin G1[^.]{0,200}",
 "AUC0":r"AUC ?0[-–]?\w*[^.]{0,60}(?:area under)[^.]{0,160}|area under the[^.]{0,80}curve[^.]{0,60}(?:from time (?:0|zero)|time zero|0 to)[^.]{0,120}",
}
W={'patient_facing':5,'wikipedia_general':4,'clinical_reference':3,'research_literature':2,'clinical_trials':1}
out={}
for term,p in T.items():
    rx=re.compile(p); hits=[]
    for c in chunks:
        m=rx.search(c['text'])
        if m:
            t=c['text']; a=t.rfind('. ',0,m.start())+2; b=t.find('. ',m.end()); b=len(t) if b<0 else b+1
            hits.append((W.get(c['source_tier'],0),c['chunk_id'],c['source_tier'],c['title'],c['section'],t[a:b].replace("\n"," ")))
    hits.sort(key=lambda h:-h[0])
    seen=set(); top=[]
    for h in hits:
        if h[3] in seen: continue
        seen.add(h[3]); top.append(h)
        if len(top)>=4: break
    out[term]={"candidate_chunks":len(hits),"top":[dict(chunk_id=h[1],tier=h[2],title=h[3],section=h[4],sentence=h[5]) for h in top]}
    print(f"\n#### {term}: {len(hits)} candidate chunks")
    for h in top: print(f"  {h[1]} | {h[3][:60]} / {h[4][:40]}\n     > {h[5][:480]}")
json.dump(out,io.open('evaluation/results/glossary_undefined_search.json','w',encoding='utf-8'),indent=1,ensure_ascii=False)
