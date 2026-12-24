"""Direct desktop SAPI COM (per-thread apartment), no script or policy changes."""
from contextlib import contextmanager
from pathlib import Path
import os, time
from .core import ToolError

@contextmanager
def apartment():
    if os.name != 'nt':
        raise ToolError('Windows desktop SAPI requires Windows.')
    try:
        import pythoncom
        from win32com.client.dynamic import Dispatch
    except ImportError as exc:
        raise ToolError('Bundled COM runtime is missing. Extract the complete Windows artifact.') from exc
    pythoncom.CoInitialize()
    try:
        yield Dispatch
    finally:
        pythoncom.CoUninitialize()

def token_info(token):
    def attr(name):
        try: return str(token.GetAttribute(name))
        except Exception: return ''
    langs = []
    for value in attr('Language').split(';'):
        try: langs.append(int(value.strip(),16))
        except ValueError: pass
    name = attr('Name') or str(token.GetDescription())
    # English (US) LCID 0x0409; do not claim another locale is en-US.
    return dict(name=name,culture='en-US' if 0x409 in langs else '',
                gender=attr('Gender'),token_id=str(token.Id))

def tokens(voice):
    collection=voice.GetVoices()
    return [collection.Item(i) for i in range(collection.Count)]

def sapi_list(runner):
    runner.check()
    try:
        with apartment() as dispatch:
            speaker=dispatch('SAPI.SpVoice')
            result=[token_info(t) for t in tokens(speaker)]
            del speaker
    except ToolError: raise
    except Exception as exc:
        raise ToolError('Windows SAPI voice enumeration failed: '+str(exc)) from exc
    runner.check()
    return result

def render_sapi(text,voice,rate,dest,runner):
    runner.check()
    if not text.strip() or not -10<=int(rate)<=10:raise ToolError('Invalid speech text or rate.')
    dest=Path(dest).resolve()
    dest.unlink(missing_ok=True)
    try:
        with apartment() as dispatch:
            speaker=None;stream=None;candidates=[];opened=False
            try:
                speaker=dispatch('SAPI.SpVoice')
                candidates=[t for t in tokens(speaker) if token_info(t)['name']==voice and token_info(t)['culture']=='en-US']
                if len(candidates)!=1:raise ToolError('Selected English voice is missing or ambiguous: '+voice)
                stream=dispatch('SAPI.SpFileStream')
                speaker.Voice=candidates[0]
                speaker.Rate=int(rate)
                stream.Open(str(dest),3,False) # SSFMCreateForWrite
                opened=True
                speaker.AudioOutputStream=stream
                speaker.Speak(text,1|16) # async, literal non-XML text
                deadline=time.monotonic()+180
                while not speaker.WaitUntilDone(100):
                    runner.check()
                    if time.monotonic()>deadline:raise ToolError('Windows speech timed out.')
                runner.check()
            except BaseException:
                if speaker is not None and opened:
                    try:speaker.Speak('',2|16) # purge pending speech
                    except Exception:pass
                raise
            finally:
                try:
                    if opened:stream.Close()
                finally:
                    del speaker,stream,candidates
        if not dest.is_file() or dest.stat().st_size<=44:raise ToolError('SAPI returned no usable WAV.')
    except ToolError:
        dest.unlink(missing_ok=True)
        raise
    except Exception as exc:
        dest.unlink(missing_ok=True)
        raise ToolError('Windows SAPI speech failed: '+str(exc)) from exc
