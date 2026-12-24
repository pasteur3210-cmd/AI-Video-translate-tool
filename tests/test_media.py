import unittest,tempfile,shutil,wave,time,threading,sys,os
from pathlib import Path
from atvt.core import *
from atvt.media import *
from atvt.voice import *
FF=os.environ.get('ATVT_TEST_FFMPEG') or shutil.which('ffmpeg'); FP=os.environ.get('ATVT_TEST_FFPROBE') or shutil.which('ffprobe')
@unittest.skipUnless(FF and FP,'FFmpeg/ffprobe unavailable')
class MediaTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.r=Runner()
        self.src=self.root/'中文 source.mp4'
        # Nonmusical synthetic black video and silence; no speech generated.
        self.r.run([FF,'-v','error','-y','-f','lavfi','-i','color=c=black:s=320x240:r=25:d=3','-f','lavfi','-i','anullsrc=r=48000:cl=mono','-t','3','-c:v','libx264','-c:a','aac',self.src])
        self.p=Project.create(self.root,'TEST','FQC','Fixture',self.src,probe(self.src,FP,self.r))
        self.blocks=[dict(id='B001',start_ms=0,end_ms=1400,text='First test.'),dict(id='B002',start_ms=1500,end_ms=2900,text='Second test.')]
        self.p.set_track('blocks',self.blocks);self.p.approve('blocks')
        self.p.set_track('en_sub',make_subtitles(self.blocks));self.p.approve('en_sub')
    def tearDown(self):self.tmp.cleanup()
    def fake(self,text,voice,rate,dest,runner):
        # Injected silent test fixture with deterministic duration; never used by production GUI.
        n=round(22050*(1.7 if rate<2 else 1.0))
        with wave.open(str(dest),'wb') as w:w.setnchannels(1);w.setsampwidth(2);w.setframerate(22050);w.writeframes(bytes(n*2))
    def test_extract(self):
        a=extract(self.p,FF,self.r)
        with wave.open(str(a),'rb') as w:self.assertEqual((w.getframerate(),w.getnchannels(),w.getnframes()),(16000,1,48000))
    def test_voice_fit_cache_and_export(self):
        calls=[]
        def track(*a):calls.append(a[2]);self.fake(*a)
        m=build_master(self.p,'TEST_ONLY',FF,self.r,track);self.assertEqual(frames(m),144000);self.assertEqual(len(calls),6)
        build_master(self.p,'TEST_ONLY',FF,self.r,track);self.assertEqual(len(calls),6)
        self.p.data['voice']['reviewed']=True;self.p.save()
        for mode,quality in [('Switchable','Preserve'),('Burn-in','Balanced'),('Sidecar only','Compact')]:
            out=export_video(self.p,FF,FP,self.r,'English','English',mode,quality);self.assertTrue(out.is_file());self.assertTrue(out.with_suffix('.srt').is_file())
        self.assertEqual(sha(self.src),self.p.data['source_hash'])
    def test_overlong_blocks(self):
        def long(text,voice,rate,dest,runner):
            with wave.open(str(dest),'wb') as w:w.setnchannels(1);w.setsampwidth(2);w.setframerate(22050);w.writeframes(bytes(22050*4*2))
        with self.assertRaises(ToolError):build_master(self.p,'TEST_ONLY',FF,self.r,long)
        self.assertIsNone(self.p.data['voice']);self.assertEqual((self.p.root/'05_voice'/'voice_timing.csv').read_text(encoding='utf-8-sig').count('NEEDS EDIT'),4) # two status + two reason
    def test_original_audio_mode(self):
        out=export_video(self.p,FF,FP,self.r,'Original Chinese','English','Switchable','Preserve');self.assertTrue(out.is_file())
    def test_preview_track(self):
        out=preview_range(self.p,FF,self.r,0,1400,False,'en_sub')
        m=probe(out,FP,self.r);self.assertTrue(any(x['codec_type']=='subtitle' for x in m['streams']))
    def test_not_approved_export(self):
        with self.assertRaises(ToolError):export_video(self.p,FF,FP,self.r,'English','English','Switchable','Preserve')
        self.p.data['approved'].pop('en_sub')
        with self.assertRaises(ToolError):export_video(self.p,FF,FP,self.r,'Original Chinese','English','Switchable','Preserve')
    def test_cancel(self):
        r=Runner();threading.Timer(.2,r.cancel.set).start()
        with self.assertRaises(Cancelled):r.run([sys.executable,'-c','import time; time.sleep(30)'])
if __name__=='__main__':unittest.main()
