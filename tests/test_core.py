import tempfile,unittest,os,json,wave,struct
from pathlib import Path
from atvt.core import *
from atvt.voice import compose,budget,frames,verify_master,cache_key
from atvt.translation import approved_api
class CoreTests(unittest.TestCase):
    def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
    def tearDown(self):self.tmp.cleanup()
    def cues(self):return [dict(id='B001',start_ms=100,end_ms=1000,text='FQC test'),dict(id='B002',start_ms=1100,end_ms=2000,text='PSE output')]
    def project(self,model='OPH-4941'):
        video=self.root/'src.mp4';video.write_bytes(b'test source')
        return Project.create(self.root,model,'FQC','Example',video,{'duration_ms':2500})
    def test_srt_roundtrip(self):
        f=self.root/'中 文.srt';atomic(f,srt(self.cues()));rows=parse_srt(f,'B');self.assertEqual(rows,self.cues())
    def test_invalid_bounds(self):
        for a in [-1,99,1000]:
            rows=self.cues();rows[1]['start_ms']=a
            if a==1000:rows[1]['end_ms']=1000
            with self.assertRaises(ToolError):validate(rows,2500)
        rows=self.cues();rows[1]['end_ms']=2600
        with self.assertRaises(ToolError):validate(rows,2500)
    def test_invalid_duplicate(self):
        rows=self.cues();rows[1]['id']=rows[0]['id']
        with self.assertRaises(ToolError):validate(rows,2500)
    def test_tsv(self):
        f=self.root/'test.tsv';atomic(f,'0.100\t1.000\tFQC test\n');self.assertEqual(read_timed(f,'B')[0],self.cues()[0])
    def test_profile_isolation(self):
        a=self.project();b=self.project('GRG-4361u');self.assertFalse(a.root.samefile(b.root));self.assertFalse(any(x['en']=='OPH-4941' for x in b.data['glossary']))
    def test_invalidation_and_reopen(self):
        p=self.project();p.set_track('blocks',self.cues());p.approve('blocks');self.assertTrue(p.approved('blocks'))
        subs=make_subtitles(p.data['blocks']);p.set_track('en_sub',subs);p.approve('en_sub')
        p.set_track('en_sub',subs);self.assertTrue(p.approved('blocks'))
        c=self.cues();c[0]['text']='Changed';p.set_track('blocks',c);self.assertFalse(p.approved('blocks'));self.assertFalse(p.approved('en_sub'))
        self.assertTrue(list((p.root/'verification/revisions').glob('*.json')))
        q=Project.open(p.root/'project.json');self.assertEqual(q.data['blocks'],c)
    def test_origin_hash(self):
        p=self.project();self.assertTrue(p.source().exists());Path(p.data['source']).write_bytes(b'changed')
        with self.assertRaises(ToolError):p.source()
    def test_translation_integrity(self):
        raw=[dict(id='C001',start_ms=0,end_ms=1000,text='電池 40%')]
        rows,w=import_translation({'translations':[{'id':'C001','en':'Battery 50%'}]},raw);self.assertTrue(w)
        for x in ({'translations':[]},{'translations':[{'id':'C002','en':'wrong'}]},{'translations':[{'id':'C001','en':'x'},{'id':'C001','en':'y'}]}):
            with self.assertRaises(ToolError):import_translation(x,raw)
    def test_terms(self):
        t=spoken_text('OPH-4941 FQC, BMSID. FQCX.',profile_terms('OPH-4941'));self.assertIn('F Q C, B M S I D',t);self.assertIn('FQCX',t)
    def test_mapping(self):
        b=self.cues();sub=make_subtitles(b);self.assertEqual(mapping_issues(sub,b),[])
        sub[1]['parent']='';self.assertTrue(mapping_issues(sub,b))
    def test_bilingual(self):
        e=self.cues();z=[dict(c,text='中文') for c in e];r=bilingual(e,z);self.assertIn('中文',r[0]['text'])
    def test_api_consent_required(self):
        with self.assertRaises(ToolError):approved_api({},'https://example.invalid/v1/chat/completions','x',False)
    def test_compose_silence_and_bounds(self):
        # Silent WAV fixture ONLY; does not simulate real speech quality.
        a=self.root/'a.wav'
        with wave.open(str(a),'wb') as w:w.setnchannels(1);w.setsampwidth(2);w.setframerate(48000);w.writeframes(bytes(4800*2))
        output=self.root/'master.wav';compose(self.cues(),[a,a],2500,output);self.assertEqual(frames(output),120000)
        with self.assertRaises(ToolError):compose(self.cues(),[a],2500,output)
    def test_budget_and_cache(self):
        b=self.cues()[0];self.assertEqual(budget(b),39360);self.assertNotEqual(cache_key(b,[],'Zira'),cache_key(b,[],'David'))
    def test_untranslated_block_not_approved(self):
        p=self.project();b=self.cues();b[0]['text']='[TRANSLATE] 中文';p.set_track('blocks',b)
        with self.assertRaises(ToolError):p.approve('blocks')
if __name__=='__main__':unittest.main()
