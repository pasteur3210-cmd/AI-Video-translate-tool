"""Local Windows SAPI bridge. No online speech, no fake voice in production."""
from __future__ import annotations
import sys, wave, math, os, shutil, struct
from pathlib import Path
from .core import *
RATE=48000
def resource(relative):
    base=Path(getattr(sys,'_MEIPASS',Path(__file__).resolve().parents[1]))
    return base/relative
def frames(path):
    with wave.open(str(path),'rb') as w:
        if (w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getcomptype())!=(1,2,RATE,'NONE'):raise ToolError('Expected mono PCM16 48 kHz.')
        n=w.getnframes()
        if n<=0:raise ToolError('Empty WAV.')
        return n
def normalize(src,dest,ffmpeg,runner,tempo=1):
    args=[ffmpeg,'-nostdin','-y','-v','error','-i',src,'-vn']
    if tempo!=1:args+=['-af',f'atempo={tempo:.8f}']
    args+=['-ac','1','-ar',str(RATE),'-c:a','pcm_s16le',dest]
    runner.run(args);return frames(dest)
def sapi_list(runner):
    if os.name!='nt':raise ToolError('Windows System.Speech needs Windows 11.')
    out=runner.run(['powershell.exe','-NoProfile','-NonInteractive','-ExecutionPolicy','RemoteSigned','-File',resource('scripts/speech_bridge.ps1'),'-ListVoices'])
    try: return json.loads(out.strip().lstrip('\ufeff'))
    except ValueError:raise ToolError('Voice enumeration did not return valid JSON.')
def render_sapi(text,voice,rate,dest,runner):
    if os.name!='nt':raise ToolError('Windows System.Speech needs Windows 11.')
    request=Path(dest).with_suffix('.json')
    write_json(request,{'text':text,'voice':voice,'rate':rate,'output':str(Path(dest).resolve())})
    try:runner.run(['powershell.exe','-NoProfile','-NonInteractive','-ExecutionPolicy','RemoteSigned','-File',resource('scripts/speech_bridge.ps1'),'-Request',request])
    finally:request.unlink(missing_ok=True)
    if not Path(dest).is_file():raise ToolError('SAPI returned no WAV.')
def budget(block,guard_ms=80):
    n=(block['end_ms']-block['start_ms']-guard_ms)*RATE//1000
    if n<=0:raise ToolError('Narration window too short.')
    return n
def cache_key(block,terms,voice,maxrate=4,maxtempo=1.15):
    return digest([VERSION,block['text'],spoken_text(block['text'],terms),block['end_ms']-block['start_ms'],voice,maxrate,maxtempo])
def fit_block(block,terms,voice,folder,ffmpeg,runner,renderer=render_sapi,maxrate=4,maxtempo=1.15):
    lim=budget(block);folder.mkdir(parents=True,exist_ok=True)
    key=cache_key(block,terms,voice,maxrate,maxtempo); dest=folder/(key+'.wav'); receipt=folder/(key+'.json')
    if dest.exists() and receipt.exists():
        info=read_json(receipt)
        if info.get('hash')==sha(dest) and frames(dest)<=lim:return dest,info
    raw=folder/(key+'.raw.wav'); pcm=folder/(key+'.temp.wav'); best=folder/(key+'.best.wav'); fitted=folder/(key+'.fit.wav')
    try:
        best_n=None;best_rate=0
        for r in range(maxrate+1):
            runner.check();renderer(spoken_text(block['text'],terms),voice,r,raw,runner)
            n=normalize(raw,pcm,ffmpeg,runner)
            if best_n is None or n<best_n:shutil.copyfile(pcm,best);best_n=n;best_rate=r
            if n<=lim:
                shutil.copyfile(pcm,fitted); rate=r;tempo=1;break
        else:
            tempo=best_n/lim*1.003; rate=best_rate
            if tempo>maxtempo:raise ToolError(f'NEEDS EDIT: {best_n/RATE:.3f}s exceeds {(lim/RATE):.3f}s at rate {rate}.')
            normalize(best,fitted,ffmpeg,runner,tempo)
            if frames(fitted)>lim:raise ToolError('NEEDS EDIT: fitted speech still exceeds window.')
        os.replace(fitted,dest)
        info=dict(rate=rate,tempo=tempo,spoken_seconds=frames(dest)/RATE,hash=sha(dest),status='PASS' if rate==0 and tempo==1 else 'REVIEW SPEED')
        write_json(receipt,info);return dest,info
    finally:
        for x in (raw,pcm,best,fitted):x.unlink(missing_ok=True)
def compose(blocks,files,duration,dest):
    validate(blocks,duration)
    total=round(duration*RATE/1000); temp=Path(dest).with_suffix('.partial.wav')
    cursor=0
    def zeros(w,count):
        while count:
            k=min(count,65536);w.writeframesraw(bytes(k*2));count-=k
    try:
        with wave.open(str(temp),'wb') as w:
            w.setnchannels(1);w.setsampwidth(2);w.setframerate(RATE)
            for b,f in zip(blocks,files):
                start=round(b['start_ms']*RATE/1000);n=frames(f)
                if start<cursor or start+n>round(b['end_ms']*RATE/1000) or start+n>total:raise ToolError('Narration overlap or overflow.')
                zeros(w,start-cursor)
                with wave.open(str(f),'rb') as src:
                    while True:
                        chunk=src.readframes(65536)
                        if not chunk:break
                        w.writeframesraw(chunk)
                cursor=start+n
            if len(files)!=len(blocks):raise ToolError('Incomplete segments.')
            zeros(w,total-cursor)
        if frames(temp)!=total:raise ToolError('Master sample count mismatch.')
        os.replace(temp,dest)
    finally:temp.unlink(missing_ok=True)
def build_master(project,voice,ffmpeg,runner,renderer=render_sapi,maxrate=4,maxtempo=1.15):
    if not project.approved('blocks'):raise ToolError('Approve English narration before generating voice.')
    data=project.data;blocks=validate(data['blocks'],project.duration)
    if renderer is render_sapi:
        enabled=[x['name'] for x in sapi_list(runner) if x['culture']=='en-US']
        if voice not in enabled:raise ToolError('Selected Windows voice is not available: '+voice)
    folder=project.root/'05_voice'; cache=folder/'segments';files=[];rows=[]; failed=[]
    # invalidate the master before a new run; do not silently fall back to old voice
    data['voice']=None;project.save()
    for i,b in enumerate(blocks,1):
        runner.check();runner.notify(f'Narration {i}/{len(blocks)}: {b["id"]}')
        row=dict(id=b['id'],start_ms=b['start_ms'],end_ms=b['end_ms'])
        try:
            f,info=fit_block(b,data['glossary'],voice,cache,ffmpeg,runner,renderer,maxrate,maxtempo)
            files.append(f);row.update(info);row['actual_end_ms']=b['start_ms']+round(info['spoken_seconds']*1000)
        except CancelledProxy: raise
        except Exception as e:
            if runner.cancel.is_set():raise
            failed.append(b['id']);row.update(status='NEEDS EDIT',reason=str(e))
        rows.append(row)
    fields=['id','start_ms','end_ms','actual_end_ms','spoken_seconds','rate','tempo','status','reason']
    csv_write(folder/'voice_timing.csv',rows,fields)
    if failed:raise ToolError('Narration requires review: '+', '.join(failed)+'. See voice_timing.csv.')
    dest=folder/'english_master.wav';compose(blocks,files,project.duration,dest)
    runner.run([ffmpeg,'-nostdin','-y','-v','error','-i',dest,'-c:a','libmp3lame','-b:a','128k',folder/'english.mp3'])
    data['voice']=dict(name=voice,master=str(dest.relative_to(project.root)),hash=sha(dest),blocks_hash=digest(blocks),glossary_hash=digest(data['glossary']),reviewed=False,actual_ends={r['id']:r['actual_end_ms'] for r in rows})
    project.save();return dest
# Imported master is optional; must correspond to reviewed English narration.
def import_master(project,path,ffmpeg,runner):
    if not project.approved('blocks'):raise ToolError('Approve English narration first.')
    folder=project.root/'05_voice';tmp=folder/'import.normalized.wav';dest=folder/'english_master.wav'
    project.data['voice']=None;project.save()
    try:
        n=normalize(path,tmp,ffmpeg,runner);target=round(project.duration*RATE/1000)
        if abs(n-target)>RATE*.15:raise ToolError('Imported audio length differs by >150 ms.')
        if n>target:
            with wave.open(str(tmp),'rb') as w:
                w.setpos(target);tail=w.readframes(n-target)
            if any(abs(x[0])>8 for x in struct.iter_unpack('<h',tail)):raise ToolError('Imported audio exceeds video and has non-silent tail.')
        runner.run([ffmpeg,'-nostdin','-y','-v','error','-i',tmp,'-af','apad','-t',str(target/RATE),'-c:a','pcm_s16le',dest])
        if frames(dest)!=target:raise ToolError('Imported master sample count mismatch.')
        runner.run([ffmpeg,'-nostdin','-y','-v','error','-i',dest,'-c:a','libmp3lame','-b:a','128k',folder/'english.mp3'])
        project.data['voice']=dict(name='Imported audio',master=str(dest.relative_to(project.root)),hash=sha(dest),blocks_hash=digest(project.data['blocks']),glossary_hash=digest(project.data['glossary']),reviewed=False,actual_ends={})
        project.save();return dest
    finally:tmp.unlink(missing_ok=True)
def verify_master(project,require_review=True):
    d=project.data;v=d.get('voice')
    if not v or not project.approved('blocks') or v['blocks_hash']!=digest(d['blocks']) or v['glossary_hash']!=digest(d['glossary']):raise ToolError('English voice is missing or stale.')
    if require_review and not v.get('reviewed'):raise ToolError('Listen to and approve English voice first.')
    p=project.root/v['master']
    if not p.is_file() or sha(p)!=v['hash'] or frames(p)!=round(project.duration*RATE/1000):raise ToolError('Master WAV is missing, changed or incorrect length.')
    return p
# avoid circular import
from .media import Cancelled as CancelledProxy
