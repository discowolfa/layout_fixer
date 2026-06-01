# -*- mode: python ; coding: utf-8 -*-

from PyInstaller.utils.hooks import collect_data_files

wordfreq_datas = collect_data_files(
    'wordfreq',
    includes=[
        'data/small_en.msgpack.gz',
        'data/small_es.msgpack.gz',
        'data/small_ru.msgpack.gz',
        'data/large_en.msgpack.gz',
        'data/large_es.msgpack.gz',
        'data/large_ru.msgpack.gz',
    ],
)

a = Analysis(
    ['layout_fixer.py'],
    pathex=[],
    binaries=[],
    datas=wordfreq_datas,
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='layout_fixer',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon='assets/layout_fixer.ico',
    version='version_info.txt',
)
