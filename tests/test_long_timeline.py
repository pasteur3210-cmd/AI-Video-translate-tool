import tempfile,unittest,wave
from pathlib import Path
from atvt.core import validate,make_subtitles,mapping_issues
from atvt.voice import compose,frames,RATE
class LongTimeline(unittest.TestCase):
    def test_987_5_seconds_62_blocks(self):
        # Duration/count from SOP; SILENT fixture only, not the unprovided 16:28 video.
        duration=987500
        blocks=[dict(id=f'B{i+1:03}',start_ms=i*15500,end_ms=i*15500+10000,text=f'Test block {i+1}.') for i in range(62)]
        validate(blocks,duration);self.assertEqual(mapping_issues(make_subtitles(blocks),blocks),[])
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);segment=p/'silent_fixture.wav';master=p/'master.wav'
            with wave.open(str(segment),'wb') as w:
                w.setnchannels(1);w.setsampwidth(2);w.setframerate(RATE);w.writeframes(bytes(RATE//4*2))
            compose(blocks,[segment]*62,duration,master)
            self.assertEqual(frames(master),47400000)
if __name__=='__main__':unittest.main()
