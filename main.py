"""Windows desktop application entry point."""
import argparse,json,sys
from pathlib import Path
from atvt import VERSION
def self_test():
    import tkinter
    from atvt.voice import resource
    from atvt.core import ms,tc
    from atvt import gui,media,translation,dependencies
    assert tc(ms('00:03:56,240'))=='00:03:56,240'
    assert resource('profiles/default.json').is_file()
    scope='imports/resources/timecode only; Windows voice/GUI not exercised'
    if getattr(sys,'frozen',False):
        d=dependencies.Dependencies();dependencies.verify_bundle(d.root);d.media({},True)
        scope='frozen resources and portable component hashes; Windows voice/GUI not exercised'
    if sys.platform=='win32':
        from atvt.media import Runner
        from atvt.voice import sapi_list
        voices=sapi_list(Runner())
        scope+='; SAPI COM activation/enumeration passed (voice count '+str(len(voices))+')'
        # Native Windows build host smoke test: only an installed en-US female voice.
        from atvt.dependencies import choose_voice
        voice=choose_voice(voices)
        if voice:
            import tempfile,wave
            from atvt.voice import render_sapi
            with tempfile.TemporaryDirectory() as folder:
                dest=Path(folder)/'SAPI test.wav'
                render_sapi('Windows speech test.',voice,0,dest,Runner())
                with wave.open(str(dest),'rb') as w:
                    assert w.getnframes()>0 and w.getsampwidth()>0
            scope+='; native SAPI WAV synthesis passed'
        else:scope+='; native synthesis NOT TESTED (no en-US female voice on build host)'
    return {'version':VERSION,'status':'PASS','scope':scope}
def main():
    p=argparse.ArgumentParser();p.add_argument('--self-test',action='store_true');p.add_argument('--report');a=p.parse_args()
    if a.self_test:
        try:r=self_test();code=0
        except Exception as e:r={'status':'FAIL','error':str(e)};code=1
        if a.report:Path(a.report).write_text(json.dumps(r,indent=2),encoding='utf-8')
        elif sys.stdout:print(json.dumps(r))
        return code
    from atvt.gui import App
    App().run();return 0
if __name__=='__main__':raise SystemExit(main())
