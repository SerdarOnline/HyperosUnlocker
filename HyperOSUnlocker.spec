# -*- mode: python ; coding: utf-8 -*-
import os
from PyInstaller.utils.hooks import collect_dynamic_libs, collect_submodules

binaries = []
binaries += collect_dynamic_libs('selenium')

hiddenimports = [
    'core',
    'fastboot_unlock',
    'i18n',
    'pyaes',
    'requests',
    'selenium.webdriver.common.selenium_manager',
    'selenium.webdriver.common.driver_finder',
    'selenium.webdriver.common.options',
    'selenium.webdriver.common.proxy',
    'selenium.webdriver.common.desired_capabilities',
    'selenium.webdriver.common.by',
    'selenium.webdriver.common.keys',
    'selenium.webdriver.common.service',
    'selenium.webdriver.common.utils',
    'selenium.webdriver.common.timeouts',
    'selenium.webdriver.common.window',
    'selenium.webdriver.common.alert',
    'selenium.webdriver.common.cookie',
]
hiddenimports += collect_submodules('selenium.webdriver.chrome')
hiddenimports += collect_submodules('selenium.webdriver.chromium')
hiddenimports += collect_submodules('selenium.webdriver.remote')


a = Analysis(
    ['hyperosunlocker_gui.py'],
    pathex=[],
    binaries=binaries,
    datas=[('xiaomi.ico', '.'), ('forum_logo.png', '.')],
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['PyQt5.QtBluetooth', 'PyQt5.QtDBus', 'PyQt5.QtDesigner', 'PyQt5.QtHelp', 'PyQt5.QtLocation', 'PyQt5.QtMultimedia', 'PyQt5.QtMultimediaWidgets', 'PyQt5.QtNetwork', 'PyQt5.QtNfc', 'PyQt5.QtOpenGL', 'PyQt5.QtPositioning', 'PyQt5.QtPrintSupport', 'PyQt5.QtQml', 'PyQt5.QtQuick', 'PyQt5.QtQuickWidgets', 'PyQt5.QtSensors', 'PyQt5.QtSerialPort', 'PyQt5.QtSql', 'PyQt5.QtSvg', 'PyQt5.QtTest', 'PyQt5.QtWebChannel', 'PyQt5.QtWebEngine', 'PyQt5.QtWebEngineCore', 'PyQt5.QtWebEngineWidgets', 'PyQt5.QtWebSockets', 'PyQt5.QtXml', 'PyQt5.QtXmlPatterns', 'PyQt5.Qt3DAnimation', 'PyQt5.Qt3DCore', 'PyQt5.Qt3DExtras', 'PyQt5.Qt3DInput', 'PyQt5.Qt3DLogic', 'PyQt5.Qt3DRender', 'selenium.webdriver.firefox', 'selenium.webdriver.edge', 'selenium.webdriver.safari', 'selenium.webdriver.ie', 'tkinter', 'matplotlib', 'pandas', 'numpy', 'PIL', 'IPython', 'pytest', 'doctest', 'pdb', 'unittest', 'test', 'curses', 'readline', 'pydoc', 'pydoc_data'],
    noarchive=False,
    optimize=2,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [('O', None, 'OPTION'), ('O', None, 'OPTION')],
    name='HyperOSUnlocker',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    version='version_info.txt' if os.path.exists('version_info.txt') else None,
    icon=['xiaomi.ico'],
)
