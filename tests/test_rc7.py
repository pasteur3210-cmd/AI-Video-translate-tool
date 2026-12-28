import tempfile, unittest, shutil, os
from pathlib import Path
from atvt.core import Project, ToolError, sha, read_json, digest
from atvt.media import Runner, Cancelled, export_video, probe, preview_subtitle_style
from atvt.export_options import DEFAULT_STYLE, LEGACY_STYLE, style_options, burn_filter, encoding_options, size_summary
from atvt.voice import verify_master, build_master

FF=os.environ.get('ATVT_TEST_FFMPEG') or shutil.which('ffmpeg')
FP=os.environ.get('ATVT_TEST_FFPROBE') or shutil.which('ffprobe')

class RC7Options(unittest.TestCase):
    def test_default_and_legacy(self):
        self.assertIn('FontSize=18',burn_filter('English'))
        self.assertIn('FontSize=14',burn_filter('English',DEFAULT_STYLE))
        self.assertIn('Microsoft JhengHei',burn_filter('Chinese',DEFAULT_STYLE))
        self.assertIn('Alignment=6',burn_filter('English',dict(DEFAULT_STYLE,position='Top',background=40)))
        self.assertIn('BorderStyle=3',burn_filter('English',dict(DEFAULT_STYLE,background=40)))
    def test_invalid_filter_and_encoding(self):
        for k,v in [('font',"Arial',scale=2"),('size',100),('background',101),('position','Center'),('outline',True),('color','bad')]:
            with self.assertRaises(ToolError):style_options(dict(DEFAULT_STYLE,**{k:v}))
        for q,c in [('Bad',21),('Custom',31),('Custom',15),('Custom','21')]:
            with self.assertRaises(ToolError):encoding_options(q,c)
    def test_quality_compatibility(self):
        self.assertEqual(encoding_options('Preserve'),([],21))
        self.assertEqual(encoding_options('High Quality'),([],17))
        self.assertEqual(encoding_options('Custom',26),([],26))
        self.assertEqual(encoding_options('Balanced'),(["scale=-2:'min(ih,1080)'"],21))
        self.assertEqual(encoding_options('Compact'),(["scale=-2:'min(ih,720)'"],25))
        self.assertEqual(size_summary(200,10)['reduction_percent'],95)
        self.assertEqual(size_summary(10,20)['reduction_percent'],-100)

class RC7Copy(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.src=self.root/'原始.mp4';self.src.write_bytes(b'fixture')
        self.p=Project.create(self.root,'TEST','FQC','Training',self.src,{'duration_ms':3000})
        track=[dict(id='C001',start_ms=0,end_ms=1000,text='中文')]
        self.p.set_track('raw',track);self.p.set_track('zh',track.copy());self.p.approve('zh')
        self.p.data['exports']=[dict(path='old.mp4',status='MANUAL APPROVED')]
        self.p.save()
        (self.p.root/'.project.lock').write_text('fixture')
        (self.p.root/'05_voice'/'cache.wav').write_bytes(b'cache')
        (self.p.root/'07_export'/'movie.mp4').write_bytes(b'export')
    def test_independent_copy(self):
        before=sha(self.p.root/'project.json')
        q=self.p.copy_as(self.root/'中文 工作')
        self.assertNotEqual(q.data['project_id'],self.p.data['project_id'])
        self.assertEqual(q.data['zh'],self.p.data['zh']);self.assertTrue(q.approved('zh'))
        self.assertEqual(q.data['exports'],[]);self.assertFalse((q.root/'.project.lock').exists())
        self.assertEqual((q.root/'05_voice'/'cache.wav').read_bytes(),b'cache')
        self.assertEqual(list((q.root/'07_export').iterdir()),[])
        self.assertTrue(q.source().samefile(self.src))
        q.set_track('zh',[dict(id='C001',start_ms=0,end_ms=1000,text='updated')])
        self.assertEqual(sha(self.p.root/'project.json'),before)
        self.assertTrue((self.p.root/'.project.lock').exists())
    def test_nested_and_cancel(self):
        with self.assertRaises(ToolError):self.p.copy_as(self.p.root/'nested')
        parent=self.root/'cancel'
        def stop():raise Cancelled('stop')
        with self.assertRaises(Cancelled):self.p.copy_as(parent,stop)
        self.assertEqual(list(parent.iterdir()),[])

@unittest.skipUnless(FF and FP,'FFmpeg/ffprobe unavailable')
class RC7Media(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        root=Path(self.tmp.name);self.root=root;self.r=Runner();src=root/'中文 original.mp4'
        self.r.run([FF,'-v','error','-y','-f','lavfi','-i','color=c=white:s=320x240:r=25:d=3','-f','lavfi','-i','anullsrc=r=48000:cl=mono','-t','3','-c:v','libx264','-c:a','aac',src])
        self.p=Project.create(root,'TEST','FQC','Fixture',src,probe(src,FP,self.r))
        self.p.set_track('en_sub',[dict(id='S001',start_ms=0,end_ms=1900,text='English subtitle test')])
        self.p.approve('en_sub')
    def test_destination_and_custom_qa(self):
        parent=self.root/'成品 輸出';parent.mkdir()
        out=export_video(self.p,FF,FP,self.r,'Original Chinese','English','Burn-in','Custom',destination=parent,style=dict(DEFAULT_STYLE,position='Top',background=50),custom_crf=24)
        self.assertTrue(out.parent.parent.samefile(parent))
        report=read_json(out.parent/'QA_report.json')
        self.assertEqual(report['options']['encoding_crf'],24)
        self.assertEqual(report['options']['subtitle_style']['position'],'Top')
        self.assertEqual(report['sizes']['output_bytes'],out.stat().st_size)
        self.assertEqual(report['source_sha256'],sha(self.p.source()))
        self.assertEqual(report['output_sha256'],sha(out))
        self.assertEqual(report['media']['width'],320)
        self.assertEqual(Project.open(self.p.root/'project.json').data['exports'][-1]['hash'],sha(out))
        second=export_video(self.p,FF,FP,self.r,'Original Chinese','English','Burn-in','High Quality',destination=parent)
        self.assertFalse(second.parent.samefile(out.parent))
        self.assertTrue(out.is_file())
    def test_preview_no_mutation(self):
        before=sha(self.p.root/'project.json')
        out=preview_subtitle_style(self.p,FF,self.r,'English','Preserve',0,DEFAULT_STYLE)
        self.assertEqual(sha(self.p.root/'project.json'),before)
        self.assertFalse(probe(out,FP,self.r)['audio'])
        self.assertTrue(self.p.approved('en_sub'))
        self.assertEqual(self.p.data['exports'],[])
        with self.assertRaises(ToolError):preview_subtitle_style(self.p,FF,self.r,'English','Preserve',2.5,DEFAULT_STYLE)
    def test_destination_failure_approval(self):
        with self.assertRaises(ToolError):export_video(self.p,FF,FP,self.r,'Original Chinese','English','Burn-in','Preserve',destination=self.root/'absent')
        self.assertEqual(self.p.data['exports'],[])
        self.p.data['approved'].pop('en_sub')
        with self.assertRaises(ToolError):export_video(self.p,FF,FP,self.r,'Original Chinese','English','Burn-in','Preserve')
