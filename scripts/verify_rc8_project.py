"""Optional private UAT fixture regression. Uses existing approved export audio; no speech generation."""
import argparse,csv,copy,tempfile,zipfile,sys,shutil
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from atvt.core import Project,sha,make_subtitles,read_json
from atvt.media import Runner,probe,export_video,preview_subtitle_style
from atvt.voice import import_master,verify_master
from atvt.export_options import DEFAULT_STYLE

def main():
    a=argparse.ArgumentParser()
    for k in ('backup','source','approved_export','timing'):a.add_argument(k,type=Path)
    a.add_argument('--ffmpeg',default=shutil.which('ffmpeg'));a.add_argument('--ffprobe',default=shutil.which('ffprobe'))
    o=a.parse_args()
    originals={p:sha(p) for p in (o.backup,o.source,o.approved_export,o.timing)}
    r=Runner()
    with tempfile.TemporaryDirectory(prefix='atvt_rc8_uat_') as d:
        root=Path(d)
        with zipfile.ZipFile(o.backup) as z:
            assert z.testzip() is None
            for item in z.infolist():assert (root/item.filename).resolve().is_relative_to(root)
            z.extractall(root)
        file=next(root.rglob('project.json'))
        p=Project.open(file);original=copy.deepcopy(p.data)
        assert [len(p.data[k]) for k in ('raw','zh','blocks')]==[37,37,37]
        assert p.approved('zh') and not p.approved('blocks')
        p.relink_source(o.source)
        assert p.source().samefile(o.source)
        # Only test copies have approvals changed. Original RC4 backup unchanged.
        p.approve('blocks')
        actual={row['id']:int(row['actual_end_ms']) for row in csv.DictReader(o.timing.open(encoding='utf-8-sig'))}
        assert set(actual)=={b['id'] for b in p.data['blocks']}
        p.set_track('en_sub',make_subtitles(p.data['blocks'],actual));p.approve('en_sub')
        print('PASS actual RC4 project 37/37/37; source hash; RC6 timing reused; English subtitle cues:',len(p.data['en_sub']),flush=True)
        # Extract existing audio from supplied approved RC6 movie; no new voice synthesis.
        wav=root/'existing.wav';r.run([o.ffmpeg,'-v','error','-y','-i',o.approved_export,'-map','0:a:0','-c:a','pcm_s16le',wav])
        master=import_master(p,wav,o.ffmpeg,r)
        p.data['voice']['reviewed']=True;p.save()
        before=sha(file);q=p.copy_as(root/'中文 工作')
        assert sha(file)==before and q.approved('blocks') and q.approved('en_sub')
        assert sha(verify_master(q))==sha(master) and q.data['exports']==[]
        print('PASS project copy preserves approved tracks and actual imported RC6 English master, independent lock/history.',flush=True)
        h=sha(q.root/'project.json')
        preview=preview_subtitle_style(q,o.ffmpeg,r,'English','Preserve',0,DEFAULT_STYLE)
        assert sha(q.root/'project.json')==h and preview.is_file()
        print('PASS real source subtitle style preview; no project mutation.',flush=True)
        dest=root/'英文 成品';dest.mkdir()
        out=export_video(q,o.ffmpeg,o.ffprobe,r,'English','English','Burn-in','Preserve',destination=dest,style=DEFAULT_STYLE)
        qa=read_json(out.parent/'QA_report.json')
        assert out.parent.parent.samefile(dest) and sha(out)==qa['output_sha256']
        assert qa['media']['width']==1918 and qa['media']['height']==1006 and qa['media']['duration_ms']==q.duration
        assert qa['media']['fps']=='30/1' and qa['media']['streams'][0]['nb_frames']=='7085'
        assert qa['status']=='TECHNICAL PASS - HUMAN REVIEW REQUIRED'
        assert q.data['raw']==original['raw'] and q.data['zh']==original['zh'] and q.data['blocks']==original['blocks']
        print('PASS 236.167-second actual source; English audio + RC8 Burn-in; 1918x1006, 30fps, 7085 frames; full decode, hash, independent export path; size bytes:',out.stat().st_size,flush=True)
        assert qa['sizes']['output_bytes']==out.stat().st_size
        assert sha(file)==before
    assert all(sha(p)==h for p,h in originals.items())
    print('PASS all four original private fixtures unchanged; full test copies removed. Native Windows SAPI/Whisper/UI not exercised.',flush=True)
if __name__=='__main__':main()
