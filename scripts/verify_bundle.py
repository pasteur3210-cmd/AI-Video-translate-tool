"""Built deployment gate; use only absolute packaged executables, not CI PATH."""
from __future__ import annotations
import argparse, json, os, subprocess, sys, tempfile, wave
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from atvt.dependencies import Dependencies, verify_bundle, ffmpeg_capabilities
from atvt.media import Runner
from atvt.core import sha, read_json, ToolError

def main():
    ap=argparse.ArgumentParser();ap.add_argument('root');ap.add_argument('--smoke',action='store_true');a=ap.parse_args()
    root=Path(a.root).resolve();data=verify_bundle(root);lock=read_json(ROOT/'dependencies.lock.json')
    for key in ('ffmpeg','whisper','model'):
        if data['components'][key]['archive_sha256']!=lock[key]['sha256']:raise ToolError('Locked component receipt mismatch: '+key)
    d=Dependencies(root);ff,fp,wh,mo,_=d.media({},True)
    if sha(mo)!=lock['model']['sha256']:raise ToolError('Locked model mismatch')
    if a.smoke:
        # Simulate a machine where PATH has no optional tools. Preserve Windows system commands.
        os.environ['PATH']=str(Path(os.environ.get('SystemRoot','C:/Windows'))/'System32') if os.name=='nt' else '/usr/bin:/bin'
        r=Runner();print(r.run([ff,'-version']).splitlines()[0]);print(r.run([fp,'-version']).splitlines()[0]);ffmpeg_capabilities(ff,r)
        # -h can write to stderr; successful model-load smoke below exercises actual CLI/DLLs.
        r.run([wh,'-h'],cwd=Path(wh).parent)
        with tempfile.TemporaryDirectory(prefix='atvt-smoke-') as tmp:
            t=Path(tmp);wav=t/'silence.wav';out=t/'asr'
            with wave.open(str(wav),'wb') as w:
                w.setnchannels(1);w.setsampwidth(2);w.setframerate(16000);w.writeframes(bytes(16000*2*3))
            # Silent test fixture only: proves CLI and model load, not recognition accuracy.
            r.run([wh,'-m',mo,'-f',wav,'-l','zh','-t','2','-ng','-otxt','-osrt','-of',out],cwd=Path(wh).parent)
            if not out.with_suffix('.txt').is_file():raise ToolError('Whisper smoke did not create TXT output')
    print(json.dumps({'status':'PASS','files':len(data['files']),'scope':'deployed hashes and '+('real binaries/model-load smoke (silence, not ASR accuracy)' if a.smoke else 'manifest only')}))
if __name__=='__main__':main()
