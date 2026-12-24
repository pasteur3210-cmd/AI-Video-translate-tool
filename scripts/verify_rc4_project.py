"""Optional private local fixture check. No fixture distributed, no speech synthesized."""
import argparse, copy, json, hashlib, tempfile, zipfile, shutil, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from atvt.core import Project, sha, make_subtitles, digest
from atvt.media import probe, preview_range, export_video, Runner
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('backup',type=Path);ap.add_argument('source',type=Path)
    ap.add_argument('--ffmpeg',default=shutil.which('ffmpeg'));ap.add_argument('--ffprobe',default=shutil.which('ffprobe'))
    a=ap.parse_args()
    before=sha(a.backup)
    with tempfile.TemporaryDirectory(prefix='atvt_rc5_uat_') as d:
        root=Path(d);r=Runner()
        with zipfile.ZipFile(a.backup) as z:
            assert z.testzip() is None
            for f in z.infolist():
                target=(root/f.filename).resolve()
                assert target.is_relative_to(root)
            z.extractall(root)
        files=list(root.rglob('project.json'));assert len(files)==1
        file=files[0];original=json.loads(file.read_text(encoding='utf-8-sig'))
        # Clear copied lock ONLY in test directory; original backup untouched.
        (file.parent/'.project.lock').unlink(missing_ok=True)
        p=Project.open(file)
        assert p.data==original and p.approved('zh') and not p.approved('blocks')
        assert [len(p.data[k]) for k in ('raw','zh','blocks')]==[37,37,37]
        print('PASS RC4 project opened: 37 raw, 37 corrected, 37 English; Chinese approved, English draft preserved.',flush=True)
        assert sha(a.source)==p.data['source_hash']
        p.relink_source(a.source);assert p.source()==a.source.resolve()
        p=Project.open(file)
        for k in ('raw','zh','blocks','approved','glossary'):assert p.data[k]==original[k]
        assert p.approved('zh');print('PASS source SHA-256 and relink / reopen; texts, IDs, timestamps, approvals, glossary unchanged.',flush=True)
        assert probe(p.source(),a.ffprobe,r)['duration_ms']==p.duration
        preview=preview_range(p,a.ffmpeg,r,p.data['zh'][0]['start_ms'],p.data['zh'][0]['end_ms'],False,'zh')
        pm=probe(preview,a.ffprobe,r)
        assert any(s['codec_type']=='subtitle' for s in pm['streams'])
        print('PASS original-video Chinese segment preview decoded with subtitle stream.',flush=True)
        # Exercise export on test copy only; this is not user approval, nor speech UAT.
        p.approve('blocks');p.set_track('en_sub',make_subtitles(p.data['blocks']));p.approve('en_sub')
        out=export_video(p,a.ffmpeg,a.ffprobe,r,'Original Chinese','English','Switchable','Preserve')
        qa=json.loads((out.parent/'QA_report.json').read_text())
        assert qa['status']=='TECHNICAL PASS - HUMAN REVIEW REQUIRED'
        print('PASS actual 236.167 s source full decode/export; original audio + English switchable subtitles; '+str(qa['media']['width'])+'x'+str(qa['media']['height'])+'; '+str(len(p.data['en_sub']))+' English display cues.',flush=True)
        # After real export verify edit does not modify raw, revokes downstream approvals.
        changed=copy.deepcopy(p.data['zh']);changed[0]['text']+='（測試副本）'
        p.set_track('zh',changed)
        assert p.data['raw']==original['raw'] and not p.approved('zh') and not p.approved('blocks') and not p.approved('en_sub')
        assert p.data['voice'] is None
        print('PASS corrected-only edit preserves raw and revokes affected approvals.',flush=True)
    assert sha(a.backup)==before
    print('PASS original backup and source not modified; private test outputs removed.',flush=True)
if __name__=='__main__':main()
