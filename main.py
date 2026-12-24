"""Windows desktop application entry point."""
import argparse,json,sys
from pathlib import Path
from atvt import VERSION
def self_test():
    import tkinter
    from atvt.voice import resource
    from atvt.core import ms,tc
    from atvt import gui,media,translation
    assert tc(ms('00:03:56,240'))=='00:03:56,240'
    assert resource('scripts/speech_bridge.ps1').is_file()
    assert resource('profiles/default.json').is_file()
    return {'version':VERSION,'status':'PASS','scope':'imports/resources/timecode only; Windows voice/GUI not exercised'}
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
