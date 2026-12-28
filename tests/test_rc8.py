"""RC8 regression: actual rendered alignment, run labels, and GUI state."""
import os, shutil, subprocess, tempfile, unittest
from pathlib import Path
from atvt.core import write_json, read_json
from atvt.export_options import DEFAULT_STYLE, latest_export_options
from atvt.media import Runner, probe, export_video, preview_subtitle_style
from atvt.core import Project
from atvt.ui_layout import configure_navigation, TAB_SELECTED, TAB_NORMAL

FF=os.environ.get('ATVT_TEST_FFMPEG') or shutil.which('ffmpeg')
FP=os.environ.get('ATVT_TEST_FFPROBE') or shutil.which('ffprobe')

class RC8Options(unittest.TestCase):
    def test_latest_options_and_old_qa(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'film.mp4';record={'path':str(p),'hash':'abc'}
            opts={'voice':'English','subtitle_language':'English','subtitle_mode':'Burn-in',
                  'quality':'Preserve','encoding_crf':21,'subtitle_style':DEFAULT_STYLE}
            self.assertIn('unavailable',latest_export_options(record))
            write_json(p.parent/'QA_report.json',{'output_sha256':'abc','options':opts})
            self.assertIn('Burn-in | Preserve | CRF 21',latest_export_options(record))
            self.assertIn('Style: Bottom',latest_export_options(record))
            write_json(p.parent/'QA_report.json',{'output_sha256':'different','options':opts})
            self.assertIn('unavailable',latest_export_options(record))
            self.assertIn('CRF 21',latest_export_options(dict(record,options=opts)))
            self.assertIn('Video stream copied',latest_export_options(dict(record,options=dict(opts,encoding_crf=None))))
    def test_navigation_mapping(self):
        # Check style declarations even when no graphical display is available.
        from unittest.mock import Mock
        s=Mock();configure_navigation(s)
        s.theme_use.assert_called_once_with('clam')
        args,kw=s.map.call_args
        self.assertEqual(args,('TNotebook.Tab',))
        self.assertEqual(kw['background'][0],('selected',TAB_SELECTED))
        self.assertEqual(kw['foreground'][0],('selected','#FFFFFF'))
        self.assertNotEqual(TAB_SELECTED,TAB_NORMAL)

@unittest.skipUnless(FF and FP,'FFmpeg/ffprobe unavailable')
class RC8Render(unittest.TestCase):
    def test_preview_and_final_top_bottom(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);r=Runner();src=root/'原始 source.mp4'
            r.run([FF,'-v','error','-y','-f','lavfi','-i','color=c=black:s=640x360:r=25:d=2',
                   '-f','lavfi','-i','anullsrc=r=48000:cl=mono','-t','2','-c:v','libx264','-c:a','aac',src])
            p=Project.create(root,'TEST','FQC','Position',src,probe(src,FP,r))
            p.set_track('en_sub',[dict(id='S001',start_ms=0,end_ms=1900,text='Subtitle positioning test')])
            p.approve('en_sub')
            def bounds(out):
                raw=subprocess.check_output([FF,'-v','error','-ss','0.5','-i',str(out),'-frames:v','1','-pix_fmt','gray','-f','rawvideo','-'])
                self.assertEqual(len(raw),640*360)
                points=[(i%640,i//640) for i,v in enumerate(raw) if v>180]
                self.assertTrue(points)
                return min(x for x,y in points),min(y for x,y in points),max(x for x,y in points),max(y for x,y in points)
            for pos in ('Top','Bottom'):
                style=dict(DEFAULT_STYLE,position=pos)
                pre=preview_subtitle_style(p,FF,r,'English','Preserve',0,style)
                out=export_video(p,FF,FP,r,'Original Chinese','English','Burn-in','Preserve',style=style)
                for f in (pre,out):
                    x1,y1,x2,y2=bounds(f)
                    self.assertLess(abs((x1+x2)/2-320),30,(pos,f.name,(x1,y1,x2,y2)))
                    if pos=='Top':self.assertLess(y2,90,(pos,f.name,(x1,y1,x2,y2)))
                    else:self.assertGreater(y1,270,(pos,f.name,(x1,y1,x2,y2)))
                self.assertEqual(p.data['exports'][-1]['options']['subtitle_style']['position'],pos)
                self.assertEqual(read_json(out.parent/'QA_report.json')['options']['encoding_crf'],21)
                self.assertIn('Style: '+pos,latest_export_options(p.data['exports'][-1]))

class RC8GUI(unittest.TestCase):
    def test_live_notebook_and_crf(self):
        import tkinter as tk
        from unittest.mock import patch
        from atvt.gui import App
        try:
            root=tk.Tk();root.destroy()
        except tk.TclError:
            self.skipTest('No graphical display')
        with patch.object(App,'initial_check',lambda self:None):
            app=App()
            try:
                app.v('quality').set('Preserve');app.root.update_idletasks()
                self.assertEqual(app.style.lookup('TNotebook.Tab','background',('selected',)),TAB_SELECTED)
                self.assertEqual(app.style.lookup('TNotebook.Tab','background',('!selected',)),TAB_NORMAL)
                self.assertEqual(str(app.crf_box.cget('state')),'disabled')
                app.v('quality').set('Custom');app.v('custom_crf').set('25')
                self.assertEqual(str(app.crf_box.cget('state')),'readonly')
                self.assertEqual(app.active_crf(),25)
                app.v('quality').set('Preserve')
                self.assertEqual(str(app.crf_box.cget('state')),'disabled')
                self.assertEqual(app.active_crf(),21)
                app.select('Timeline');app.timeline_tabs.select(1);app.root.update_idletasks()
                self.assertEqual(app.tabs.select(),str(app.page_outer['Timeline']))
                self.assertEqual(app.timeline_tabs.index('current'),1)
            finally:app.close()
