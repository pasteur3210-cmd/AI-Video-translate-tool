"""Strictly allowlisted encoding and ASS style options; no user-supplied filter syntax."""
from .core import ToolError

QUALITIES=('Preserve','High Quality','Balanced','Compact','Custom')
LEGACY_STYLE={'size':18,'outline':2,'shadow':1,'margin':14,'position':'Bottom','background':0,'font':'Auto','color':'White'}
DEFAULT_STYLE={'size':14,'outline':1,'shadow':0,'margin':10,'position':'Bottom','background':0,'font':'Auto','color':'White'}

def style_options(value=None):
    s=dict(LEGACY_STYLE if value is None else value)
    if set(s)!=set(LEGACY_STYLE):raise ToolError('Invalid subtitle style settings.')
    for k,lo,hi in [('size',10,26),('outline',0,3),('shadow',0,2),('margin',4,60),('background',0,80)]:
        if type(s[k]) is not int or not lo<=s[k]<=hi:raise ToolError('Invalid subtitle '+k)
    if s['position'] not in ('Bottom','Top'):raise ToolError('Invalid subtitle position.')
    if s['font'] not in ('Auto','Arial','Segoe UI','Microsoft JhengHei') or s['color'] not in ('White','Yellow'):raise ToolError('Invalid subtitle font/color.')
    return s

def burn_filter(language,style=None):
    s=style_options(style)
    font='Microsoft JhengHei' if language in ('Chinese','Bilingual') else 'Arial'
    if s['font']!='Auto':font=s['font']
    color='&H00FFFFFF' if s['color']=='White' else '&H0000FFFF'
    # ASS alpha: 00 opaque, FF transparent. 0% background = outline only.
    alpha=round(255*(1-s['background']/100))
    align=2 if s['position']=='Bottom' else 8
    border=3 if s['background'] else 1
    return ("subtitles=burn.srt:force_style='"
            f"FontName={font},FontSize={s['size']},PrimaryColour={color},"
            f"OutlineColour=&H{alpha if s['background'] else 0:02X}000000,BackColour=&H{alpha if s['background'] else 128:02X}000000,"
            f"BorderStyle={border},Outline={s['outline']},Shadow={s['shadow']},"
            f"MarginV={s['margin']},Alignment={align}'")

def encoding_options(quality,custom_crf=21):
    if quality not in QUALITIES:raise ToolError('Invalid video quality.')
    if type(custom_crf) is not int or not 16<=custom_crf<=30:raise ToolError('Custom CRF must be 16–30.')
    limit={'Balanced':1080,'Compact':720}.get(quality)
    filters=[f"scale=-2:'min(ih,{limit})'"] if limit else []
    crf={'High Quality':17,'Compact':25,'Custom':custom_crf}.get(quality,21)
    return filters,crf

def size_summary(source_bytes,output_bytes):
    return {'source_bytes':source_bytes,'output_bytes':output_bytes,
            'reduction_percent':round(100*(1-output_bytes/source_bytes),2) if source_bytes else None}
