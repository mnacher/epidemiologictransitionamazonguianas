"""Rebuild study tables offline, with S2 as a separate audit target."""
from pathlib import Path
import pandas as pd, zipfile, re, hashlib
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
root=Path(__file__).resolve().parent
D=root/'data'
O=root/'results'
O.mkdir(exist_ok=True)
def file(pattern):
    f,=D.glob(pattern)
    return f
def read(pattern,sheet=0,**kw):
    return pd.read_excel(file(pattern),sheet_name=sheet,**kw)
out={}
def save(name,frame):
    out[name]=frame
    frame.to_csv(O/(name+'.csv'),encoding='utf-8-sig')
sources=[]
for f in sorted(D.iterdir()):
    sources.append([f.name,hashlib.sha256(f.read_bytes()).hexdigest()])
save('Inputs',pd.DataFrame(sources,columns=['File','SHA256']))
s=read('Table_S1*').set_index('ID')
c=read('Transition*').set_index('record_id').reindex(s.index)
assert len(s)==301 and s.index.is_unique and (s['Initial screening']==c.Eligibility).all()
s['Pattern']=c['Transition pattern']
s['Regional']=s['Final status'].eq('Included') & s['Evidence category'].ne('Contextual')
first=s[s.Regional & c.Eligibility.eq('INCLUDE')]
save('Decision flow',s.groupby(['Initial screening','First reassessment','Final status'],dropna=False).size().to_frame('Records'))
save('Evidence',s.groupby(['Final status','Evidence category'],dropna=False).size().to_frame('Records'))
save('Patterns',pd.crosstab(first.Pattern,first['Evidence category'],margins=True))
save('Record audit',s[['Initial screening','First reassessment','Final status','Evidence category','Regional']].assign(Original_regional_pattern=first.Pattern))
assert len(first)==139 and s.Regional.sum()==168 and (s['Final status']=='Included').sum()==229
regions=['Acre','Amapá','Amazonas','Pará','Rondônia','Roraima','Tocantins','Guyana','Suriname']
def gbd(code,n):
    with zipfile.ZipFile(file('*'+code+'*.zip')) as z:
        x=pd.read_csv(z.open(next(a for a in z.namelist() if a.endswith('.csv'))))
    assert len(x)==n
    x['Location']=x.location_name.str.split(' (',regex=False).str[0]
    x['Scope']=x.Location.isin(regions).map({True:'Regional',False:'National context'})
    if 'year_start' in x:
        assert x.year_start.eq(1990).all() and x.year_end.eq(2023).all()
        x[['val','lower','upper']]*=100
    return x
t=gbd('162b47ef',510).pivot(index='Location',columns='year',values='val')
assert t.shape==(15,34) and not t.isna().any().any()
t['Change']=100*(t[2023]/t[1990]-1)
save('TFR',t)
def causes(code):
    x=gbd(code,60)
    x['cause']=x.cause_id.map({294:'All',409:'NCD',687:'Injuries',295:'CMNN'})
    assert x.cause.notna().all(),x.cause_id.unique()
    save(code,x[['Location','Scope','cause','val','lower','upper']])
    return x.pivot(index='Location',columns='cause',values='val')
m=causes('44335a15')
m['NCD_CMNN_factor']=(100+m.NCD)/(100+m.CMNN)
save('Mortality',m)
d=causes('cd223a9d')
a=causes('6f05aabd')
r=causes('98db2b2c')
b=pd.concat([d.All,d.NCD,100*((100+d.NCD)/(100+d.All)-1),a.All,r.All,r.NCD],axis=1)
b.columns=['Deaths','NCD deaths','Relative NCD share','DALYs','Crude DALY rate','Crude NCD DALY rate']
save('Burden',b)
u=gbd('35d79ee5',105)
save('Age intervals',u[['Location','age_name','val','lower','upper']])
age=u.pivot(index='Location',columns='age_name',values='val')[['0-6 days','7-27 days','<28 days','1-5 months','6-11 months','<1 year','12-23 months']]
save('Age changes',age)
inj=gbd('c63de8e1',225)
save('Injury intervals',inj[['Location','sex_name','cause_name','val','lower','upper']])
i=inj[inj.sex_name=='Both'].pivot(index='Location',columns='cause_name',values='val')
save('Injury',i)
save('HALE',gbd('708d68bc',15).set_index('Location')[['age_name','val','lower','upper']])
def cep(pattern):
    return read(pattern,'Données').groupby('annee_de_deces').valeur.sum()
fg=pd.DataFrame({'All causes':cep('*v1.xlsx'),'Deaths':cep('*Classes10ans*'),'Infant deaths':cep('*MoinsDe1an*')})
x=read('CepiDc_Guyane*','Source rates',header=2).set_index('Year')
def group(codes):
    return x[codes.split()].sum(axis=1,skipna=False)
fg['CMNN']=group('1 8.1 8.2 13 14 18')
fg['Without COVID']=fg.CMNN-x['18']
fg['NCD']=group('2 3 4 5 6 7 8.3 8.4 9 10 11 12 15')
fg['External']=x['17']
fg['Ill-defined']=x['16']
with pd.ExcelFile(file('3_Nais*')) as book:
    for y in range(2015,2025):
        h=book.parse(str(y),header=None)
        fg.loc[y,'Births']=h.loc[h[0]=='Guyane',2].item()
save('FG annual',fg)
rows=[]
for start,end in [(2015,2017),(2018,2020),(2021,2023),(2024,2024),(2015,2024)]:
    death,birth=fg.loc[start:end,['Infant deaths','Births']].sum()
    rows.append([str(start)+'–'+str(end) if start!=end else str(start),death,birth,1000*death/birth])
inf=pd.DataFrame(rows,columns=['Period','Deaths','Births','Rate']).set_index('Period')
save('FG infants',inf)
g=fg.loc[[2001,2023,2024],['CMNN','Without COVID','NCD','External','Ill-defined','All causes','Deaths']].T
for y in [2023,2024]:g[str(y)+' change']=100*(g[y]/g[2001]-1)
g['Mean change']=100*(fg.loc[2022:2024].mean()/fg.loc[2001:2003].mean()-1)
save('FG sensitivity',g)
print(g,inf,out['Patterns'],sep='\n')
# Reconcile reconstructed values against the independent published supplement.
ref=read('Table_S2*',None)
checks=[]
def check(tab,row,field,v,w,places=1):
    w=float(str(w).replace('−','-').replace('%','').replace(',',''))
    checks.append([tab,row,field,v,w,abs(v-w)<=.5*10**(-places)+1e-8])
for tab,frame in [('Infant mortality',age),('Fertility',t),('Deaths and DALYs',b),('Infant series',inf),('French Guiana causes',g)]:
    for j,row in enumerate(ref[tab].values):
        key=row[0]
        if tab=='Fertility':
            if '*' in key:continue
            vals=t.loc[key,[1990,2000,2010,2019,2023,'Change']]
        elif tab=='French Guiana causes':vals=g.iloc[j]
        else:vals=frame.loc[str(key)]
        for k,(field,v,w) in enumerate(zip(vals.index,vals,row[1:])):
            places=2 if (tab=='Fertility' and k<5) or (tab=='Infant series' and k==2) else 1
            check(tab,key,str(field),v,w,places)
rates=out['44335a15'].set_index(['Location','cause'])
for tab in ['Regional mortality','National mortality']:
    for loc,*values in ref[tab].values:
        for cause,value in zip(['All','CMNN','NCD','Injuries'],values):
            if '*' in loc:
                code={'All':'All causes','CMNN':'CMNN','NCD':'NCD','Injuries':'External'}[cause]
                check(tab,loc,cause,g.loc[code,'2023 change'],value)
            else:
                numbers=re.findall(r'[-+]?\d+(?:\.\d+)?',str(value).replace('−','-'))
                assert len(numbers)==3,(loc,value)
                for key,w in zip(['val','lower','upper'],numbers):
                    check(tab,loc,cause+' '+key,rates.loc[(loc,cause),key],w)
audit=pd.DataFrame(checks,columns=['Table','Row','Measure','Calculated','S2','Within rounding'])
save('S2 audit',audit)
print(len(audit),audit[~audit['Within rounding']].head(12))
save('UN from S2',ref['Fertility'].loc[lambda df:df.Location.str.endswith('*')])
save('Published infant rates',ref['French Guiana infants'])
assert (m.loc[regions,'NCD']<0).all() and (b.loc[regions,'NCD deaths']>0).all()
assert (i.loc[regions[:7],'Self-harm']>0).all() and (i.loc[regions[:7],'Transport injuries']<0).sum()==6
for name,df,unit,kind in [
 ('Fertility',t.loc[regions,1990:2023].T,'Births per woman','line'),
 ('Injuries',i.loc[regions,['Self-harm','Transport injuries','Interpersonal violence']],'Age-standardised mortality change (%)','barh'),
 ('NCDs',pd.concat([m.NCD.rename('Standardised mortality rate'),b[['NCD deaths','Crude NCD DALY rate']]],axis=1).loc[regions],'Change (%)','barh'),
 ('Early life',age.loc[regions,['<28 days','1-5 months','6-11 months']],'Mortality rate change (%)','barh'),
 ('French Guiana',fg[['All causes','Deaths']].div(fg.loc[2001,['All causes','Deaths']]).mul(100),'Index (2001 = 100)','line'),
 ('French Guiana causes',fg[['NCD','CMNN','External','Ill-defined']],'ESP 2013 rate per 100,000','line')]:
    ax=df.plot(kind=kind,figsize=(10,6),colormap='tab10',width=.82) if kind=='barh' else df.plot(figsize=(10,6),colormap='tab10',linewidth=2)
    if kind=='barh':ax.axvline(0,color='gray',lw=.8);ax.set_xlabel(unit);ax.set_ylabel('')
    else:ax.set_ylabel(unit);ax.set_xlabel('Year')
    ax.set_title(name+('   |   2001–2024' if 'French' in name else '   |   1990–2023'),loc='left',weight='bold')
    ax.legend(loc='upper left',bbox_to_anchor=(1,1),frameon=False)
    ax.spines[['top','right']].set_visible(False)
    plt.tight_layout();plt.savefig(O/(name+'.png'),dpi=180);plt.close()
with pd.ExcelWriter(O/'Transition_results.xlsx',engine='xlsxwriter',engine_kwargs={'options':{'strings_to_formulas':False,'strings_to_urls':False}}) as writer:
    for name,df in out.items():
        frame=df.reset_index()
        frame.to_excel(writer,sheet_name=name,index=False)
        sheet=writer.sheets[name]
        sheet.freeze_panes(1,1)
        sheet.autofilter(0,0,len(frame),len(frame.columns)-1)
        for j,key in enumerate(frame.columns):
            sheet.set_column(j,j,min(70,max(14,len(str(key))+4,frame[key].astype(str).str.len().max()+2)))
print('Check S2 audit before use.')
if not audit['Within rounding'].all():raise SystemExit('Differences against S2')
