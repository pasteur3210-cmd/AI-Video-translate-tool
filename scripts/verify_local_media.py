"""Optional real customer sample regression. User files stay local; no media included in release."""
import argparse,json,sys,shutil
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from atvt.core import *
from atvt.media import *
from atvt.voice import *
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--video',required=True);ap.add_argument('--narration',required=True);ap.add_argument('--subtitles',required=True);ap.add_argument('--wav',required=True);ap.add_argument('--work',required=True);ap.add_argument('--report',required=True);ap.add_argument('--all-modes',action='store_true');a=ap.parse_args()
    ff=executable('','ffmpeg');fp=executable('','ffprobe');r=Runner(notify=lambda x:print(x,flush=True))
    p=Project.create(a.work,'OPH-4941','FQC','Regression',a.video,probe(a.video,fp,r))
    p.set_track('blocks',parse_srt(a.narration,'B'));p.approve('blocks')
    p.set_track('en_sub',associate(parse_srt(a.subtitles),p.data['blocks']))
    warnings=mapping_issues(p.data['en_sub'],p.data['blocks'])
    assert not warnings,warnings
    assert len(p.data['blocks'])==16 and len(p.data['en_sub'])==33
    p.approve('en_sub') # regression harness only; not human product approval
    master=import_master(p,a.wav,ff,r);p.data['voice']['reviewed']=True;p.save() # technical test authorization only
    report={'case':'OPH-4941 3:56 source + prior WAV/SRT, structural checks only','source_duration_ms':p.duration,'width':p.data['media']['width'],'height':p.data['media']['height'],'narration_blocks':16,'subtitle_cues':33,'mapping_issues':warnings,'samples':frames(master),'exports':[],'human_voice_and_sync_review':'NOT RUN','windows_voice':'NOT RUN','asr':'NOT RUN'}
    extract(p,ff,r)
    modes=[('English','Switchable','Preserve')]
    if a.all_modes:modes += [('English','Burn-in','Compact'),('English','Sidecar only','Preserve'),('Original Chinese','Switchable','Balanced')]
    initial=p.data['source_hash']
    for voice,mode,quality in modes:
        print('Testing',voice,mode,quality,flush=True)
        f=export_video(p,ff,fp,r,voice,'English',mode,quality);m=probe(f,fp,r);report['exports'].append({'voice':voice,'subtitle':mode,'quality':quality,'duration_ms':m['duration_ms'],'resolution':[m['width'],m['height']],'streams':[x['codec_type']+':'+x['codec_name'] for x in m['streams']],'size':f.stat().st_size,'structural_test':'PASS'})
        write_json(a.report,report)
    assert sha(a.video)==initial
    report['source_hash_unchanged']=True;write_json(a.report,report); print(json.dumps(report,indent=2),flush=True)
if __name__=='__main__':main()
