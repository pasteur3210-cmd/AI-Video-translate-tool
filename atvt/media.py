"""External process runner, probe, ASR and export; no network."""
from __future__ import annotations
import json, os, subprocess, time, threading, queue, uuid, shutil, wave, tempfile, locale, codecs
from pathlib import Path
from .core import *
from .export_options import QUALITIES, style_options, burn_filter, encoding_options, size_summary
class Cancelled(ToolError): pass
def decode_process(data):
    """UTF BOM / strict UTF8 first, then Windows ANSI/OEM; never mojibake UTF8 replacement first."""
    if data.startswith((codecs.BOM_UTF16_LE,codecs.BOM_UTF16_BE)):return data.decode('utf-16',errors='replace')
    try:return data.decode('utf-8-sig')
    except UnicodeDecodeError:pass
    encodings=[locale.getpreferredencoding(False)]
    if os.name=='nt':
        import ctypes
        encodings=['cp'+str(ctypes.windll.kernel32.GetACP()),'cp'+str(ctypes.windll.kernel32.GetOEMCP())]+encodings
    for encoding in dict.fromkeys(encodings):
        try:return data.decode(encoding)
        except (UnicodeError,LookupError):pass
    return data.decode('utf-8',errors='replace')

def ascii_work_root():
    """A writable ASCII path is needed only for native Whisper narrow-path I/O."""
    candidates=[tempfile.gettempdir(),os.environ.get('TEMP'),os.environ.get('TMP'),os.environ.get('LOCALAPPDATA')]
    for candidate in dict.fromkeys(x for x in candidates if x):
        p=Path(candidate)
        if os.name=='nt' and not str(p).isascii():
            try:
                import ctypes
                buf=ctypes.create_unicode_buffer(32768)
                n=ctypes.windll.kernel32.GetShortPathNameW(str(p),buf,len(buf))
                if 0<n<len(buf):p=Path(buf.value)
            except Exception:pass
        if p.is_dir() and str(p).isascii():
            try:
                with tempfile.NamedTemporaryFile(dir=p):pass
                return p
            except OSError:pass
    raise ToolError('No writable ASCII temporary directory for Whisper. Set TEMP and TMP to an existing writable English-path folder, then restart.')

def whisper_help(path,runner):
    exe=Path(path).resolve()
    if str(exe).isascii():
        return runner.run([exe,'-h'],cwd=exe.parent)
    root=ascii_work_root()
    with tempfile.TemporaryDirectory(prefix='atvt_whisper_help_',dir=root) as tmp:
        stage=Path(tmp)
        for src,dst in [(exe,stage/'whisper-cli.exe')]+[(p,stage/p.name) for p in exe.parent.glob('*.dll')]:
            runner.check();shutil.copyfile(src,dst)
        return runner.run([stage/'whisper-cli.exe','-h'],cwd=stage)

def whisper_run(whisper,model,audio,out,threads,runner):
    paths=[Path(x).resolve() for x in (whisper,model,audio,out)]
    exe,model,audio,out=paths
    def invoke(exe,model,audio,out):
        runner.run([exe,'-m',model,'-f',audio,'-l','zh','-t',str(threads),'-ng','-otxt','-osrt','-of',out],cwd=exe.parent)
    if all(str(p).isascii() for p in paths):
        invoke(exe,model,audio,out)
        return
    # Native narrow-path loader can corrupt Unicode argv. Stage only when required.
    runner.notify('Preparing ASCII-path Whisper workspace...')
    root=ascii_work_root()
    needed=sum(p.stat().st_size for p in [exe,model,audio])+sum(p.stat().st_size for p in exe.parent.glob('*.dll'))
    if shutil.disk_usage(root).free<needed+64*1024*1024:raise ToolError('Insufficient temporary space for Unicode-path Whisper staging.')
    with tempfile.TemporaryDirectory(prefix='atvt_whisper_',dir=root) as scratch:
        stage=Path(scratch)
        if not str(stage).isascii():raise ToolError('Whisper temporary path is not ASCII.')
        e=stage/'whisper-cli.exe';m=stage/'model.bin';a=stage/'audio.wav';o=stage/'result'
        for src,dst in [(exe,e),(model,m),(audio,a)]+[(p,stage/p.name) for p in exe.parent.glob('*.dll')]:
            runner.check();shutil.copyfile(src,dst)
        invoke(e,m,a,o)
        for ext in ('.srt','.txt'):
            f=o.with_suffix(ext)
            if f.is_file():shutil.copyfile(f,out.with_suffix(ext))
        runner.check()

class Runner:
    def __init__(self,log=None,notify=lambda msg:None):
        self.cancel=threading.Event(); self.log=Path(log) if log else None; self.notify=notify
    def check(self):
        if self.cancel.is_set(): raise Cancelled('Job cancelled.')
    def run(self,args,cwd=None):
        self.check(); args=[str(x) for x in args]
        kwargs={'creationflags':subprocess.CREATE_NO_WINDOW|subprocess.CREATE_NEW_PROCESS_GROUP} if os.name=='nt' else {'start_new_session':True}
        try:p=subprocess.Popen(args,cwd=cwd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,**kwargs)
        except OSError as e: raise ToolError('Cannot launch dependency: '+str(e))
        while True:
            try: out,err=p.communicate(timeout=.25); break
            except subprocess.TimeoutExpired:
                if self.cancel.is_set():
                    if os.name=='nt': subprocess.run(['taskkill','/PID',str(p.pid),'/T','/F'],capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW)
                    else:
                        import signal
                        try:os.killpg(p.pid,signal.SIGTERM)
                        except ProcessLookupError:pass
                    try:p.communicate(timeout=3)
                    except subprocess.TimeoutExpired:p.kill();p.communicate()
                    raise Cancelled('Job cancelled.')
        if self.log:
            self.log.parent.mkdir(parents=True,exist_ok=True)
            with self.log.open('a',encoding='utf-8') as f: f.write(f'\n[{now()}] {Path(args[0]).name} exit={p.returncode}\n'+decode_process(err)[-16000:]+'\n')
        if p.returncode: raise ToolError(f'{Path(args[0]).name} failed ({p.returncode}): '+decode_process(err)[-1500:])
        self.check()
        return decode_process(out)
def probe(path,ffprobe,runner):
    j=json.loads(runner.run([ffprobe,'-v','error','-show_streams','-show_format','-of','json',str(path)]))
    vs=[v for v in j['streams'] if v['codec_type']=='video' and not v.get('disposition',{}).get('attached_pic')]
    if not vs: raise ToolError('No video stream.')
    v=vs[0]; aud=[a for a in j['streams'] if a['codec_type']=='audio']
    try:
        start=float(v.get('start_time',0)); d=float(v.get('duration') or j['format']['duration'])
        if d<=0 or d>10800: raise ValueError()
    except (ValueError,KeyError,TypeError):raise ToolError('Unknown/invalid video duration; supported maximum 3 h.')
    return dict(duration_ms=round(d*1000),duration_seconds=d,start_seconds=start,video_index=v['index'],width=v['width'],height=v['height'],codec=v['codec_name'],fps=v.get('avg_frame_rate','0/0'),audio=[{'index':a['index'],'start_seconds':float(a.get('start_time',0)), 'codec':a['codec_name']} for a in aud],streams=j['streams'],format=j['format'])
def extract(project,ffmpeg,runner,audio_index=0):
    source=project.source(); a=project.data['media']['audio']
    if not a or not 0<=audio_index<len(a):raise ToolError('No selected audio stream. Import a transcript instead.')
    dest=project.root/'01_extract/zh_input.wav'; temp=dest.with_suffix('.partial.wav')
    off=a[audio_index]['start_seconds']-project.data['media']['start_seconds']
    filt='aresample=16000'
    if off>0:filt+=f',adelay={round(off*1000)}:all=1'
    if off<0:filt+=f',atrim=start={-off:.6f},asetpts=PTS-STARTPTS'
    filt+=',apad'
    try:
        runner.run([ffmpeg,'-nostdin','-y','-v','error','-i',source,'-map',f"0:{a[audio_index]['index']}",'-vn','-af',filt,'-ac','1','-ar','16000','-c:a','pcm_s16le','-t',str(project.duration/1000),temp])
        with wave.open(str(temp),'rb') as w:
            if w.getnframes()==0 or w.getframerate()!=16000 or w.getnchannels()!=1:raise ToolError('Extraction produced invalid audio.')
        os.replace(temp,dest)
        return dest
    finally:temp.unlink(missing_ok=True)
def transcribe(project,ffmpeg,whisper,model,threads,runner,audio_index=0):
    audio=extract(project,ffmpeg,runner,audio_index)
    if not Path(model).is_file():raise ToolError('Whisper multilingual model not found.')
    if not 1<=int(threads)<=64:raise ToolError('CPU threads must be 1-64.')
    out=project.root/'02_asr'/('run_'+uuid.uuid4().hex[:8])
    runner.notify('Recognizing Chinese locally (duration varies)...')
    whisper_run(whisper,model,audio,out,threads,runner)
    f=out.with_suffix('.srt')
    if not f.is_file():raise ToolError('Whisper did not return subtitle output.')
    raw=parse_srt(f,'C')
    # Clamp only minor model boundary rounding; reject actual out-of-range/overlap.
    for cue in raw:
        if project.duration<cue['end_ms']<=project.duration+100:cue['end_ms']=project.duration
    validate(raw,project.duration)
    project.set_track('raw',raw);project.set_track('zh',[dict(c) for c in raw])
    project.event('ASR','REVIEW',str(len(raw))+' cues')
    return raw
def export_video(project,ffmpeg,ffprobe,runner,voice_mode,sub_lang,sub_mode,quality,*,destination=None,style=None,custom_crf=21):
    source=project.source(); data=project.data; info=data['media']
    if voice_mode not in ('English','Original Chinese') or sub_mode not in ('Switchable','Burn-in','Sidecar only') or sub_lang not in ('English','Chinese','Bilingual','None') or quality not in QUALITIES:raise ToolError('Invalid export options.')
    if abs(info['start_seconds'])>.05:raise ToolError('Nonzero video start time is unsupported in this RC. Normalize source first.')
    cues=[]
    key={'English':'en_sub','Chinese':'zh','Bilingual':'bi_sub'}.get(sub_lang)
    if key:
        if not project.approved(key):raise ToolError('Approve selected subtitle track first.')
        cues=validate(data[key],project.duration)
    if voice_mode=='English':
        from .voice import verify_master
        audio=verify_master(project)
    else:
        if not info['audio']:raise ToolError('Source has no audio.')
        audio=None
        if abs(info['audio'][0]['start_seconds']-info['start_seconds'])>.05:raise ToolError('Nonzero original audio offset requires normalization first.')
    selected_style=style_options(style)
    vf,crf=encoding_options(quality,custom_crf)
    parent=Path(destination).resolve() if destination else project.root/'07_export'
    if not parent.is_dir():raise ToolError('Export destination does not exist. Choose an existing folder.')
    if shutil.disk_usage(parent).free < max(100*1024*1024,source.stat().st_size*2):raise ToolError('Insufficient output disk space.')
    root=parent/('Run_'+datetime.now().strftime('%Y%m%d_%H%M%S')+'_'+uuid.uuid4().hex[:6]);root.mkdir()
    base='Training_'+('EN' if audio else 'ZH')+'_'+sub_lang+'_'+sub_mode.replace(' ','_')+'_'+quality
    side=root/(base+'.srt'); out=root/(base+'.mp4'); temp=root/'output.partial.mp4'
    if cues:atomic(side,srt(cues))
    args=[ffmpeg,'-nostdin','-y','-v','error','-i',source]
    if audio:args+=['-i',audio]
    soft=bool(cues and sub_mode=='Switchable'); burn=bool(cues and sub_mode=='Burn-in')
    if soft:args+=['-i',side]
    args+=['-map',f"0:{info['video_index']}",'-map','1:a:0' if audio else f"0:{info['audio'][0]['index']}"]
    if soft:args+=['-map',f"{2 if audio else 1}:s:0"]
    if burn:
        # Controlled relative SRT name avoids Windows drive colon/filter escaping.
        shutil.copyfile(side,root/'burn.srt')
        vf.append(burn_filter(sub_lang,selected_style))
    transcode=bool(vf or info['codec']!='h264' or quality in ('High Quality','Custom'))
    if vf:args+=['-vf',','.join(vf)]
    if transcode:args+=['-c:v','libx264','-crf',str(crf),'-preset','fast','-pix_fmt','yuv420p']
    else:args+=['-c:v','copy']
    if not audio:args+=['-af','apad']
    args+=['-c:a','aac','-b:a','96k' if quality=='Compact' else '128k','-metadata:s:a:0','language='+('eng' if audio else 'zho')]
    if soft:args+=['-c:s','mov_text','-metadata:s:s:0','language='+('zho' if sub_lang=='Chinese' else 'eng' if sub_lang=='English' else 'mul'),'-disposition:s:0','default']
    args+=['-t',f"{info['duration_seconds']:.6f}",'-movflags','+faststart',temp]
    ospec={'voice':voice_mode,'subtitle_language':sub_lang,'subtitle_mode':sub_mode,'quality':quality,'encoding_crf':crf if transcode else None,'subtitle_style':selected_style if burn else None}
    try:
        runner.notify('Rendering MP4...')
        runner.run(args,cwd=root)
        result=probe(temp,ffprobe,runner); st=result['streams']
        if sum(s['codec_type']=='subtitle' for s in st)!=int(soft) or sum(s['codec_type']=='audio' for s in st)!=1:raise ToolError('Output stream verification failed.')
        if abs(result['duration_ms']-project.duration)>100:raise ToolError('Output duration mismatch.')
        audio_stream=next(s for s in st if s['codec_type']=='audio')
        audio_duration=float(audio_stream.get('duration',0))
        if abs(audio_duration-info['duration_seconds'])>.15:raise ToolError('Output audio duration mismatch.')
        if quality in ('Preserve','High Quality','Custom') and (result['width'],result['height'])!=(info['width'],info['height']):raise ToolError('Preserve resolution mismatch.')
        runner.notify('Verifying full audio/video decode...')
        runner.run([ffmpeg,'-nostdin','-v','error','-xerror','-i',temp,'-map','0:v:0','-map','0:a:0','-f','null','-'])
        if soft:
            check=root/'verify.srt';runner.run([ffmpeg,'-nostdin','-y','-v','error','-i',temp,'-map','0:s:0',check])
            got=parse_srt(check)
            if len(got)!=len(cues) or any(plain(x['text'])!=plain(y['text']) or abs(x['start_ms']-y['start_ms'])>20 or abs(x['end_ms']-y['end_ms'])>20 for x,y in zip(got,cues)):raise ToolError('Embedded subtitles differ from approved track.')
        if sha(source)!=data['source_hash']:raise ToolError('Source changed during export.')
        os.replace(temp,out)
        report=dict(status='TECHNICAL PASS - HUMAN REVIEW REQUIRED',options=ospec,source_sha256=data['source_hash'],output_sha256=sha(out),media=result,path=str(out),time=now(),sizes=size_summary(source.stat().st_size,out.stat().st_size))
        write_json(root/'QA_report.json',report)
        data['exports'].append(dict(path=str(out),status=report['status'],hash=report['output_sha256'],sizes=report['sizes'],options=ospec))
        project.save();project.event('EXPORT','TECHNICAL PASS',base);return out
    except Exception as e:
        write_json(root/'QA_report.json',dict(status='FAIL',reason=str(e),options=ospec));raise
    finally:temp.unlink(missing_ok=True)

def preview_range(project,ffmpeg,runner,start_ms,end_ms,english=False,subtitle_track=None):
    src=project.source();a=max(0,start_ms-1000);b=min(project.duration,end_ms+1000)
    if b<=a:raise ToolError('Invalid preview range.')
    d=project.data; folder=project.root/'verification'/'previews';folder.mkdir(parents=True,exist_ok=True)
    out=folder/('preview_'+uuid.uuid4().hex[:8]+'.mp4')
    args=[ffmpeg,'-nostdin','-y','-v','error','-ss',str(a/1000),'-i',src]
    if english:
        from .voice import verify_master
        audio=verify_master(project,False)
        args+=['-ss',str(a/1000),'-i',audio]
    clip=[]
    if subtitle_track:
        for c in d[subtitle_track]:
            if c['end_ms']>a and c['start_ms']<b:clip.append(dict(c,start_ms=max(0,c['start_ms']-a),end_ms=min(b,c['end_ms'])-a))
    if clip:
        side=out.with_suffix('.srt');atomic(side,srt(clip));args+=['-i',side]
    args+=['-map',f"0:{d['media']['video_index']}"]
    if english:args+=['-map','1:a:0']
    elif d['media']['audio']:args+=['-map',f"0:{d['media']['audio'][0]['index']}"]
    if clip:args+=['-map',f"{2 if english else 1}:s:0",'-c:s','mov_text','-disposition:s:0','default']
    args+=['-t',str((b-a)/1000),'-c:v','libx264','-preset','ultrafast','-crf','24','-pix_fmt','yuv420p','-c:a','aac',out]
    runner.run(args);return out

def preview_subtitle_style(project,ffmpeg,runner,sub_lang,quality,start_s,style,custom_crf=21):
    """Real 10-second silent video preview; no changes to approvals or export history."""
    if sub_lang not in ('English','Chinese','Bilingual'):raise ToolError('Select a subtitle language for the preview.')
    key={'English':'en_sub','Chinese':'zh','Bilingual':'bi_sub'}[sub_lang]
    rows=validate(project.data[key],project.duration)
    start=int(start_s*1000)
    if not 0<=start<project.duration:raise ToolError('Preview start is outside the video.')
    end=min(start+10000,project.duration)
    clip=[dict(c,start_ms=max(start,c['start_ms'])-start,end_ms=min(end,c['end_ms'])-start)
          for c in rows if c['start_ms']<end and c['end_ms']>start]
    if not clip:raise ToolError('No subtitles in the selected 10-second window. Choose another start time.')
    src=project.source();vf,crf=encoding_options(quality,custom_crf);vf.append(burn_filter(sub_lang,style))
    parent=project.root/'verification'/'previews';parent.mkdir(exist_ok=True,parents=True)
    root=parent/('style_'+uuid.uuid4().hex[:8]);root.mkdir()
    out=root/'style_preview.mp4'
    try:
        atomic(root/'burn.srt',srt(clip))
        runner.run([ffmpeg,'-nostdin','-y','-v','error','-ss',str(start/1000),'-i',src,
                    '-map',f"0:{project.data['media']['video_index']}",'-an','-t',str((end-start)/1000),
                    '-vf',','.join(vf),'-c:v','libx264','-crf',str(crf),'-preset','fast','-pix_fmt','yuv420p',out],cwd=root)
        return out
    except Exception:
        shutil.rmtree(root)
        raise
