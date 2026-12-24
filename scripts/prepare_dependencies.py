"""Build-time only: obtain fixed upstream archives; never run on operator PC."""
from __future__ import annotations
import argparse, hashlib, json, os, re, shutil, stat, sys, tempfile, time, urllib.request, zipfile
from pathlib import Path, PurePosixPath
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from atvt import VERSION
from atvt.core import sha, write_json
from atvt.dependencies import REQUIRED, verify_bundle
LOCK=ROOT/'dependencies.lock.json'
CRT_REQUIRED=frozenset({'msvcp140.dll','vcruntime140.dll','vcruntime140_1.dll'})

def find_crt_dir(vs_installation):
    """Select complete x64 VC143 CRT, newest numeric version first; v143 alias last.

    Visual Studio also creates non-version directory names (e.g. v143).
    Do not convert arbitrary folder names to System.Version.
    """
    root=Path(vs_installation)/'VC'/'Redist'/'MSVC'
    if not root.is_dir():
        print('VC Redist root not found:',root)
        return None
    candidates=[]
    for directory in root.iterdir():
        if not directory.is_dir():continue
        name=directory.name
        if re.fullmatch(r'[0-9]+(?:\.[0-9]+){1,3}',name):
            key=(1,tuple(int(x) for x in name.split('.')))
        elif name.casefold()=='v143':
            key=(0,())
        else:
            print('Skipping non-version Redist directory:',name)
            continue
        candidates.append((key,directory))
    for _,directory in sorted(candidates,key=lambda item:item[0],reverse=True):
        crt=directory/'x64'/'Microsoft.VC143.CRT'
        names={p.name.lower() for p in crt.iterdir() if p.is_file()} if crt.is_dir() else set()
        missing=CRT_REQUIRED-names
        if missing:
            print('Skipping incomplete x64 CRT:',crt,'missing',', '.join(sorted(missing)))
            continue
        print('Selected x64 VC143 CRT:',crt)
        return crt
    print('No complete x64 VC143 CRT found in:',root)
    return None


def fetch(url,dest,expected=None):
    dest=Path(dest);dest.parent.mkdir(parents=True,exist_ok=True)
    if dest.is_file() and expected and sha(dest)==expected:return dest
    if not url.startswith('https://'):raise ValueError('HTTPS required')
    temp=dest.with_suffix(dest.suffix+'.partial')
    for attempt in range(3):
        try:
            req=urllib.request.Request(url,headers={'User-Agent':'AITrainingVideoTool-build/1.0'})
            with urllib.request.urlopen(req,timeout=90) as src,temp.open('wb') as out:
                if not src.geturl().startswith('https://'):raise RuntimeError('Non-HTTPS redirect rejected')
                shutil.copyfileobj(src,out,1024*1024)
            if expected and sha(temp)!=expected:raise RuntimeError('SHA256 mismatch for '+url)
            os.replace(temp,dest);return dest
        except Exception:
            temp.unlink(missing_ok=True)
            if attempt==2:raise
            time.sleep(2**attempt)

def safe_extract(archive,dest):
    dest=Path(dest);dest.mkdir(parents=True,exist_ok=True);seen=set()
    with zipfile.ZipFile(archive) as z:
        for i in z.infolist():
            name=i.filename;p=PurePosixPath(name)
            key=str(p).casefold()
            if p.is_absolute() or '..' in p.parts or '\\' in name or ':' in name or stat.S_ISLNK(i.external_attr>>16) or key in seen:
                raise RuntimeError('Unsafe ZIP path: '+name)
            seen.add(key)
            target=dest.joinpath(*p.parts)
            if i.is_dir():target.mkdir(parents=True,exist_ok=True);continue
            target.parent.mkdir(parents=True,exist_ok=True)
            with z.open(i) as src,target.open('xb') as dst:shutil.copyfileobj(src,dst,1024*1024)

def unique_file(root,name):
    matches=[p for p in Path(root).rglob('*') if p.is_file() and p.name.lower()==name.lower()]
    if len(matches)!=1:raise RuntimeError(f'Expected exactly one {name}, got {len(matches)}')
    return matches[0]

def copy_notices(root,dest):
    dest.mkdir(parents=True,exist_ok=True)
    for p in Path(root).rglob('*'):
        if p.is_file() and (p.name.lower().startswith(('license','licence','copying','readme','notice','copyright')) or p.suffix.lower() in ('.txt','.md')):
            rel=p.relative_to(root);target=dest/rel;target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,target)

def stage_archives(destination,ffarchive,wharchive,model,lock,crt_dir=None,notice_files=(),require_crt=False):
    destination=Path(destination).resolve()
    if any((destination/x).exists() for x in ('tools','models','THIRD_PARTY_NOTICES','tools_manifest.json')):raise RuntimeError('Deployment destination must be clean: '+str(destination))
    for k,p in [('ffmpeg',ffarchive),('whisper',wharchive),('model',model)]:
        if sha(p)!=lock[k]['sha256']:raise RuntimeError('Locked hash mismatch: '+k)
    destination.mkdir(parents=True,exist_ok=True)
    # Stage atomically on same filesystem, no partially prepared bundle is published.
    with tempfile.TemporaryDirectory(prefix='atvt-deps-',dir=destination.parent) as td:
        t=Path(td); f=t/'ff';w=t/'wh';st=t/'stage';safe_extract(ffarchive,f);safe_extract(wharchive,w)
        fb=st/'tools/ffmpeg';wb=st/'tools/whisper';mb=st/'models';nb=st/'THIRD_PARTY_NOTICES'
        for p in (fb,wb,mb,nb):p.mkdir(parents=True)
        for name in ('ffmpeg.exe','ffprobe.exe'):shutil.copy2(unique_file(f,name),fb/name)
        cli=unique_file(w,'whisper-cli.exe')
        shutil.copy2(cli,wb/cli.name)
        # Keep all DLLs in the same directory as the CLI; avoid losing the backend libraries.
        for dll in cli.parent.iterdir():
            if dll.is_file() and dll.suffix.lower()=='.dll':shutil.copy2(dll,wb/dll.name)
        # Some release layouts place DLLs elsewhere. Flatten only if unique.
        for dll in w.rglob('*'):
            if dll.is_file() and dll.suffix.lower()=='.dll':
                dest=wb/dll.name
                if dest.exists() and sha(dest)!=sha(dll):raise RuntimeError('Conflicting Whisper DLL: '+dll.name)
                if not dest.exists():shutil.copy2(dll,dest)
        if crt_dir:
            for dll in Path(crt_dir).glob('*.dll'):
                dest=wb/dll.name
                if not dest.exists():shutil.copy2(dll,dest)
            omp=Path(crt_dir).parent/'Microsoft.VC143.OpenMP'
            for dll in omp.glob('*.dll'):
                dest=wb/dll.name
                if not dest.exists():shutil.copy2(dll,dest)
        if require_crt:
            names={p.name.lower() for p in wb.iterdir()}
            required=CRT_REQUIRED
            if not required<=names:raise RuntimeError('App-local VC143 runtime missing: '+', '.join(sorted(required-names))+'; no artifact will be released.')
        filename=lock['model']['filename']
        if filename!='ggml-small-q5_1.bin':raise RuntimeError('Unexpected locked model filename')
        shutil.copy2(model,mb/filename)
        copy_notices(f,nb/'ffmpeg');copy_notices(w,nb/'whisper')
        for src,name in notice_files:
            dst=nb/name;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src,dst)
        shutil.copy2(ROOT/'docs/THIRD_PARTY_NOTICES.md',nb/'NOTICE.md')
        write_json(nb/'dependencies.lock.json',lock)
        files={p.relative_to(st).as_posix():sha(p) for p in sorted(st.rglob('*')) if p.is_file()}
        if not REQUIRED<=files.keys():raise RuntimeError('Deployment files missing')
        write_json(st/'tools_manifest.json',{'schema':1,'app_version':VERSION,'components':{k:{'version':lock[k]['version'],'archive_sha256':lock[k]['sha256'],'url':lock[k]['url']} for k in ('ffmpeg','whisper','model')},'files':files})
        verify_bundle(st)
        # Publish in deterministic order; manifest last acts as completion receipt.
        for name in ('tools','models','THIRD_PARTY_NOTICES','tools_manifest.json'):shutil.move(str(st/name),str(destination/name))
    print('Prepared and verified',len(files),'deployment files at',destination)

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--destination',required=True);ap.add_argument('--cache',default=str(ROOT/'.build_deps'));ap.add_argument('--crt-dir');ap.add_argument('--vs-installation');ap.add_argument('--require-crt',action='store_true');args=ap.parse_args()
    crt=args.crt_dir or (find_crt_dir(args.vs_installation) if args.vs_installation else None)
    lock=json.loads(LOCK.read_text());cache=Path(args.cache).resolve()
    ff=fetch(lock['ffmpeg']['url'],cache/'ffmpeg.zip',lock['ffmpeg']['sha256'])
    wh=fetch(lock['whisper']['url'],cache/'whisper.zip',lock['whisper']['sha256'])
    mo=fetch(lock['model']['url'],cache/lock['model']['filename'],lock['model']['sha256'])
    lic=fetch('https://raw.githubusercontent.com/ggml-org/whisper.cpp/v1.9.2/LICENSE',cache/'whisper_LICENSE.txt')
    modelcard=fetch('https://huggingface.co/ggerganov/whisper.cpp/raw/fb5ed9369c26eaf08392504d8446da431e0fffb9/README.md',cache/'model_README.md')
    stage_archives(args.destination,ff,wh,mo,lock,crt,[(lic,'whisper/LICENSE.txt'),(modelcard,'model/README.md')],require_crt=args.require_crt)
if __name__=='__main__':main()
