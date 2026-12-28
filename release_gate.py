"""Source checks and optional built-EXE self-test. RC gate is not Windows UAT."""
import argparse,ast,json,sys,subprocess,tempfile,re
from pathlib import Path
from atvt import VERSION
ROOT=Path(__file__).resolve().parent
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--dist');a=ap.parse_args()
    required=['main.py','AITrainingVideo.spec','requirements.txt','requirements-dev.txt','build.bat','atvt/core.py','atvt/media.py','atvt/gui.py','atvt/voice.py','atvt/translation.py','atvt/sapi.py','atvt/ui_layout.py','tests/test_rc5.py','tests/test_rc7.py','tests/test_rc8.py','atvt/export_options.py','profiles/default.json','.github/workflows/windows-build.yml','README.md','CHANGELOG.md','tests/test_core.py','tests/test_media.py','tests/test_long_timeline.py','tests/test_dependencies.py','atvt/dependencies.py','scripts/prepare_dependencies.py','scripts/verify_bundle.py','dependencies.lock.json','docs/THIRD_PARTY_NOTICES.md','docs/OPERATION_CN.md','docs/OPERATION_CN.html','scripts/verify_rc7_project.py','scripts/verify_rc8_project.py']
    missing=[f for f in required if not (ROOT/f).is_file()]
    if missing:raise RuntimeError('Missing: '+str(missing))
    files=list((ROOT/'atvt').glob('*.py'))+list((ROOT/'tests').glob('*.py'))+list((ROOT/'scripts').glob('*.py'))+[ROOT/'main.py',ROOT/'release_gate.py']
    for f in files:ast.parse(f.read_text(encoding='utf-8'),filename=str(f),feature_version=(3,11))
    if VERSION not in (ROOT/'CHANGELOG.md').read_text():raise RuntimeError('Version not aligned.')
    lock=json.loads((ROOT/'dependencies.lock.json').read_text())
    for k in ('ffmpeg','whisper','model'):
        if not re.fullmatch('[a-f0-9]{64}',lock[k]['sha256']) or not lock[k]['url'].startswith('https://'):
            raise RuntimeError('Invalid dependency lock: '+k)
    workflow=(ROOT/'.github/workflows/windows-build.yml').read_text()
    for x in ('AITrainingVideoTool_V1.0_RC8_Windows','prepare_dependencies.py','--vs-installation','Preflight dependency discovery regression','Preflight source identity and COM regression','verify_bundle.py','release_gate.py --dist dist'):
        if x not in workflow:raise RuntimeError('Deployment workflow gate missing: '+x)
    if (ROOT/'scripts/speech_bridge.ps1').exists():raise RuntimeError('Obsolete PowerShell speech script must not ship.')
    if 'pywin32==308' not in (ROOT/'requirements.txt').read_text():raise RuntimeError('Pinned COM runtime absent.')
    if 'Sort-Object {[version]' in workflow:raise RuntimeError('Unsafe Redist version sorting reintroduced.')
    if a.dist:
        from atvt.dependencies import verify_bundle
        verify_bundle(Path(a.dist)/'AITrainingVideoTool')
        exe=Path(a.dist)/'AITrainingVideoTool'/'AITrainingVideoTool.exe'
        if not exe.is_file():raise RuntimeError('Missing Windows EXE')
        with tempfile.TemporaryDirectory() as tmp:
            report=Path(tmp)/'self_test.json'
            subprocess.run([str(exe.resolve()),'--self-test','--report',str(report)],check=True,timeout=180)
            result=json.loads(report.read_text())
            if result.get('status')!='PASS' or result.get('version')!=VERSION:raise RuntimeError('EXE resource test failed')
            print('Built EXE self-test:',result)
    print(json.dumps({'version':VERSION,'status':'PASS','python_3_11_syntax_files':len(files),'scope':'RC source/resource gate; not a Windows UAT result'}))
if __name__=='__main__':main()
