# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=[],
    datas=[
        ("AirCast/Public.apk", "AirCast"),

        # adb 只带运行必需的 3 个文件（其余 platform-tools 工具与投屏无关）
        ('resources/adb/adb.exe', 'resources/adb'),
        ('resources/adb/AdbWinApi.dll', 'resources/adb'),
        ('resources/adb/AdbWinUsbApi.dll', 'resources/adb'),
        # scrcpy 目录里的 adb.exe 与 resources/adb 重复（启动时通过 ADB 环境变量定位），剔除
        ('resources/scrcpy', 'resources/scrcpy'),
        ('resources/assets', 'resources/assets'),
        ('resources/app_icons', 'resources/app_icons'),
    ],
    hiddenimports=["pyaxmlparser", "aiortc", "aioice", "pylibsrtp"],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["PyQt6", "PyQt5", "PySide2", "IPython", "jupyter", "matplotlib", "pytest", "tkinter", "pandas", "scipy", "torch", "notebook", "jedi"],
    noarchive=False,
    optimize=0,
)
a.datas = [("AirCast/Sìglow.apk", src, typ) if name.replace(chr(92),"/")=="AirCast/Public.apk" else (name,src,typ) for name,src,typ in a.datas]
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='Aurora',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['resources/assets/app-icon.ico'],
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='Aurora',
)
