# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path
from PyInstaller.utils.hooks import copy_metadata
a = Analysis(['main.py'], pathex=[], binaries=[],
    datas=[('profiles/default.json','profiles')]+copy_metadata('pywin32'),
    hiddenimports=['win32com.client','win32com.client.dynamic','pythoncom','pywintypes'], hookspath=[], hooksconfig={}, runtime_hooks=[], excludes=[], noarchive=False)
pyz=PYZ(a.pure)
exe=EXE(pyz,a.scripts,[],exclude_binaries=True,name='AITrainingVideoTool',
    debug=False,bootloader_ignore_signals=False,strip=False,upx=False,console=False)
coll=COLLECT(exe,a.binaries,a.datas,strip=False,upx=False,name='AITrainingVideoTool')
