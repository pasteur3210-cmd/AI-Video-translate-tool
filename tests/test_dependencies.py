import json, tempfile, unittest, zipfile, hashlib, os, sys
from pathlib import Path
from unittest.mock import patch
from atvt import VERSION
from atvt.core import sha, write_json, ToolError
from atvt.dependencies import Dependencies, LAYOUT, verify_bundle, environment_check, choose_voice
from atvt.media import Runner
from scripts.prepare_dependencies import stage_archives,safe_extract,find_crt_dir,CRT_REQUIRED

class DependencyTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
        self.bundle=self.root/'portable folder';self.bundle.mkdir()
        for name in LAYOUT.values():
            p=self.bundle/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b'fixture '+name.encode())
        self.dll=self.bundle/'tools/whisper/backend.dll';self.dll.write_bytes(b'dll fixture')
        self.notice=self.bundle/'THIRD_PARTY_NOTICES/NOTICE.md';self.notice.parent.mkdir();self.notice.write_text('fixture')
        self.manifest()
    def tearDown(self):self.tmp.cleanup()
    def manifest(self):
        files={p.relative_to(self.bundle).as_posix():sha(p) for p in self.bundle.rglob('*') if p.is_file() and p.name!='tools_manifest.json'}
        write_json(self.bundle/'tools_manifest.json',dict(schema=1,app_version=VERSION,files=files))
    def assertSameFile(self,actual,expected):
        # Windows 8.3 names (RUNNER~1) and expanded names (runneradmin)
        # can refer to the same file/folder, while Path equality is lexical.
        self.assertTrue(Path(actual).samefile(expected),f'Expected same filesystem object: {actual!s} vs {expected!s}')
    def test_path_identity_alias_and_wrong_target(self):
        expected=self.bundle/LAYOUT['ffmpeg']
        alias=expected.parent/'..'/'ffmpeg'/expected.name
        self.assertNotEqual(str(alias),str(expected))
        self.assertSameFile(alias,expected)
        # Also exercise the temp-root alias on Windows runners where it is short.
        self.assertSameFile(expected.resolve(),expected)
        unrelated=self.root/'unrelated.exe';unrelated.write_bytes(expected.read_bytes())
        with self.assertRaises(AssertionError):
            self.assertSameFile(unrelated,expected)
    def test_no_path_resolution(self):
        with patch('shutil.which',side_effect=AssertionError('No PATH fallback')):
            d=Dependencies(self.bundle)
            ff,fp,wh,mo,t=d.media({},True)
            self.assertSameFile(ff,self.bundle/LAYOUT['ffmpeg'])
            self.assertSameFile(fp,self.bundle/LAYOUT['ffprobe'])
            self.assertSameFile(wh,self.bundle/LAYOUT['whisper'])
            self.assertSameFile(mo,self.bundle/LAYOUT['model_path'])
            self.assertEqual(t,6)
    def test_missing_manifest_blocks(self):
        (self.bundle/'tools_manifest.json').unlink()
        with self.assertRaisesRegex(ToolError,'manifest'):Dependencies(self.bundle).media({})
    def test_corrupted_model_blocks_even_after_cache(self):
        d=Dependencies(self.bundle);d.media({},True)
        (self.bundle/LAYOUT['model_path']).write_bytes(b'broken')
        with self.assertRaisesRegex(ToolError,'integrity'):d.media({},True)
        # Unrelated media stage may still function if no ASR requested.
        self.assertSameFile(d.media({})[0],self.bundle/LAYOUT['ffmpeg'])
    def test_deleted_dll_blocks(self):
        self.dll.unlink()
        with self.assertRaisesRegex(ToolError,'inventory'):Dependencies(self.bundle).media({},True)
    def test_unexpected_dll_blocks(self):
        (self.dll.parent/'injected.dll').write_bytes(b'bad')
        with self.assertRaisesRegex(ToolError,'inventory'):verify_bundle(self.bundle)
    def test_manifest_version(self):
        self.manifest();p=self.bundle/'tools_manifest.json';m=json.loads(p.read_text());m['app_version']='wrong';write_json(p,m)
        with self.assertRaisesRegex(ToolError,'version'):verify_bundle(self.bundle)
    def test_invalid_override(self):
        d=Dependencies(self.bundle)
        with self.assertRaises(ToolError):d.resolve('ffmpeg',str(self.root/'nosuch.exe'))
        model=self.root/'bad.bin';model.write_bytes(b'bad model'*200)
        with self.assertRaisesRegex(ToolError,'GGML'):d.resolve('model_path',str(model))
    def test_managed_override_cannot_bypass_corruption(self):
        d=Dependencies(self.bundle);x=self.bundle/LAYOUT['ffmpeg'];x.write_bytes(b'bad')
        with self.assertRaisesRegex(ToolError,'integrity'):d.resolve('ffmpeg',str(x))
    def test_manifest_escape(self):
        p=self.bundle/'tools_manifest.json';m=json.loads(p.read_text());m['files']['tools/../evil']='a'*64;write_json(p,m)
        with self.assertRaisesRegex(ToolError,'Invalid deployment'):verify_bundle(self.bundle)
    def test_ffmpeg_missing(self):
        (self.bundle/LAYOUT['ffmpeg']).unlink()
        with self.assertRaisesRegex(ToolError,'inventory'):Dependencies(self.bundle).media({})
    def test_voice_priority(self):
        male=dict(name='David',gender='Male',culture='en-US')
        female=dict(name='Microsoft Zira Desktop',gender='Female',culture='en-US')
        other=dict(name='Other Female',gender='Female',culture='en-US')
        self.assertEqual(choose_voice([male,other,female]),female['name'])
        self.assertEqual(choose_voice([male]),'')
        self.assertEqual(choose_voice([female,other],other['name']),other['name'])
    def test_environment_statuses(self):
        class FakeRunner:
            def check(self):pass
            def run(self,args,**kw):
                flag=args[1]
                return {'-version':'version fixture','-hide_banner':'libx264 aac mov_text libmp3lame subtitles atempo','-h':'help'}[flag]
        rows,_=environment_check(Dependencies(self.bundle),{},self.root/'output',FakeRunner(),lambda r:[],min_free=0)
        self.assertEqual(len(rows),7)
        self.assertEqual([r['item'] for r in rows if r['status']=='BLOCKED'],['English female voice'])
    def test_safe_zip_traversal(self):
        z=self.root/'unsafe.zip'
        with zipfile.ZipFile(z,'w') as f:f.writestr('../escape','bad')
        with self.assertRaisesRegex(RuntimeError,'Unsafe ZIP'):safe_extract(z,self.root/'unzip')
        self.assertFalse((self.root/'escape').exists())
    def create_crt(self,vs,name,complete=True,arch='x64'):
        p=vs/'VC'/'Redist'/'MSVC'/name/arch/'Microsoft.VC143.CRT';p.mkdir(parents=True,exist_ok=True)
        names=CRT_REQUIRED if complete else {'msvcp140.dll'}
        for n in names:(p/n).write_bytes(b'fixture')
        return p
    def test_crt_mixed_names_numeric_latest(self):
        vs=self.root/'VS installation'
        self.create_crt(vs,'14.9.100')
        wanted=self.create_crt(vs,'14.40.30000')
        self.create_crt(vs,'v143')
        self.create_crt(vs,'README')
        # The precise RC2 regression: v143 alongside numeric directories.
        self.assertSameFile(find_crt_dir(vs),wanted)
    def test_crt_skip_incomplete_latest(self):
        vs=self.root/'VS'
        old=self.create_crt(vs,'14.38.20000')
        self.create_crt(vs,'14.44.10000',False)
        self.create_crt(vs,'14.50.10000',arch='x86')
        self.assertSameFile(find_crt_dir(vs),old)
    def test_crt_alias_only(self):
        vs=self.root/'VS'
        expected=self.create_crt(vs,'v143')
        self.assertSameFile(find_crt_dir(vs),expected)
    def test_crt_missing_or_incomplete(self):
        vs=self.root/'VS'
        self.assertIsNone(find_crt_dir(vs))
        self.create_crt(vs,'14.44.10000',False)
        self.create_crt(vs,'v143',False)
        self.create_crt(vs,'other')
        self.assertIsNone(find_crt_dir(vs))
    def test_crt_cli_passes_selected_directory_to_stager(self):
        from scripts import prepare_dependencies as prepare
        vs=self.root/'VS path with spaces';wanted=self.create_crt(vs,'14.40.1')
        self.create_crt(vs,'v143')
        args=['prepare_dependencies.py','--destination',str(self.root/'dest'),'--cache',str(self.root/'cache'),'--require-crt','--vs-installation',str(vs)]
        with patch.object(sys,'argv',args),patch.object(prepare,'fetch',side_effect=lambda url,dest,expected=None: dest),patch.object(prepare,'stage_archives') as stage:
            prepare.main()
        self.assertSameFile(stage.call_args.args[5],wanted)
        self.assertTrue(stage.call_args.kwargs['require_crt'])
    def test_stage_archive_and_lock_check(self):
        ff=self.root/'f.zip';wh=self.root/'w.zip';mo=self.root/'model.bin'
        with zipfile.ZipFile(ff,'w') as z:
            z.writestr('ffmpeg-9.1/bin/ffmpeg.exe',b'ff');z.writestr('ffmpeg-9.1/bin/ffprobe.exe',b'fp');z.writestr('ffmpeg-9.1/LICENSE',b'license')
        with zipfile.ZipFile(wh,'w') as z:
            z.writestr('Release/whisper-cli.exe',b'wh');z.writestr('Release/ggml.dll',b'dll')
        mo.write_bytes(b'model fixture')
        lock={k:{'version':'test','sha256':sha(p),'url':'https://example.invalid/'+k} for k,p in [('ffmpeg',ff),('whisper',wh),('model',mo)]}
        lock['model']['filename']='ggml-small-q5_1.bin';out=self.root/'staged'
        stage_archives(out,ff,wh,mo,lock)
        self.assertTrue((out/'tools/whisper/ggml.dll').is_file());verify_bundle(out)
        with self.assertRaisesRegex(RuntimeError,'App-local VC143 runtime missing'):
            stage_archives(self.root/'no_crt',ff,wh,mo,lock,require_crt=True)
        crt=self.root/'crt';crt.mkdir()
        for name in ('msvcp140.dll','vcruntime140.dll','vcruntime140_1.dll'):(crt/name).write_bytes(b'CRT fixture')
        good=self.root/'with_crt';stage_archives(good,ff,wh,mo,lock,crt_dir=crt,require_crt=True)
        self.assertTrue((good/'tools/whisper/msvcp140.dll').is_file());verify_bundle(good)
        mo.write_bytes(b'bad')
        with self.assertRaisesRegex(RuntimeError,'Locked hash mismatch'):stage_archives(self.root/'rejected',ff,wh,mo,lock)
        self.assertFalse((self.root/'rejected'/'tools_manifest.json').exists())
if __name__=='__main__':unittest.main()
