"""Build pathways.js from the CMS LTCSP pathway forms (12/3/26).

Run:  python3 tools/build_pathways.py "<folder with the CMS-200xx .docx files>" [converted-doc-folder]
  - .doc-only pathways must first be converted:  textutil -convert docx -output conv/<name>.docx <name>.doc
  - Wording is taken from the CMS forms unedited. Critical element keys (c1, c2, ...) follow form order and
    are stored in pathway_audits.results. If CMS reorders a form, do NOT rebuild over live data without a key map.
  - After a rebuild, check the printed summary: every pathway should show CE > 0 and notfound 0.
"""
import sys, zipfile, re, json, os, glob
from xml.etree import ElementTree as ET
W='{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
def rev(path):
    z=zipfile.ZipFile(path)
    for n in z.namelist():
        if 'footer' in n or 'header' in n:
            t=re.sub(r'<[^>]+>','',z.read(n).decode('utf8','ignore'))
            m=re.search(r'\((\d{1,2}/\d{4})\)',t)
            if m: return m.group(1)
    return ''
def paras(path):
    z=zipfile.ZipFile(path); root=ET.fromstring(z.read('word/document.xml'))
    out=[]
    for el in root.find(W+'body').iter(W+'p'):
        t=''.join(x.text or '' for x in el.iter(W+'t'))
        t=re.sub(r'\s*FORMCHECKBOX\s*',' ☐ ',t)
        t=re.sub(r'[ \t ]+',' ',t).strip()
        if not t: continue
        runs=[r for r in el.findall(W+'r') if ''.join(x.text or '' for x in r.iter(W+'t')).strip()]
        def isb(r):
            b=r.find(W+'rPr/'+W+'b'); return b is not None and b.get(W+'val') not in ('0','false')
        bold=bool(runs) and isb(runs[0])
        st=el.find(W+'pPr/'+W+'pStyle'); st=st.get(W+'val') if st is not None else ''
        out.append((t,bold or st.startswith('Heading'),st))
    return out
BOX='☐'
INLINE=re.compile(r'^(.*?)\s*'+BOX+r'?\s*\bYes\s*'+BOX+r'?\s*No\b\s*(.*)$')
CITE=re.compile(r'^(?:'+BOX+r'\s*)?If No,?\s*(?:cite\s*)?(.*F\s?\d{3}.*)$',re.I)
TAG=re.compile(r'F\s?(\d{3})')
def clean(t): return re.sub(r'\s+',' ',t.replace(BOX,' ')).strip(' ')
def parse(path):
    ps=paras(path)
    secs=[];ces=[];other='';intro=[];cur=None;pend=[];in_ce=False
    def sec(title):
        nonlocal cur
        cur={'t':title,'i':[]};secs.append(cur)
    for t,b,st in ps:
        c=clean(t)
        if re.match(r'^Other Tags',c,re.I): other=c; in_ce=False; pend=[]; continue
        m=INLINE.match(t)
        if m and not clean(m.group(1)) and not TAG.search(m.group(2)) and len(c)<40: continue
        if m and TAG.search(m.group(2)) and ('?' in clean(m.group(1)) or not clean(m.group(1))):
            q=clean(m.group(1)); rest=clean(m.group(2))
            if not q:
                # question is the nearest earlier paragraph ending in '?'
                if cur:
                    for j in range(len(cur['i'])-1,max(-1,len(cur['i'])-4),-1):
                        if '?' in cur['i'][j]: q=cur['i'].pop(j); break
                if not q: q='[QUESTION NOT FOUND]'
            if q=='Closure-Administrator?' and cur and cur['i']: q=cur['i'].pop()+' '+q
            q=re.sub(r'^\d+\.\s*','',q)
            note=re.sub(r'^(F\s?\d{3}(\s*(,|and/or|and|or)\s*)?)+','',rest).strip(' ,')
            ces.append({'q':q,'tags':['F'+x for x in TAG.findall(rest)],'sub':[],'na':bool(re.search(r'\bN/?A\b',rest)),'note':note,'sec':cur['t'] if cur else ''}); continue
        m=CITE.match(c)
        if m and (in_ce or pend):
            if pend:
                ces.append({'q':pend[0],'sub':pend[1:],'tags':['F'+x for x in TAG.findall(m.group(1))],'na':False,'sec':''}); pend=[]
            elif ces: ces[-1]['tags']+= ['F'+x for x in TAG.findall(m.group(1))]
            continue
        if in_ce:
            m2=re.match(r'^(.*\?)\s*If No, cite (F\d{3})\.?$',c)
            if m2 and not pend:
                ces.append({'q':m2.group(1),'sub':[],'tags':[m2.group(2)],'na':False,'sec':''}); continue
            if re.match(r'^(NA|N/A)[,\.: ]',c):
                if ces and not pend: ces[-1]['na']=True; ces[-1]['natxt']=c
                continue
            pend.append(c); continue
        if re.match(r'^Critical Element',c,re.I): in_ce=True; pend=[]; continue
        if b and len(c)<160 and '?' not in c:
            sec(c.rstrip(':')); continue
        if cur is None:
            if intro and len(' '.join(intro))>300: sec('Guidance'); cur['i'].append(c)
            else: intro.append(c)
        else: cur['i'].append(c)
    return {'intro':' '.join(intro),'secs':[s for s in secs if s['i'] or True],'ces':ces,'other':other,'left':pend}
SRC=sys.argv[1]
CONV=sys.argv[2] if len(sys.argv)>2 else "conv"
OUT=os.path.join(os.path.dirname(os.path.abspath(__file__)),"..","pathways.js")
files={}
for f in glob.glob(SRC+'/*.docx')+glob.glob(CONV+'/*.docx'):
    m=re.match(r'CMS-(\d{5})\s+(.*?)\s*\.docx',os.path.basename(f)); files[m.group(1)]=(m.group(2).strip(),f)
res={}
for k in sorted(files):
    name,f=files[k]; r=parse(f); r['id']=k; r['rev']=rev(f); r['name']=name; r['src']='conv' if f.startswith(CONV) else 'docx'; res[k]=r
    tags=sorted({t for c in r['ces'] for t in c['tags']})
    print(r['rev'].ljust(8),k,name[:34].ljust(34),r['src'],'secs',len(r['secs']),'items',sum(len(s['i']) for s in r['secs']),'CE',len(r['ces']),'left',len(r['left']),'intro',len(r['intro']),' '.join(tags))

NAMES={'20056':'Medication Administration','20076':'Pain Management','20082':'Unnecessary Medications','20069':'Communication and Sensory','20067':'Behavioral and Emotional Status','20072':'General Critical Element Pathway','20054':'Infection Prevention, Control and Immunization','20120':'Positioning, Mobility and Range of Motion','20062':'Sufficient and Competent Nurse Staffing','20073':'Hospice and End of Life','20068':'Urinary Catheter or UTI'}
FAC={'20052','20053','20054','20055','20056','20057','20058','20061','20062','20063','20089','20091','20140'}
out=[]
for k in sorted(res):
    r=res[k]
    out.append({'id':k,'name':NAMES.get(k,r['name']),'rev':r['rev'],'scope':'facility' if k in FAC else 'resident','intro':r['intro'],
      'secs':[{'t':x['t'],'i':x['i']} for x in r['secs'] if x['i']],
      'ces':[{'k':'c%d'%(i+1),'q':c['q'],'sub':c['sub'],'tags':list(dict.fromkeys(c['tags'])),'na':c['na'],'note':c.get('note') or c.get('natxt',''),'sec':c.get('sec','')} for i,c in enumerate(r['ces'])],
      'other':r['other']})
js='// Built by tools/build_pathways.py from the CMS LTCSP pathway forms (CMS-20052 to CMS-20140). Wording is CMS text, unedited.\n// Critical element keys (c1, c2, ...) are stored in audit data. Never renumber; rebuild only from the same form order.\nwindow.PATHWAYS='+json.dumps(out,ensure_ascii=False,separators=(',',':'))+';\n'
open(OUT,'w').write(js)
print('bytes',len(js),'pathways',len(out),'CE',sum(len(p['ces']) for p in out),'notfound',sum(1 for p in out for c in p['ces'] if 'NOT FOUND' in c['q']),'empty-q',sum(1 for p in out for c in p['ces'] if len(c['q'])<25))
print('tags',len({t for p in out for c in p['ces'] for t in c['tags']}))
for p in out:
    if p['id'] in('20082','20089','20057'): print(p['id'],[ (c['k'],c['q'][:50],c['tags']) for c in p['ces']][:6], len(p['secs']))
