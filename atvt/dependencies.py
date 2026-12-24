"""Deployment resolution and local environment checks. No network, no PATH fallback."""
from __future__ import annotations
import os, sys, shutil, tempfile, re
from pathlib import Path
from .core import ToolError, sha, read_json
from . import VERSION

LAYOUT = {'ffmpeg':'tools/ffmpeg/ffmpeg.exe','ffprobe':'tools/ffmpeg/ffprobe.exe',
          'whisper':'tools/whisper/whisper-cli.exe','model_path':'models/ggml-small-q5_1.bin'}
GROUPS = {'ffmpeg':'tools/ffmpeg/','ffprobe':'tools/ffmpeg/','whisper':'tools/whisper/','model_path':'models/'}
REQUIRED=frozenset(LAYOUT.values())

def runtime_root():
    return Path(sys.executable).resolve().parent if getattr(sys,'frozen',False) else Path(__file__).resolve().parents[1]

def _is_hash(s): return isinstance(s,str) and bool(re.fullmatch(r'[a-f0-9]{64}',s))

def read_manifest(root):
    root=Path(root)
    try: data=read_json(root/'tools_manifest.json')
    except (OSError,ValueError) as e: raise ToolError('Deployment manifest missing/invalid: extract the entire matching Windows artifact.') from e
    files=data.get('files') if isinstance(data,dict) else None
    if not isinstance(data,dict) or data.get('schema')!=1 or data.get('app_version')!=VERSION or not isinstance(files,dict) or not REQUIRED<=files.keys():
        raise ToolError('Deployment manifest incomplete or version mismatch.')
    for name,h in files.items():
        p=Path(name)
        if not isinstance(name,str) or not name.startswith(('tools/','models/','THIRD_PARTY_NOTICES/')) or '\\' in name or ':' in name or p.is_absolute() or '..' in p.parts or not _is_hash(h):
            raise ToolError('Invalid deployment manifest entry: '+str(name))
    return data

def verify_bundle(root, group=None, cache=None):
    root=Path(root).resolve(); data=read_manifest(root)
    entries={n:h for n,h in data['files'].items() if group is None or n.startswith(group)}
    if not entries: raise ToolError('Missing deployment component: '+str(group))
    roots=[root/group.rstrip('/')] if group else [root/'tools',root/'models',root/'THIRD_PARTY_NOTICES']
    actual={p.relative_to(root).as_posix() for base in roots if base.exists() for p in base.rglob('*') if p.is_file() or p.is_symlink()}
    if actual != set(entries):raise ToolError('Deployment inventory mismatch (missing/unexpected files): '+', '.join(sorted(actual.symmetric_difference(entries))[:8]))
    for name,expected in entries.items():
        p=root/name
        if not p.is_file() or not p.resolve().is_relative_to(root):raise ToolError('Bundled component missing: '+name+'; extract the entire ZIP again.')
        st=p.stat(); key=(str(p.resolve()),st.st_size,st.st_mtime_ns,st.st_ctime_ns,expected)
        if cache is not None and cache.get(key):continue
        if sha(p)!=expected:raise ToolError('Bundled component integrity failed: '+name+'; download/extract the artifact again.')
        if cache is not None:cache[key]=True
    return data

class Dependencies:
    def __init__(self,root=None):
        self.root=Path(root or runtime_root()).resolve()
        self.cache={}
    def resolve(self,field,value=''):
        if field not in LAYOUT:raise ToolError('Unknown tool: '+field)
        if value:
            p=Path(value).expanduser().resolve()
            if not p.is_file():raise ToolError('Configured '+field+' is missing: '+str(p))
            if field=='model_path':
                if p.suffix.lower()!='.bin' or '.en' in p.name.lower() or p.stat().st_size<1024:raise ToolError('Select a multilingual GGML .bin model, not an English-only model.')
                with p.open('rb') as f:
                    if f.read(4)!=b'lmgg': raise ToolError('Configured model is not a GGML model.')
            elif os.name=='nt' and p.suffix.lower()!='.exe':raise ToolError('Configured '+field+' must be an executable (.exe).')
            # A manually selected bundled path must not bypass the bundle checks.
            if p.is_relative_to(self.root) and p.relative_to(self.root).as_posix().startswith(GROUPS[field]):
                verify_bundle(self.root,GROUPS[field],self.cache)
                if p!=self.root/LAYOUT[field]:raise ToolError('Unexpected file inside managed component folder.')
            return str(p)
        verify_bundle(self.root,GROUPS[field],self.cache)
        return str(self.root/LAYOUT[field])
    def model(self,settings):return self.resolve('model_path',settings.get('model_path',''))
    def media(self,settings,asr=False):
        ff=self.resolve('ffmpeg',settings.get('ffmpeg',''))
        fp=self.resolve('ffprobe',settings.get('ffprobe',''))
        if asr:
            return ff,fp,self.resolve('whisper',settings.get('whisper','')),self.model(settings),int(settings.get('threads',6))
        return ff,fp

def ffmpeg_capabilities(exe,runner):
    enc=runner.run([exe,'-hide_banner','-encoders'])
    fil=runner.run([exe,'-hide_banner','-filters'])
    missing=[x for x in ['libx264','aac','mov_text','libmp3lame'] if not re.search(r'\b'+x+r'\b',enc)]
    missing += [x for x in ['subtitles','atempo'] if not re.search(r'\b'+x+r'\b',fil)]
    if missing:raise ToolError('Missing FFmpeg capabilities: '+', '.join(missing))

def choose_voice(voices,current=''):
    voices=[v for v in voices if v.get('culture')=='en-US']
    female=[v['name'] for v in voices if v.get('gender','').lower()=='female']
    if current in female:return current
    if 'Microsoft Zira Desktop' in female:return 'Microsoft Zira Desktop'
    return female[0] if female else ''

def environment_check(deps,settings,folder,runner,voice_list,min_free=512*1024*1024):
    rows=[]
    def check(label,fn):
        runner.check()
        try: result=fn();rows.append(dict(item=label,status='READY',detail=str(result)))
        except Exception as e:
            runner.check();rows.append(dict(item=label,status='BLOCKED',detail=str(e)))
    def binary(field):
        path=deps.resolve(field,settings.get(field,''))
        if field=='whisper':
            from .media import whisper_help
            whisper_help(path,runner)
            return Path(path).name
        version=runner.run([path,'-version']).splitlines()[0]
        if field=='ffmpeg':ffmpeg_capabilities(path,runner)
        return version
    for field,label in [('ffmpeg','FFmpeg'),('ffprobe','FFprobe'),('whisper','Whisper CPU')]:
        check(label,lambda f=field:binary(f))
    check('Chinese recognition model',lambda:Path(deps.model(settings)).name)
    voices=[]
    def voice():
        voices.extend(voice_list(runner))
        chosen=choose_voice(voices)
        if not chosen:raise ToolError('No en-US female SAPI voice. Install an approved Windows English speech pack; no automatic male fallback.')
        return chosen
    check('English female voice',voice)
    def writable():
        p=Path(folder).expanduser().resolve()
        p.mkdir(parents=True,exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=p):pass
        return p
    check('Output folder',writable)
    def disk():
        p=Path(folder).expanduser().resolve()
        while not p.exists() and p!=p.parent:p=p.parent
        free=shutil.disk_usage(p).free
        if free<min_free:raise ToolError(f'Low disk space: {free/1024**3:.2f} GiB. Larger videos need more.')
        return f'{free/1024**3:.2f} GiB free (minimum preliminary check; export has separate check)'
    check('Disk space',disk)
    return rows,voices
