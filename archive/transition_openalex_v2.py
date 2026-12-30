"""Run from the observatory. Default: preview; --download retrieves and resumes."""
import argparse, csv, hashlib, json, os, time, datetime, pathlib, re, unicodedata
import requests
import pandas as pd
from dotenv import load_dotenv
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
P=argparse.ArgumentParser(); P.add_argument('--download',action='store_true'); P.add_argument('--max-requests',type=int,default=500); args=P.parse_args()
root=pathlib.Path.home()/'Amazonia_Health_Observatory'; load_dotenv(root/'.env',override=True)
base=root/'data/raw/epidemiological_transition'; out=base/'openalex_v2'; out.mkdir(parents=True,exist_ok=True)
key=os.getenv('OPENALEX_API_KEY'); assert key,'Missing OpenAlex key'
geo='Amazonia|Amazonian|Amazon|Amazônia|Amazonía|Amazonas|Guiana|Guyana|Guyane|Suriname|Surinam|Acre|Rondônia|Roraima|Amapá|Pará|Tocantins|Maranhão|Mato Grosso|Manaus|Santarém|Rio Branco|Loreto|Ucayali|Iquitos|Madre de Dios|Putumayo|Caquetá|Guaviare|Vaupés|Guainía|Leticia|Sucumbíos|Orellana|Pastaza|Napo|Morona Santiago|Zamora Chinchipe|Pando|Beni|Delta Amacuro|Cayenne|Paramaribo|Georgetown'
modules={
 'transition':'epidemiological transition|epidemiologic transition|health transition|demographic transition|nutrition transition|nutritional transition|double burden|triple burden|epidemiological polarization|transição epidemiológica|transição nutricional|transição demográfica|dupla carga|transición epidemiológica|transición nutricional|transición demográfica|doble carga|transition épidémiologique|transition nutritionnelle|transition démographique|double fardeau',
 'mortality':'mortality|cause of death|life expectancy|mortalidade|mortalidad|mortalité|esperança de vida|esperanza de vida|espérance de vie',
 'infection':'infectious diseases|communicable diseases|malaria|tuberculosis|HIV|dengue|histoplasmosis|leishmaniasis|doenças infecciosas|enfermedades infecciosas|maladies infectieuses|tuberculose|tuberculosis|paludisme|VIH',
 'chronic':'noncommunicable diseases|chronic diseases|cardiovascular|stroke|diabetes|obesity|cancer|chronic kidney disease|doenças crônicas|enfermedades crónicas|obesidade|obesidad|obésité|diabète|maladies chroniques|insuficiência renal|enfermedad renal|accident vasculaire cérébral|acidente vascular cerebral|accidente cerebrovascular',
 'maternal_child':'maternal mortality|neonatal mortality|infant mortality|child mortality|stillbirth|perinatal mortality|prematurity|mortalidade materna|mortalidade infantil|mortalidad materna|mortalidad infantil|mortalité infantile|mortalité maternelle|mortalidade neonatal|mortalidad neonatal|mortalité néonatale',
 'injuries':'injuries|homicide|suicide|traffic accidents|violence|homicídio|suicídio|violencia|acidentes de trânsito|accidentes de tránsito|accidents de la route|lesiones|traumatismos',
 'nutrition_demography':'malnutrition|undernutrition|stunting|overweight|fertility|population aging|desnutrição|desnutrición|sobrepeso|fecundidad|fecundidade|fécondité|vieillissement|envelhecimento|envejecimiento|surpoids|dénutrition'}
T='mortality|incidence|prevalence|trend|trends|time series|surveillance|epidemiology|mortalidade|mortalidad|mortalité|prevalência|prevalencia|prévalence|incidência|incidencia|tendência|tendencia|tendance|epidemiologia|épidémiologie|survey|inquérito|encuesta|enquête'
def block(s): return '('+' OR '.join('"'+x+'"' if ' ' in x else x for x in s.split('|'))+')'
def query(m): return block(geo)+' AND '+block(modules[m])+(' AND '+block(T) if m not in ('transition','mortality') else '')
def save(p,x):
 tmp=p.with_suffix(p.suffix+'.tmp'); tmp.write_text(json.dumps(x,ensure_ascii=False),encoding='utf-8'); tmp.replace(p)
s=requests.Session(); calls=0; cost=0
def get(q,n,cursor=None):
 global calls,cost
 p={'filter':'title_and_abstract.search:'+q,'per_page':n,'api_key':key}
 if cursor:p['cursor']=cursor
 for attempt in range(4):
  if calls>=args.max_requests: raise RuntimeError('Request limit reached; rerun to resume')
  calls+=1
  try:r=s.get('https://api.openalex.org/works',params=p,timeout=90)
  except requests.RequestException:
   if attempt==3:raise RuntimeError('Network failure') from None
   time.sleep(2**attempt);continue
  if r.ok:
   j=r.json(); cost+=float(j.get('meta',{}).get('cost_usd') or 0);return j
  if r.status_code>=500 and attempt<3:time.sleep(2**attempt);continue
  raise RuntimeError('HTTP '+str(r.status_code)+': '+r.text[:700].replace(key,'[REDACTED]'))
def record(e,m):
 inv=e.get('abstract_inverted_index') or {}; ids=e.get('ids') or {}
 return dict(source='OpenAlex',module=m,pmid=(ids.get('pmid') or '').split('/')[-1],doi=e.get('doi') or '',title=e.get('title') or '',abstract=' '.join(w for _,w in sorted((i,w) for w,ii in inv.items() for i in ii)),year=e.get('publication_year') or '',authors='; '.join((a.get('author') or {}).get('display_name','') for a in e.get('authorships',[])),source_id=e['id'])
logs=[]
for m in modules:
 q=query(m); folder=out/(m+'_'+hashlib.sha256(q.encode()).hexdigest()[:10]);folder.mkdir(exist_ok=True)
 log=dict(module=m,query=q,date=datetime.date.today().isoformat(),status='preview',retrieved=0);logs.append(log)
 try:
  preview=get(q,5);log['expected']=preview['meta']['count'];print(m,log['expected'],flush=True)
  for e in preview['results']:print('  ',e.get('title'),flush=True)
  save(folder/'preview.json',preview)
  if args.download:
   cursor='*'; i=0; seen=set(); ids=set()
   while cursor:
    path=folder/f'page_{i:06d}.json'
    if path.exists():
     cached=json.loads(path.read_text(encoding='utf-8'));assert cached['cursor']==cursor,'Cache cursor mismatch';j=cached['response']
    else:
     j=get(q,200,cursor);save(path,{'cursor':cursor,'response':j})
    ids.update(e['id'] for e in j['results']);log['retrieved']=len(ids)
    nxt=j['meta'].get('next_cursor');i+=1
    if not j['results'] or not nxt:break
    if nxt in seen:raise RuntimeError('Repeated cursor')
    seen.add(nxt);cursor=nxt
    if i%10==0:print(m,len(ids),'retrieved',flush=True)
   log['status']='completed' if len(ids)==log['expected'] else 'count mismatch: review'
 except Exception as e:
  log['status']='INCOMPLETE: '+str(e).replace(key,'[REDACTED]');print(log['status'],flush=True)
 pd.DataFrame(logs).to_csv(out/'search_log.csv',index=False,encoding='utf-8-sig')
 if log['status'].startswith('INCOMPLETE'):break
print('Requests:',calls,'Reported cost USD:',cost,flush=True)
if not args.download:print('Preview only. Run again with --download after reviewing counts.');raise SystemExit()
rows=pd.read_csv(base/'all_hits.csv',dtype=str,keep_default_na=False).query("source == 'PubMed'").to_dict('records')
for m in modules:
 folder=out/(m+'_'+hashlib.sha256(query(m).encode()).hexdigest()[:10]); seen=set()
 for p in sorted(folder.glob('page_*.json')):
  for e in json.loads(p.read_text(encoding='utf-8'))['response']['results']:
   if e['id'] not in seen:rows.append(record(e,m));seen.add(e['id'])
df=pd.DataFrame(rows);df.to_csv(out/'all_hits.csv',index=False,encoding='utf-8-sig')
# Union-find by stable identifiers; title/year matches are flagged only.
parent=list(range(len(rows))); lookup={}
def find(i):
 while parent[i]!=i:parent[i]=parent[parent[i]];i=parent[i]
 return i
for i,r in enumerate(rows):
 doi=re.sub(r'^https?://(?:dx\.)?doi\.org/','',str(r['doi']).strip().lower());keys=[]
 if doi:keys.append(('doi',doi))
 if r['pmid']:keys.append(('pmid',r['pmid']))
 if r['source_id']:keys.append((r['source'],r['source_id']))
 for k in keys:
  if k in lookup:parent[find(i)]=find(lookup[k])
  else:lookup[k]=i
groups={}
for i,r in enumerate(rows):groups.setdefault(find(i),[]).append(r)
master=[]
for g in groups.values():
 r=dict(max(g,key=lambda x:len(x['abstract'])))
 for k in ('source','module','source_id'):r[k]='; '.join(sorted({str(x[k]) for x in g if x[k]}))
 for k in ('doi','pmid'):
  if not r[k]:r[k]=next((x[k] for x in g if x[k]),'')
 master.append(r)
d=pd.DataFrame(master);d['title_year_key']=[''.join(c for c in unicodedata.normalize('NFKD',str(t).lower()) if c.isalnum())+str(y) if t else '' for t,y in zip(d.title,d.year)];d['possible_duplicate']=d.title_year_key.duplicated(False)&d.title_year_key.ne('');d.to_csv(out/'master.csv',index=False,encoding='utf-8-sig')
try:
 clean=d.apply(lambda c:c.map(lambda x:ILLEGAL_CHARACTERS_RE.sub('',x)[:32767] if isinstance(x,str) else x));clean.to_excel(out/'master.xlsx',index=False)
except Exception as e:print('Excel export failed; CSV preserved:',type(e).__name__)
print('All hits:',len(df),'Unique:',len(d),'Output:',out)
