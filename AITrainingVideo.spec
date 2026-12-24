# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path
a = Analysis(['main.py'], pathex=[], binaries=[],
    datas=[('scripts/speech_bridge.ps1','scripts'),('profiles/default.json','profiles')],
    hiddenimports=[], hookspath=[], hooksconfig={}, runtime_hooks=[], excludes=[], noarchive=False)
pyz=PYZ(a.pure)
exe=EXE(pyz,a.scripts,[],exclude_binaries=True,name='AITrainingVideoTool',
    debug=False,bootloader_ignore_signals=False,strip=False,upx=False,console=False)
coll=COLLECT(exe,a.binaries,a.datas,strip=False,upx=False,name='AITrainingVideoTool')
