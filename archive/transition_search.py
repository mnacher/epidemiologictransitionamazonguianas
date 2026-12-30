import os, re, json, time, csv, unicodedata, datetime, pathlib, requests, xml.etree.ElementTree as ET
from dotenv import load_dotenv
from urllib.parse import urlencode
ROOT=pathlib.Path.home()/'Amazonia_Health_Observatory'; load_dotenv(ROOT/'.env')
OUT=ROOT/'data'/'raw'/'epidemiological_transition'; OUT.mkdir(parents=True,exist_ok=True)
G='Amazonia|Amazonian|Amazonas|Amazônia|Amazonía|Amazon basin|French Guiana|Guyane|Guyana|Suriname|Surinam|Acre|Rondônia|Roraima|Amapá|Pará|Tocantins|Maranhão|Mato Grosso|Manaus|Santarém|Rio Branco|Loreto|Ucayali|Iquitos|Madre de Dios|Putumayo|Caquetá|Guaviare|Vaupés|Guainía|Leticia|Sucumbíos|Orellana|Pastaza|Napo|Morona Santiago|Zamora Chinchipe|Pando|Beni|Delta Amacuro|Bolívar state'.split('|')
MODULES={
 'transition':'epidemiological transition|epidemiologic transition|health transition|demographic transition|nutrition transition|nutritional transition|double burden|transição epidemiológica|transição nutricional|transición epidemiológica|transición nutricional|transition épidémiologique',
 'mortality':'mortality|cause of death|life expectancy|mortalidade|mortalidad|mortalité',
 'infection':'infectious diseases|communicable diseases|malaria|tuberculosis|HIV|dengue|doenças infecciosas|enfermedades infecciosas',
 'chronic':'noncommunicable diseases|chronic diseases|cardiovascular|stroke|diabetes|obesity|cancer|chronic kidney disease|doenças crônicas|enfermedades crónicas|obesidade|obesidad',
 'maternal_child':'maternal mortality|neonatal mortality|infant mortality|child mortality|stillbirth|perinatal mortality|prematurity|mortalidade materna|mortalidade infantil|mortalidad materna|mortalidad infantil|mortalité infantile',
 'injuries':'injuries|homicide|suicide|traffic accidents|violence|homicídio|suicídio|violencia',
 'nutrition_demography':'malnutrition|undernutrition|stunting|overweight|fertility|population aging|desnutrição|desnutrición|sobrepeso|fecundidad'}
T='mortality|incidence|prevalence|trend|trends|time series|surveillance|epidemiology|mortalidade|mortalidad|prevalência|prevalencia|tendência|tendencia'.split('|')
def block(xs,tag=''): return '('+' OR '.join('"'+x+'"'+tag for x in xs)+')'
def query(m,tag=''): return block(G,tag)+' AND '+block(MODULES[m].split('|'),tag)+(' AND '+block(T,tag) if m not in ('transition','mortality') else '')
s=requests.Session(); rows=[]; logs=[]
def get(url,p,post=False):
 for i in range(4):
  try:
   time.sleep(.4); r=s.post(url,data=p,timeout=90) if post else s.get(url,params=p,timeout=90); r.raise_for_status(); return r
  except requests.RequestException:
   if i==3: raise RuntimeError('HTTP/network failure at '+url)
   time.sleep(2**i)
def save(path,data): path.write_text(data,encoding='utf-8')
def txt(e,p): return ' '.join(''.join(x.itertext()) for x in e.findall(p))
def pubmed(m):
 base='https://eutils.ncbi.nlm.nih.gov/entrez/eutils/'; p={'db':'pubmed','tool':'AmazoniaHealthObservatory'}
 for k,v in [('api_key',os.getenv('NCBI_API_KEY')),('email',os.getenv('NCBI_EMAIL'))]:
  if v:p[k]=v
 def fetch(q,label):
  a=get(base+'esearch.fcgi',dict(p,term=q,retmode='json',retmax=9999),True).json()['esearchresult']; n=int(a['count'])
  save(OUT/f'pubmed_{m}_{label}_search.json',json.dumps(a,ensure_ascii=False))
  if n>9999:
   if label!='all': raise RuntimeError('Year exceeds PubMed limit: '+label)
   for y in range(1800,datetime.date.today().year+2): fetch(q+f' AND {y}[dp]',str(y))
   return
  ids=a['idlist']
  if len(ids)!=n: raise RuntimeError('PubMed count mismatch')
  for i in range(0,len(ids),200):
   raw=get(base+'efetch.fcgi',dict(p,id=','.join(ids[i:i+200]),retmode='xml'),True).text; save(OUT/f'pubmed_{m}_{label}_{i}.xml',raw)
   for e in ET.fromstring(raw).findall('PubmedArticle'):
    rows.append(dict(source='PubMed',module=m,pmid=txt(e,'.//MedlineCitation/PMID'),doi=txt(e,'.//ArticleId[@IdType="doi"]'),title=txt(e,'.//ArticleTitle'),abstract=txt(e,'.//Abstract/AbstractText'),year=txt(e,'.//JournalIssue/PubDate/Year') or txt(e,'.//JournalIssue/PubDate/MedlineDate')[:4],authors='; '.join(txt(a,'LastName')+' '+txt(a,'ForeName') for a in e.findall('.//AuthorList/Author')),source_id=txt(e,'.//MedlineCitation/PMID')))
 fetch(query(m,'[tiab]'),'all')
def openalex(m):
 p={'search':query(m),'per-page':200,'cursor':'*'}; key=os.getenv('OPENALEX_API_KEY')
 if key:p['api_key']=key
 seen=set(); i=0
 while p['cursor']:
  a=get('https://api.openalex.org/works',p).json(); save(OUT/f'openalex_{m}_{i}.json',json.dumps(a,ensure_ascii=False)); i+=1
  for e in a['results']:
   inv=e.get('abstract_inverted_index') or {}; abstract=' '.join(w for _,w in sorted((j,w) for w,js in inv.items() for j in js)); ids=e.get('ids') or {}
   rows.append(dict(source='OpenAlex',module=m,pmid=(ids.get('pmid') or '').split('/')[-1],doi=e.get('doi') or '',title=e.get('title') or '',abstract=abstract,year=e.get('publication_year') or '',authors='; '.join(x['author'].get('display_name','') for x in e.get('authorships',[])),source_id=e['id']))
  nxt=a['meta'].get('next_cursor');
  if not a['results'] or not nxt:break
  if nxt in seen:raise RuntimeError('Repeated cursor')
  seen.add(nxt);p['cursor']=nxt

def norm(x):return ''.join(c for c in unicodedata.normalize('NFKD',str(x).lower()) if c.isalnum() and not unicodedata.combining(c))
def export():
 import pandas as pd
 df=pd.DataFrame(rows,columns=['source','module','pmid','doi','title','abstract','year','authors','source_id']); df.to_csv(OUT/'all_hits.csv',index=False,encoding='utf-8-sig')
 groups=[]; idx={}
 for r in rows:
  doi=re.sub(r'^https?://(?:dx\.)?doi\.org/','',r['doi'].lower().strip()); keys=[('id',r['source']+r['source_id'])] if r['source_id'] else []
  if doi:keys.append(('doi',doi))
  if r['pmid']:keys.append(('pmid',r['pmid']))
  # Exact title/year only when no identifiers conflict; keep as candidate separately.
  matches={idx[k] for k in keys if k in idx}; j=min(matches) if matches else len(groups)
  if not matches:groups.append([])
  for other in matches-{j}:
   groups[j].extend(groups[other]);groups[other]=[]
   for k,v in list(idx.items()):
    if v==other:idx[k]=j
  groups[j].append(r)
  for k in keys:idx[k]=j
 master=[]
 for g in groups:
  if not g:continue
  r=dict(max(g,key=lambda x:len(x['abstract'])));r['source']='; '.join(sorted({x['source'] for x in g}));r['module']='; '.join(sorted({x['module'] for x in g}));r['source_id']='; '.join(sorted({x['source_id'] for x in g}));master.append(r)
 d=pd.DataFrame(master,columns=df.columns);d['title_year_key']=[norm(t)+str(y) if t else '' for t,y in zip(d.title,d.year)];d['possible_duplicate']=d.title_year_key.duplicated(False)&d.title_year_key.ne('');d.to_csv(OUT/'master.csv',index=False,encoding='utf-8-sig');d.to_excel(OUT/'master.xlsx',index=False);pd.DataFrame(logs).to_csv(OUT/'search_log.csv',index=False,encoding='utf-8-sig')
links=[]
for m in MODULES:
 for source,url in [('LILACS','https://pesquisa.bvsalud.org/portal/?'+urlencode({'q':query(m)+' AND db:("LILACS")'})),('SciELO','https://search.scielo.org/?'+urlencode({'q':query(m)}))]:links.append({'module':m,'source':source,'url':url,'query':query(m)})
with (OUT/'manual_search_links.csv').open('w',encoding='utf-8-sig',newline='') as f:w=csv.DictWriter(f,fieldnames=links[0]);w.writeheader();w.writerows(links)
for m in MODULES:
 for source,fn in [('PubMed',pubmed),('OpenAlex',openalex)]:
  print(source,m,flush=True); before=len(rows)
  try:fn(m); status='completed'
  except Exception as e:status='INCOMPLETE: '+type(e).__name__;print(status,flush=True)
  logs.append(dict(source=source,module=m,query=query(m,'[tiab]' if source=='PubMed' else ''),retrieved=len(rows)-before,status=status,date=datetime.date.today().isoformat()));export()
print('Results:',OUT)
