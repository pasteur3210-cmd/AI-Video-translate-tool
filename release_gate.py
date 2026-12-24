"""Source checks and optional built-EXE self-test. RC gate is not Windows UAT."""
import argparse,ast,json,sys,subprocess,tempfile
from pathlib import Path
from atvt import VERSION
ROOT=Path(__file__).resolve().parent
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--dist');a=ap.parse_args()
    required=['main.py','AITrainingVideo.spec','requirements.txt','requirements-dev.txt','build.bat','atvt/core.py','atvt/media.py','atvt/gui.py','atvt/voice.py','atvt/translation.py','scripts/speech_bridge.ps1','profiles/default.json','.github/workflows/windows-build.yml','README.md','CHANGELOG.md','tests/test_core.py','tests/test_media.py','tests/test_long_timeline.py']
    missing=[f for f in required if not (ROOT/f).is_file()]
    if missing:raise RuntimeError('Missing: '+str(missing))
    files=list((ROOT/'atvt').glob('*.py'))+list((ROOT/'tests').glob('*.py'))+list((ROOT/'scripts').glob('*.py'))+[ROOT/'main.py',ROOT/'release_gate.py']
    for f in files:ast.parse(f.read_text(encoding='utf-8'),filename=str(f),feature_version=(3,11))
    if VERSION not in (ROOT/'CHANGELOG.md').read_text():raise RuntimeError('Version not aligned.')
    if a.dist:
        exe=Path(a.dist)/'AITrainingVideoTool'/'AITrainingVideoTool.exe'
        if not exe.is_file():raise RuntimeError('Missing Windows EXE')
        with tempfile.TemporaryDirectory() as tmp:
            report=Path(tmp)/'self_test.json'
            subprocess.run([str(exe.resolve()),'--self-test','--report',str(report)],check=True,timeout=90)
            result=json.loads(report.read_text())
            if result.get('status')!='PASS' or result.get('version')!=VERSION:raise RuntimeError('EXE resource test failed')
            print('Built EXE self-test:',result)
    print(json.dumps({'version':VERSION,'status':'PASS','python_3_11_syntax_files':len(files),'scope':'RC source/resource gate; not a Windows UAT result'}))
if __name__=='__main__':main()
