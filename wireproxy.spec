# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec for WireGate
# Build:  pyinstaller wiregate.spec

a = Analysis(
    ['wiregate.pyw'],
    pathex=[],
    binaries=[('bin/wireproxy.exe', 'bin')],
    datas=[],
    hiddenimports=['pystray', 'pystray._win32', 'PIL', 'PIL.Image', 'PIL.ImageDraw'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['numpy', 'pandas', 'scipy', 'matplotlib', 'pytest',
              'setuptools', 'pip', 'wheel', 'distutils'],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='WireGate',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,              # No console window (GUI app)
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    # icon='icon.ico',          # Uncomment if you add an icon file
)
