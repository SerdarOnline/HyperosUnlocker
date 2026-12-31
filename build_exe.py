"""
EXE Builder Script for HyperOS Bootloader Unlocker
Copyright © 2026 SerdarOnline
"""

import os
import PyInstaller.__main__

from core import APP_NAME, APP_VERSION, APP_VERSION_TUPLE, COPYRIGHT

# Proje dizini
project_dir = os.path.dirname(os.path.abspath(__file__))
version_str = f"{APP_VERSION}.0"

# Version info dosyası oluştur
version_info = f"""
VSVersionInfo(
  ffi=FixedFileInfo(
    filevers={APP_VERSION_TUPLE},
    prodvers={APP_VERSION_TUPLE},
    mask=0x3f,
    flags=0x0,
    OS=0x40004,
    fileType=0x1,
    subtype=0x0,
    date=(0, 0)
  ),
  kids=[
    StringFileInfo(
      [
      StringTable(
        u'040904B0',
        [StringStruct(u'CompanyName', u'SerdarOnline'),
        StringStruct(u'FileDescription', u'{APP_NAME} - Xiaomi Bootloader Kilit Açma Aracı'),
        StringStruct(u'FileVersion', u'{version_str}'),
        StringStruct(u'InternalName', u'HyperOSUnlocker'),
        StringStruct(u'LegalCopyright', u'{COPYRIGHT}. Tüm hakları saklıdır.'),
        StringStruct(u'OriginalFilename', u'HyperOSUnlocker.exe'),
        StringStruct(u'ProductName', u'{APP_NAME}'),
        StringStruct(u'ProductVersion', u'{version_str}')])
      ]),
    VarFileInfo([VarStruct(u'Translation', [1033, 1200])])
  ]
)
"""

version_file = os.path.join(project_dir, "version_info.txt")
with open(version_file, "w", encoding="utf-8") as f:
    f.write(version_info)

print(f"🚀 {APP_NAME} v{APP_VERSION} EXE oluşturuluyor...")
print("📦 PyInstaller başlatılıyor...")

PyInstaller.__main__.run([
    "hyperosunlocker_gui.py",
    "--name=HyperOSUnlocker",
    f"--specpath={os.path.join(project_dir, 'build')}",
    "--onefile",
    "--windowed",
    f"--icon={os.path.join(project_dir, 'xiaomi.ico')}",
    f"--version-file={version_file}",
    f"--add-data={os.path.join(project_dir, 'xiaomi.ico')};.",
    f"--add-data={os.path.join(project_dir, 'forum_logo.png')};.",
    "--hidden-import=core",
    "--hidden-import=fastboot_unlock",
    "--hidden-import=i18n",
    "--hidden-import=pyaes",
    "--hidden-import=requests",
    "--collect-submodules=selenium.webdriver.chrome",
    "--collect-submodules=selenium.webdriver.chromium",
    "--collect-submodules=selenium.webdriver.remote",
    "--hidden-import=selenium.webdriver.common.selenium_manager",
    "--hidden-import=selenium.webdriver.common.driver_finder",
    "--hidden-import=selenium.webdriver.common.options",
    "--hidden-import=selenium.webdriver.common.proxy",
    "--hidden-import=selenium.webdriver.common.desired_capabilities",
    "--hidden-import=selenium.webdriver.common.by",
    "--hidden-import=selenium.webdriver.common.keys",
    "--hidden-import=selenium.webdriver.common.service",
    "--hidden-import=selenium.webdriver.common.utils",
    "--hidden-import=selenium.webdriver.common.timeouts",
    "--hidden-import=selenium.webdriver.common.window",
    "--hidden-import=selenium.webdriver.common.alert",
    "--hidden-import=selenium.webdriver.common.cookie",
    "--collect-binaries=selenium",
    "--clean",
    "--noconfirm",
    "--optimize=2",
    "--noupx",  # UPX antivirüs false-positive oranını artırdığı için kapalı
    # Kullanılmayan Qt5 modüllerini hariç tut
    "--exclude-module=PyQt5.QtBluetooth",
    "--exclude-module=PyQt5.QtDBus",
    "--exclude-module=PyQt5.QtDesigner",
    "--exclude-module=PyQt5.QtHelp",
    "--exclude-module=PyQt5.QtLocation",
    "--exclude-module=PyQt5.QtMultimedia",
    "--exclude-module=PyQt5.QtMultimediaWidgets",
    "--exclude-module=PyQt5.QtNetwork",
    "--exclude-module=PyQt5.QtNfc",
    "--exclude-module=PyQt5.QtOpenGL",
    "--exclude-module=PyQt5.QtPositioning",
    "--exclude-module=PyQt5.QtPrintSupport",
    "--exclude-module=PyQt5.QtQml",
    "--exclude-module=PyQt5.QtQuick",
    "--exclude-module=PyQt5.QtQuickWidgets",
    "--exclude-module=PyQt5.QtSensors",
    "--exclude-module=PyQt5.QtSerialPort",
    "--exclude-module=PyQt5.QtSql",
    "--exclude-module=PyQt5.QtSvg",
    "--exclude-module=PyQt5.QtTest",
    "--exclude-module=PyQt5.QtWebChannel",
    "--exclude-module=PyQt5.QtWebEngine",
    "--exclude-module=PyQt5.QtWebEngineCore",
    "--exclude-module=PyQt5.QtWebEngineWidgets",
    "--exclude-module=PyQt5.QtWebSockets",
    "--exclude-module=PyQt5.QtXml",
    "--exclude-module=PyQt5.QtXmlPatterns",
    "--exclude-module=PyQt5.Qt3DAnimation",
    "--exclude-module=PyQt5.Qt3DCore",
    "--exclude-module=PyQt5.Qt3DExtras",
    "--exclude-module=PyQt5.Qt3DInput",
    "--exclude-module=PyQt5.Qt3DLogic",
    "--exclude-module=PyQt5.Qt3DRender",
    # Kullanılmayan Selenium tarayıcı sürücülerini hariç tut (Chrome korunur!)
    "--exclude-module=selenium.webdriver.firefox",
    "--exclude-module=selenium.webdriver.edge",
    "--exclude-module=selenium.webdriver.safari",
    "--exclude-module=selenium.webdriver.ie",
    # Diğer kullanılmayan ağır paketler (email modülü urllib3/selenium için KORUNUR)
    "--exclude-module=tkinter",
    "--exclude-module=matplotlib",
    "--exclude-module=pandas",
    "--exclude-module=numpy",
    "--exclude-module=PIL",
    "--exclude-module=IPython",
    "--exclude-module=pytest",
    "--exclude-module=doctest",
    "--exclude-module=pdb",
    "--exclude-module=unittest",
    "--exclude-module=test",
    "--exclude-module=curses",
    "--exclude-module=readline",
    "--exclude-module=pydoc",
    "--exclude-module=pydoc_data",
    "--log-level=WARN",
])

print("\n✅ EXE başarıyla oluşturuldu!")
print(f"📁 Konum: {os.path.join(project_dir, 'dist', 'HyperOSUnlocker.exe')}")
print("\n📝 Program Bilgileri:")
print(f"   İsim: {APP_NAME}")
print(f"   Versiyon: {APP_VERSION}")
print(f"   Telif Hakkı: {COPYRIGHT}")
