import contextlib, os, tempfile, unittest, wave
from pathlib import Path
from unittest.mock import patch
from atvt import sapi
from atvt.core import Project, ToolError, sha, digest
from atvt.media import Runner, whisper_run, decode_process, Cancelled
from atvt.ui_layout import fit_geometry, literal_replace
from atvt.dependencies import choose_voice

class Token:
    def __init__(self,name='Microsoft Zira Desktop',lang='409',gender='Female'):
        self.attrs={'Name':name,'Language':lang,'Gender':gender};self.Id=name
    def GetAttribute(self,name):return self.attrs[name]
    def GetDescription(self):return self.Id

class Collection:
    def __init__(self,items):self.items=items;self.Count=len(items)
    def Item(self,i):return self.items[i]

class Speaker:
    def __init__(self,items):self.items=items;self.flags=[];self.Rate=0
    def GetVoices(self):return Collection(self.items)
    def Speak(self,text,flags):self.flags.append((text,flags))
    def WaitUntilDone(self,ms):return True

class FileStream:
    def Open(self,path,mode,events):self.path=Path(path);self.mode=mode
    def Close(self):self.path.write_bytes(b'\0'*100) # mock output only, not generated speech

class RC5Tests(unittest.TestCase):
    def test_com_tokens_and_selection(self):
        voice=Speaker([Token(),Token('Microsoft David Desktop','409','Male'),Token('Hanhan','404','Female')])
        @contextlib.contextmanager
        def apartment():yield lambda name:voice
        with patch.object(sapi,'apartment',apartment):
            rows=sapi.sapi_list(Runner())
        self.assertEqual(choose_voice(rows),'Microsoft Zira Desktop')
        self.assertEqual(rows[2]['culture'],'')
        self.assertEqual(rows[0]['token_id'],'Microsoft Zira Desktop')
    def test_com_wav_and_literal_text(self):
        speaker=Speaker([Token()]);stream=FileStream()
        @contextlib.contextmanager
        def apartment():yield lambda name:speaker if name=='SAPI.SpVoice' else stream
        with tempfile.TemporaryDirectory() as d,patch.object(sapi,'apartment',apartment):
            p=Path(d)/'中文.wav';sapi.render_sapi('A < B','Microsoft Zira Desktop',2,p,Runner())
            self.assertTrue(p.is_file());self.assertEqual(stream.mode,3)
            self.assertEqual(speaker.Rate,2);self.assertEqual(speaker.flags,[('A < B',17)])
    def test_com_missing_voice_rejects(self):
        @contextlib.contextmanager
        def apartment():yield lambda name:Speaker([Token('David','409','Male')])
        with tempfile.TemporaryDirectory() as d,patch.object(sapi,'apartment',apartment):
            p=Path(d)/'voice.wav'
            with self.assertRaises(ToolError):sapi.render_sapi('Test','Zira',0,p,Runner())
            self.assertFalse(p.exists())
    def test_com_cancel(self):
        speaker=Speaker([Token()]);stream=FileStream();r=Runner()
        def wait(ms):r.cancel.set();return False
        speaker.WaitUntilDone=wait
        @contextlib.contextmanager
        def apartment():yield lambda name:speaker if name=='SAPI.SpVoice' else stream
        with tempfile.TemporaryDirectory() as d,patch.object(sapi,'apartment',apartment):
            p=Path(d)/'voice.wav'
            with self.assertRaises(Cancelled):sapi.render_sapi('Test','Microsoft Zira Desktop',0,p,r)
            self.assertFalse(p.exists());self.assertIn(('',18),speaker.flags)
    def test_unicode_staging_and_cleanup(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);src=root/'中文 路徑';src.mkdir();exe=src/'whisper-cli.exe';model=src/'model.bin';audio=src/'中文.wav';dll=src/'ggml.dll';out=src/'result'
            for p in (exe,model,audio,dll):p.write_bytes(p.name.encode())
            seen=[]
            class Fake(Runner):
                def run(self,args,cwd=None):
                    seen.append(cwd);self.assert_all(args,cwd)
                    Path(args[-1]).with_suffix('.srt').write_text('test',encoding='utf8')
                    Path(args[-1]).with_suffix('.txt').write_text('test',encoding='utf8')
                def assert_all(self,args,cwd):
                    assert all(str(a).isascii() for a in args)
                    assert (cwd/'ggml.dll').is_file()
                    assert Path(args[2]).read_bytes()==model.read_bytes()
            with patch('atvt.media.ascii_work_root',return_value=root):
                whisper_run(exe,model,audio,out,6,Fake())
            self.assertEqual(out.with_suffix('.srt').read_text(),'test');self.assertFalse(seen[0].exists())
    def test_unicode_stage_cleanup_on_failure(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);src=root/'中文';src.mkdir()
            exe,model,audio=[src/name for name in ('whisper-cli.exe','model.bin','audio.wav')]
            for p in (exe,model,audio):p.write_bytes(b'fixture')
            class Fake(Runner):
                def run(self,args,cwd=None):
                    raise ToolError('test failure')
            with patch('atvt.media.ascii_work_root',return_value=root):
                with self.assertRaises(ToolError):whisper_run(exe,model,audio,src/'out',6,Fake())
            remaining=list(root.iterdir())
            self.assertEqual(len(remaining),1)
            self.assertTrue(remaining[0].samefile(src))
    def test_no_empty_or_identical_replace(self):
        rows=[{'id':'C001','text':'AA AA'}]
        with self.assertRaises(ValueError):literal_replace(rows,'','x')
        out,n=literal_replace(rows,'AA','AA')
        self.assertEqual(n,2);self.assertEqual(out,rows)
    def test_decode_traditional_chinese_legacy(self):
        if os.name!='nt':
            with patch('atvt.media.locale.getpreferredencoding',return_value='cp950'):
                self.assertEqual(decode_process('權限不足'.encode('cp950')),'權限不足')
    def test_decode_and_layout(self):
        self.assertEqual(decode_process('中文'.encode('utf-8')),'中文')
        self.assertEqual(decode_process('中文'.encode('utf-16')),'中文')
        for area in [(0,0,1920,1040),(0,0,800,560),(-1280,0,0,720)]:
            w,h,x,y=fit_geometry(area)
            self.assertTrue(area[0]<=x<x+w<=area[2]);self.assertTrue(area[1]<=y<y+h<=area[3])
    def test_corrected_track_preserves_raw_and_invalidates(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);source=root/'source.mp4';source.write_bytes(b'fixture')
            p=Project.create(root,'TEST','FQC','Training',source,{'duration_ms':4000})
            rows=[dict(id='C001',start_ms=0,end_ms=3000,text='錯字')]
            p.set_track('raw',rows);p.set_track('zh',rows.copy());p.approve('zh')
            new,count=literal_replace(p.data['zh'],'錯','正');self.assertEqual(count,1)
            p.set_track('zh',new)
            self.assertEqual(p.data['raw'],rows);self.assertFalse(p.approved('zh'))
            self.assertEqual(p.data['zh'][0]['text'],'正字')
            other=root/'copy.mp4';other.write_bytes(source.read_bytes());p.relink_source(other)
            self.assertTrue(p.source().samefile(other), 'Relink must refer to the selected file, regardless of 8.3 alias spelling')
            self.assertFalse(p.source().samefile(source), 'Identical bytes are not sufficient to assert file identity')
            self.assertEqual(sha(p.source()),sha(source))
            q=Project.open(p.root/'project.json')
            self.assertTrue(q.source().samefile(other))
            wrong=root/'wrong.mp4';wrong.write_bytes(b'not identical')
            with self.assertRaises(ToolError):p.relink_source(wrong)
            self.assertTrue(p.source().samefile(other))
            other.write_bytes(b'not identical')
            with self.assertRaises(ToolError):p.source()
    def test_file_identity_alternate_spelling_and_wrong_target(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);child=root/'nested';child.mkdir()
            selected=root/'selected.mp4';same_bytes=root/'unrelated.mp4'
            selected.write_bytes(b'fixture');same_bytes.write_bytes(b'fixture')
            alternate=child/'..'/'selected.mp4'
            self.assertNotEqual(alternate,selected)
            self.assertTrue(alternate.samefile(selected.resolve()))
            self.assertTrue(selected.samefile(selected.resolve()))
            self.assertFalse(alternate.samefile(same_bytes))
            self.assertEqual(sha(alternate),sha(same_bytes))
    @unittest.skipUnless(os.name=='nt','Windows COM unavailable on test host')
    def test_windows_sapi_native_enumeration(self):
        self.assertIsInstance(sapi.sapi_list(Runner()),list)

if __name__=='__main__':unittest.main()
