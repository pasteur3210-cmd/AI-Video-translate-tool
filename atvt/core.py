"""Pure project, timeline, glossary, and translation checks (Python 3.11+)."""
from __future__ import annotations
import csv, hashlib, json, os, re, tempfile, uuid, shutil
from pathlib import Path
from datetime import datetime, timezone
from . import VERSION

class ToolError(RuntimeError): pass
def now(): return datetime.now(timezone.utc).isoformat()
def sha(path):
    h=hashlib.sha256()
    with open(path,'rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''): h.update(b)
    return h.hexdigest()
def digest(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
def atomic(path, text):
    path=Path(path); path.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix=path.name+'.',suffix='.partial',dir=path.parent)
    try:
        with os.fdopen(fd,'w',encoding='utf-8',newline='') as f: f.write(text); f.flush(); os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)
def write_json(path,obj): atomic(path,json.dumps(obj,ensure_ascii=False,indent=2)+'\n')
def read_json(path): return json.loads(Path(path).read_text(encoding='utf-8-sig'))
def csv_write(path,rows,fields):
    import io
    s=io.StringIO(newline=''); w=csv.DictWriter(s,fieldnames=fields,extrasaction='ignore'); w.writeheader(); w.writerows(rows)
    atomic(path,'\ufeff'+s.getvalue())
def ms(value):
    m=re.fullmatch(r'(\d+):(\d{2}):(\d{2})[,.](\d{3})',value.strip())
    if not m or int(m[2])>=60 or int(m[3])>=60: raise ToolError('Invalid timestamp: '+value)
    return ((int(m[1])*60+int(m[2]))*60+int(m[3]))*1000+int(m[4])
def tc(x):
    h,r=divmod(int(x),3600000); m,r=divmod(r,60000); s,r=divmod(r,1000)
    return f'{h:02}:{m:02}:{s:02},{r:03}'
def validate(cues,duration,allow_empty=False):
    if not isinstance(cues,list): raise ToolError('Track must be a list.')
    if not cues and not allow_empty: raise ToolError('No segments.')
    seen=set(); last=0
    for c in cues:
        k=c['id']; a=c['start_ms']; b=c['end_ms']
        if k in seen or type(a)!=int or type(b)!=int or a<last or b<=a or b>duration or not isinstance(c.get('text'),str) or not c['text'].strip():
            raise ToolError(f'Invalid/overlapping/out-of-range cue: {k} ({a}-{b}; duration {duration})')
        seen.add(k); last=b
    return cues
def parse_srt(path,prefix='S'):
    t=Path(path).read_text(encoding='utf-8-sig').replace('\r\n','\n').replace('\r','\n').strip()
    rows=[]
    for i,block in enumerate(re.split(r'\n\s*\n',t),1):
        lines=block.splitlines()
        if len(lines)<3 or not lines[0].strip().isdigit() or '-->' not in lines[1]: raise ToolError('Invalid SRT block '+str(i))
        a,b=lines[1].split('-->',1)
        text='\n'.join(lines[2:]).strip()
        rows.append(dict(id=f'{prefix}{i:03}',start_ms=ms(a),end_ms=ms(b.strip().split()[0]),text=text))
    return rows
def srt(cues):
    return '\n\n'.join(f"{i}\n{tc(c['start_ms'])} --> {tc(c['end_ms'])}\n{c['text'].strip()}" for i,c in enumerate(cues,1))+'\n'
def read_timed(path,prefix):
    p=Path(path)
    if p.suffix.lower()=='.srt': return parse_srt(p,prefix)
    rows=[]
    with p.open(encoding='utf-8-sig',newline='') as f:
        for i,r in enumerate(csv.reader(f,delimiter='\t'),1):
            if not r or not any(r): continue
            if i==1 and r[0].lower() in ('start','start_seconds'): continue
            if len(r)!=3: raise ToolError('TSV requires start seconds, end seconds, text')
            try: a,b=[round(float(x)*1000) for x in r[:2]]
            except (ValueError,OverflowError): raise ToolError('Invalid TSV seconds')
            rows.append(dict(id=f'{prefix}{len(rows)+1:03}',start_ms=a,end_ms=b,text=r[2]))
    return rows
def plain(t): return re.sub(r'\s+',' ',re.sub(r'<[^>]*>','',t)).strip()
def associate(subs,blocks):
    out=[]
    for c in subs:
        matches=[b for b in blocks if b['start_ms']<=c['start_ms'] and c['end_ms']<=b['end_ms']]
        out.append(dict(c,parent=matches[0]['id'] if len(matches)==1 else ''))
    return out
def mapping_issues(subs,blocks):
    by={b['id']:b for b in blocks}; issues=[]
    for c in subs:
        b=by.get(c.get('parent'))
        if not b or c['start_ms']<b['start_ms'] or c['end_ms']>b['end_ms']:
            issues.append('Unmapped/outside narration block: '+c['id'])
    for b in blocks:
        group=[c for c in subs if c.get('parent')==b['id']]
        if plain(' '.join(c['text'] for c in group))!=plain(b['text']):
            issues.append('Display text differs from narration: '+b['id'])
    return issues
DEFAULT_GLOSSARY=[
 dict(zh='電池管理系統',en='BMS',spoken='B M S'),dict(zh='電池管理系統識別碼',en='BMSID',spoken='B M S I D'),
 dict(zh='出貨檢驗',en='FQC',spoken='F Q C'),dict(zh='',en='OQC',spoken='O Q C'),
 dict(zh='',en='RMDU',spoken='R M D U'),dict(zh='',en='PSE',spoken='P S E'),
 dict(zh='',en='LTE',spoken='L T E'),dict(zh='',en='MAC',spoken='M A C'),
 dict(zh='',en='IP',spoken='I P'),dict(zh='',en='AC',spoken='A C'),dict(zh='',en='ID',spoken='I D'),
 dict(zh='序號',en='Serial Number',spoken=''),dict(zh='電池電量',en='State of Charge',spoken=''),
 dict(zh='電池健康度',en='State of Health',spoken=''),dict(zh='',en='SOC',spoken='S O C'),
 dict(zh='',en='SOH',spoken='S O H'),dict(zh='',en='CAN Bus',spoken='CAN Bus'),
 dict(zh='韌體',en='Firmware',spoken='')]
def profile_terms(model):
    terms=[dict(t) for t in DEFAULT_GLOSSARY]
    if model.upper()=='OPH-4941':
        terms.extend([dict(zh='',en='OPH-4941',spoken='O P H forty-nine forty-one'),dict(zh='',en='1.0.17',spoken='one point zero point seventeen')])
    return terms
def spoken_text(text,terms):
    pairs={t['en']:t['spoken'] for t in terms if t.get('en') and t.get('spoken')}
    if not pairs: return plain(text)
    pattern=r'(?<![\w])(?:'+ '|'.join(re.escape(x) for x in sorted(pairs,key=len,reverse=True))+r')(?![\w])'
    return re.sub(pattern,lambda m:pairs[m.group()],plain(text))
def review_terms(cues,terms):
    return [{'id':c['id'],'term':t['zh'],'approved_english':t['en']} for c in cues for t in terms if t.get('zh') and t['zh'] in c['text']]
def critical(text):
    # Literal numeric identifiers / comparators only: written-out numbers still require human checking.
    return re.findall(r'(?<!\w)(?:[A-Fa-f0-9]{2}(?::[A-Fa-f0-9]{2}){5}|\d+(?:[.,]\d+)*(?:%|°C)?)(?!\w)|[≤≥<>]',text)
def translation_request(rows,terms):
    return {'schema':1,'instructions':'Translate each segment to concise professional English. Keep IDs, times, numeric values, units, negation and test requirements. Do not invent facts. Return JSON object with translations [{id,en}]. Human technical review is mandatory.',
            'terms':[{'zh':t.get('zh',''),'en':t['en']} for t in terms if t.get('en')],
            'segments':[{'id':c['id'],'start_ms':c['start_ms'],'end_ms':c['end_ms'],'zh':c['text']} for c in rows]}
def import_translation(payload,source):
    raw=payload.get('translations') if isinstance(payload,dict) else None
    if not isinstance(raw,list): raise ToolError('Expected translations array.')
    mapped={}
    for item in raw:
        if not isinstance(item,dict) or not isinstance(item.get('id'),str) or not isinstance(item.get('en'),str) or not item['en'].strip() or item['id'] in mapped: raise ToolError('Invalid/duplicate translation ID.')
        mapped[item['id']]=item['en'].strip()
    if set(mapped)!={c['id'] for c in source}: raise ToolError('Missing or unexpected translation IDs.')
    blocks=[]; warnings=[]
    for i,c in enumerate(source,1):
        en=mapped[c['id']]
        if sorted(critical(c['text']))!=sorted(critical(en)): warnings.append(c['id']+': numeric/condition literals changed; compare original.')
        blocks.append(dict(id=f'B{i:03}',start_ms=c['start_ms'],end_ms=c['end_ms'],text=en,source_ids=[c['id']]))
    return blocks,warnings
def make_subtitles(blocks,actual_ends=None):
    out=[]
    for b in blocks:
        words=plain(b['text']).split()
        groups=[]; cur=''
        for word in words:
            candidate=(cur+' '+word).strip()
            if cur and len(candidate)>76: groups.append(cur); cur=word
            else: cur=candidate
        if cur: groups.append(cur)
        # Distribute time by characters. Approximation only, must be reviewed.
        a=b['start_ms']; end=(actual_ends or {}).get(b['id'],b['end_ms'])
        end=min(end,b['end_ms'])
        if end-a<len(groups): raise ToolError('Insufficient display time: '+b['id'])
        weights=[max(1,len(x)) for x in groups]; total=sum(weights); used=0; start=a
        for i,g in enumerate(groups):
            used+=weights[i]; n=end if i==len(groups)-1 else max(start+1,min(end-(len(groups)-i-1),a+round((end-a)*used/total)))
            import textwrap
            display='\n'.join(textwrap.wrap(g,width=42,break_long_words=False,break_on_hyphens=False))
            out.append(dict(id=f'S{len(out)+1:03}',start_ms=start,end_ms=n,text=display,parent=b['id'])); start=n
    return out
def subtitle_warnings(cues):
    out=[]
    for c in cues:
        length=(c['end_ms']-c['start_ms'])/1000
        if length<1 or length>6 or len(plain(c['text']))/length>17 or any(len(x)>42 for x in c['text'].splitlines()) or len(c['text'].splitlines())>2: out.append(c['id']+': readability review (duration/CPS/line length)')
    return out
def bilingual(en,zh):
    # Approximate interval overlap only; user must review the separately generated bilingual track.
    result=[]
    for c in en:
        matches=[x for x in zh if x['start_ms']<c['end_ms'] and x['end_ms']>c['start_ms']]
        if not matches: raise ToolError('No overlapping Chinese cue for '+c['id']+'; edit bilingual manually.')
        result.append(dict(c,text=c['text']+'\n'+' '.join(plain(x['text']) for x in matches)))
    return result
FOLDERS=['01_extract','02_asr','03_review','04_translation','05_voice','06_subtitles','07_export','logs','verification']
class Project:
    def __init__(self,root,data): self.root=Path(root).resolve(); self.data=data
    @classmethod
    def create(cls,parent,model,workflow,title,source,info):
        if not model.strip() or not title.strip(): raise ToolError('Model and title are required.')
        slug=re.sub(r'[^A-Za-z0-9_-]+','_',model+'_'+title).strip('_')[:75] or 'Project'
        root=Path(parent)/(slug+'_'+uuid.uuid4().hex[:8]); root.mkdir(parents=True)
        for sub in FOLDERS: (root/sub).mkdir()
        source=Path(source).resolve()
        data=dict(schema=1,version=VERSION,project_id=uuid.uuid4().hex,model=model,workflow=workflow,title=title,source=str(source),source_hash=sha(source),media=info,glossary=profile_terms(model),raw=[],zh=[],blocks=[],en_sub=[],bi_sub=[],approved={},voice=None,exports=[],created=now())
        obj=cls(root,data); obj.save(); return obj
    @classmethod
    def open(cls,file):
        file=Path(file); data=read_json(file)
        if data.get('schema')!=1: raise ToolError('Unsupported project schema.')
        obj=cls(file.parent,data)
        for k in ('raw','zh','blocks','en_sub','bi_sub'):validate(data[k],obj.duration,allow_empty=True)
        return obj
    def copy_as(self,parent,check=lambda:None):
        """Independent working copy; keep approved tracks/voice, not final export approvals."""
        parent=Path(parent).resolve()
        if parent==self.root or self.root in parent.parents:
            raise ToolError('Choose a folder outside the current project.')
        parent.mkdir(parents=True,exist_ok=True)
        slug=re.sub(r'[^A-Za-z0-9_-]+','_',self.data['model']+'_'+self.data['title']).strip('_')[:75] or 'Project'
        target=parent/(slug+'_'+uuid.uuid4().hex[:8])
        target.mkdir()
        try:
            def copy_file(src,dst):
                check()
                return shutil.copy2(src,dst)
            for folder in FOLDERS:
                check()
                if folder=='07_export' or not (self.root/folder).is_dir():
                    (target/folder).mkdir()
                else:shutil.copytree(self.root/folder,target/folder,copy_function=copy_file)
            data=json.loads(json.dumps(self.data))
            data.update(project_id=uuid.uuid4().hex,version=VERSION,exports=[],created=now(),
                        copied_from={'project_id':self.data['project_id'],'path':str(self.root)})
            obj=Project(target,data);obj.save();check()
            obj.event('PROJECT','COPY','Working copy; previous exports remain in original project.')
            return obj
        except Exception:
            shutil.rmtree(target)
            raise
    @property
    def duration(self): return self.data['media']['duration_ms']
    def save(self):
        self.data['updated']=now()
        write_json(self.root/'project.json',self.data)
    def source(self):
        p=Path(self.data['source'])
        if not p.is_file() or sha(p)!=self.data['source_hash']: raise ToolError('Source is missing or changed. Use Relink Source for an identical file.')
        return p
    def relink_source(self,path):
        path=Path(path).resolve()
        if not path.is_file() or sha(path)!=self.data['source_hash']:
            raise ToolError('Replacement source does not match original SHA-256.')
        self.data['source']=str(path);self.save();self.event('SOURCE','RELINKED','SHA-256 matched')
    def approve(self,key):
        validate(self.data[key],self.duration)
        if key=='blocks' and any('[TRANSLATE]' in c['text'] for c in self.data[key]):raise ToolError('English translation is incomplete.')
        self.data['approved'][key]={'hash':digest(self.data[key]),'time':now()}; self.save()
    def approved(self,key): return self.data['approved'].get(key,{}).get('hash')==digest(self.data[key])
    def set_track(self,key,rows):
        validate(rows,self.duration)
        old=self.data.get(key,[])
        if old and old!=rows:
            write_json(self.root/'verification'/'revisions'/f'{key}_{uuid.uuid4().hex}.json',old)
        self.data[key]=rows; self.data['approved'].pop(key,None)
        # Retain old drafts, but invalidate downstream approvals/cache.
        if key in ('raw','zh'):
            for k in ('blocks','en_sub','bi_sub'): self.data['approved'].pop(k,None)
            self.data['voice']=None
        elif key=='blocks':
            for k in ('en_sub','bi_sub'): self.data['approved'].pop(k,None)
            self.data['voice']=None
            self.data['en_sub']=associate(self.data['en_sub'],rows)
        elif key=='en_sub': self.data['approved'].pop('bi_sub',None)
        self.save()
        self.write_tracks()
    def write_tracks(self):
        for key,name in [('raw','02_asr/zh_raw'),('zh','03_review/zh_corrected'),('blocks','04_translation/en_narration'),('en_sub','06_subtitles/en_subtitles'),('bi_sub','06_subtitles/bilingual')]:
            if self.data[key]:
                atomic(self.root/(name+'.srt'),srt(self.data[key])); atomic(self.root/(name+'.txt'),'\n'.join(plain(c['text']) for c in self.data[key])+'\n')
    def event(self,stage,status,detail=''):
        line=json.dumps(dict(time=now(),stage=stage,status=status,detail=str(detail)[:2000]),ensure_ascii=False)
        with (self.root/'logs'/'execution.jsonl').open('a',encoding='utf-8') as f:f.write(line+'\n')
