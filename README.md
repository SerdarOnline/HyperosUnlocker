<div align="center">

<h1>🔓 HyperOS Bootloader Unlocker</h1>

<p><strong>Xiaomi HyperOS cihazlar için milisaniyelik hassasiyetli izin başvurusu, 2. aşama Fastboot kilit açma ve ADB/USB sürücü yönetim aracı</strong></p>

[![Version](https://img.shields.io/badge/Version-v2.2.1-2563EB?style=for-the-badge&logo=semver&logoColor=white)](https://github.com/SerdarOnline/HyperosUnlocker/releases/tag/v2.2.1)
![Platform](https://img.shields.io/badge/Platform-Windows_10%2F11-0078D6?style=for-the-badge&logo=data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAyNCAyNCIgZmlsbD0id2hpdGUiPjxwYXRoIGQ9Ik0wIDMuNDQ5TDkuNzUgMi4xdjkuNDUxSDBtMTAuOTQ5LTkuNjAyTDI0IDB2MTEuNEgxMC45NDlNMCAxMi42aDkuNzV2OS40NTFMMCAyMC42OTlNMTAuOTQ5IDEyLjZIMjRWMjRsLTEyLjktMS44MDEiLz48L3N2Zz4%3D)
![Python](https://img.shields.io/badge/Python-3.8%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)
![License](https://img.shields.io/badge/License-Proprietary-DC2626?style=for-the-badge&logo=adguard&logoColor=white)

<br>

![PyQt5](https://img.shields.io/badge/PyQt5-GUI-41CD52?style=for-the-badge&logo=qt&logoColor=white)
![Selenium 4](https://img.shields.io/badge/Selenium_4-CDP-43B02A?style=for-the-badge&logo=selenium&logoColor=white)
![ADB & Fastboot](https://img.shields.io/badge/ADB_%26_Fastboot-Platform_Tools-3DDC84?style=for-the-badge&logo=android&logoColor=white)
![Crypto](https://img.shields.io/badge/AES--CBC_%2B_HMAC--SHA1-unlockApi-D97706?style=for-the-badge&logo=letsencrypt&logoColor=white)
![Multi-NTP](https://img.shields.io/badge/Multi--NTP-Monotonic-F38020?style=for-the-badge&logo=cloudflare&logoColor=white)
![i18n](https://img.shields.io/badge/i18n-TR_%7C_EN-7C3AED?style=for-the-badge&logo=googletranslate&logoColor=white)
![PyInstaller](https://img.shields.io/badge/PyInstaller-OneFile_EXE-1E293B?style=for-the-badge&logo=pypi&logoColor=white)

<br>

[📥 İndir (v2.2.1)](https://github.com/SerdarOnline/HyperosUnlocker/releases/tag/v2.2.1) · [🧠 Kullanılan Teknikler](#-kullanılan-teknikler-ve-mühendislik-mimarisi) · [🛠️ Kurulum](#-kurulum) · [📖 Kullanım](#-kullanım-kılavuzu) · [❓ Sorun Giderme](#-sorun-giderme) · [🌐 MiuiTürkiye Forum](https://forum.miuiturkiye.net/)

</div>

---

## 📋 Genel Bakış

**HyperOS Bootloader Unlocker**, Xiaomi HyperOS cihazlarda bootloader kilit açma sürecinin tamamını tek bir masaüstü arayüzünde birleştiren, yüksek zamanlama hassasiyetli ve modüler bir araçtır:

| Aşama / Sekme | Modül | Sorumluluk |
| :--- | :--- | :--- |
| **1. Kota Başvurusu** | `core.py` | Pekin `00:00:00` kotası için paralel çoklu NTP senkronizasyonu, monotonic bekleme, connection pre-warming, çoklu hesap profilleri ve sunucu saati sapma analizi |
| **2. Fastboot Kilit Aç** | `fastboot_unlock.py` | CDP ile `unlockApi` oturum yakalama, `AES-CBC + HMAC-SHA1` imzalı `encryptData`, `getvar` teşhisi, kod `20036` bekleme sayacı ve `fastboot stage` + `oem unlock` |
| **3. ADB & Sürücüler** | `fastboot_unlock.py` | Portable `tools/` yönetimi, HTTP Range ile Xiaomi resmi USB sürücü indirme/kurma (`pnputil` / `MiUsbDriver.exe`), Windows `Get-PnpDevice` teşhisi ve ADB kontrolü |

> 💻 Ayrıca 1. aşama izin başvurusu için hafif ve etkileşimli **CLI sürümü** (`hyperosunlocker.py`) de dahildir.

---

## 🧠 Kullanılan Teknikler ve Mühendislik Mimarisi

Proje yalnızca bir API istemcisi değil; ağ zamanlaması, kriptografi, tarayıcı otomasyonu, Windows sürücü yönetimi ve asenkron GUI mühendisliğini bir arada kullanan uçtan uca bir mimariye sahiptir.

### 1. Zaman Senkronizasyonu ve Milisaniyelik Hassasiyet
- **Paralel Çoklu NTP Benchmark:** `concurrent.futures.ThreadPoolExecutor` ve `ntplib` kullanılarak 5 farklı NTP sunucusu (`time.cloudflare.com`, `time.google.com`, `pool.ntp.org`, `ntp.aliyun.com`, `time.windows.com`) eşzamanlı sorgulanır; her sunucunun RTT değeri ölçülüp loglanır ve en düşük gecikmeli sunucu otomatik seçilir.
- **Monotonic Saat & Sabit Saat Dilimleri:** Bekleme döngüsünde Windows saat eşitleme sıçramalarından etkilenmeyen `time.monotonic()` kullanılır. Pekin (`UTC+8`) ve Türkiye (`UTC+3`) saatleri harici `pytz` bağımlılığı olmadan Python standart `datetime.timezone` ile yönetilir.
- **Feedtime & Kademeli (Staggered) Paralel Ateşleme:** İstekler `threading.Thread` ile yapılandırılabilir `feedtime_ms` kadar önce ve `staggered_delay_ms` aralıklarla ateşlenir; `threading.Event` senkronizasyonu sayesinde ilk onay alındığında kalan tüm istekler anında durdurulur.
- **Sunucu Saati Sapma Analizi:** Başvuru sonrası dönen HTTP `Date` başlıkları `email.utils.parsedate_to_datetime` ile ayrıştırılır, `sent_time + RTT/2` varış tahmini ve medyan RTT ile analiz edilerek bir sonraki gün için optimal `Feedtime (ms)` önerisi hesaplanır.

### 2. Ağ, HTTP ve API Optimizasyonu
- **Kalıcı Bağlantı Havuzu:** `urllib3.PoolManager` ile `Connection: keep-alive` ve düşük gecikme için `retries=False` yapılandırması kullanılır.
- **DNS Ön Bellekleme & Connection Pre-warming:** Hedef öncesinde `socket.getaddrinfo()` ile DNS çözümlemesi yapılır; hedeften yaklaşık 2 saniye önce `/generate_204` (`HEAD`) isteğiyle TCP/TLS el sıkışması ısıtılır.
- **Isınma Sonrası Çoklu Ping Ölçümü:** İlk TCP/TLS kurulum maliyetini dışarıda bırakmak için ısınma isteği sonrasında `time.perf_counter()` ile 5 örnek alınır ve `statistics.median()` üzerinden gerçekçi gecikme hesaplanır.
- **İstek Kimliği & Başlık Rotasyonu:** Güncel Xiaomi Community / OkHttp `User-Agent` rotasyonu, `SHA-1` tabanlı rastgele `deviceId` üretimi ve yapılandırılabilir Cookie `versionCode` / `versionName` desteği bulunur.
- **Çift Aşamalı Durum & Sessiz Onay Doğrulaması:** `bl-switch/state` ile işlem öncesi token/uygunluk (`is_pass`, `button_state`) kontrol edilir ve işlem sonrası yoğunluk anındaki sessiz onaylar yakalanır; `apply_result` (`1`/`3`/`4`), `100001`/`100003`/`100004` ve `429`/`5xx` yanıtları kontrollü yeniden deneme ile ayrıştırılır.

### 3. Kriptografi ve 2. Aşama Xiaomi `unlockApi` Protokolü
- **AES-128-CBC & PKCS7 Dolgulama:** `pyaes` üzerinden tüm istek parametreleri PKCS7 ile dolgulanıp `AES-CBC` ile şifrelenir; sunucudan dönen Base64 şifreli yanıtlar çözülerek PKCS7 dolgu bütünlüğü doğrulanır.
- **Çift Katmanlı İstek İmzalama:** Her `unlockApi` isteğinde önce `HMAC-SHA1` + `AES-CBC` ile `sign`, ardından tüm parametreler ve `ssecurity` üzerinden `SHA-1` tabanlı `signature` üretilir.
- **Oturum Değişimi, Bölge Algılama & Taze Nonce:** `passToken` + `userId` ile `serviceLogin?sid=unlockApi` bileti ve `clientSign` doğrulaması üzerinden `serviceToken` alınır; hesap bölgesi (`Singapore`, `Europe`, `Russia`, `India`, `China`) otomatik tespit edilir ve her kritik çağrıda `10005` hatasını önlemek için taze `/api/v2/nonce` istenir.
- **Güvenli Çift Aşamalı Kilit Açma:** `/api/v2/unlock/device/clear` ile veri silme uyarısı kullanıcıya onaylatıldıktan sonra `/api/v3/ahaUnlock` üzerinden hex `encryptData` alınır; `tempfile.mkstemp()` ile geçici dosyaya yazılıp `fastboot stage` + `fastboot oem unlock` çalıştırılır ve dosya `finally` bloğunda otomatik silinir.

### 4. Tarayıcı Otomasyonu ve Oturum Yakalama
- **Selenium 4 Dahili Selenium Manager:** Harici `webdriver-manager` gerektirmeden sistemdeki Chrome sürümüyle uyumlu ChromeDriver otomatik yönetilir.
- **Chrome DevTools Protocol (CDP):** `Network.getAllCookies` komutuyla standart `driver.get_cookies()` kapsamı dışında kalabilen `HttpOnly` ve alt alan adı çerezleri (`passToken`, `userId`, `deviceId`) eksiksiz yakalanır.
- **Anında Kapatma Algılama:** Tarayıcı penceresi kullanıcı tarafından kapatıldığında işlem takılmadan sonlandırılır ve arka plandaki driver süreçleri temizlenir.

### 5. Sistem, USB, ADB, Fastboot ve Sürücü Mühendisliği
- **HTTP Range (`206 Partial Content`) Akışlı Uzaktan ZIP Okuma:** `_RemoteSeekableFile` + `zipfile.ZipFile` mimarisiyle Xiaomi'nin büyük resmi arşivinin tamamı indirilmeden yalnızca imzalı Windows sürücü dosyaları (`driver/win10/android_winusb.inf`, `.cat`, `MiUsbDriver.exe` — ~3–5 MB) seçici olarak çekilir; hedef yol kontrolü ile Path Traversal koruması uygulanır.
- **Windows `pnputil.exe` & UAC Yetki Yükseltme:** `ctypes.windll.shell32.IsUserAnAdmin()` ile yetki durumu tespit edilir; yönetici değilse `ShellExecuteW("runas")` üzerinden UAC onayıyla sürücü kurulumu veya resmi `MiUsbDriver.exe` başlatılır.
- **Windows PnP Sürücü Teşhisi:** PowerShell `Get-PnpDevice` sorgusu ile `VID_2717` (Xiaomi), `VID_18D1` (Google), `VID_05C6` (Qualcomm) ve `Android`/`ADB`/`Fastboot`/`Kedacom` aygıtlarının durumu taranıp sarı ünlemli sürücü sorunları raporlanır.
- **Çok Satırlı Fastboot Token Birleştirme & `getvar` Teşhisi:** `subprocess.Popen` (`CREATE_NO_WINDOW`) akışı üzerinden `< waiting for any device >` erken algılaması yapılır; MediaTek dahil çok satırlı `token` çıktıları birleştirilir ve `product`, `unlocked`, `current-slot`, `slot-count`, `anti` (ARB), `secure`, `version-bootloader`, `serialno` değişkenleri okunur.
- **Hafif USB Hotplug İzleme & ADB Yönetimi:** Yerelde kurulu araçlarla indirme tetiklemeden hızlı USB durum yoklaması yapılır; ADB tarafında `devices -l`, `getprop`, tek tıkla Fastboot/Recovery/Normal yeniden başlatma ve `kill-server` / `start-server` işlemleri desteklenir.

### 6. Arayüz, Güvenlik, Yerelleştirme ve Paketleme
- **Asenkron PyQt5 Mimarisi:** Tüm ağ, NTP, Selenium, Fastboot, ADB, sürücü ve güncelleme işlemleri ayrı `QThread` işçilerinde Signals/Slots ile yürütülerek arayüzün donması önlenir; System Tray ve sesli bildirimler entegredir.
- **Thread-Safe Loglama & Hassas Veri Maskeleme:** `SessionLogger` (`threading.Lock`) ile eşzamanlı güvenli dosya yazımı, `html.escape` ile HTML/XSS güvenliği ve Regex + aktif sır listesi tabanlı `mask_sensitive_text()` (`***GİZLENDİ***`) ile güvenli paylaşım sağlanır.
- **Canlı i18n, Profiller, Bekleme Takibi & Güncelleme Denetimi:** `i18n.py` ile yeniden başlatmadan TR/EN geçiş, `settings.json` içinde çoklu hesap profilleri, UTC ISO zaman damgalı kod `20036` 72/168 saat geri sayımı ve GitHub Releases API (`releases/latest`) üzerinden sürüm karşılaştırması yapılır.
- **Optimize Tek Dosya EXE Paketleme:** PyInstaller `--onefile --windowed --optimize=2 --noupx` bayrakları, `sys._MEIPASS` gömülü kaynak yönetimi, kullanılmayan Qt/Selenium/std modüllerinin dışlanması ve Windows `VSVersionInfo` enjeksiyonu kullanılır.

---

## ✨ Öne Çıkan Özellikler

- 🖥️ **Modern Karanlık PyQt5 Arayüz & Canlı TR / EN:** Üst barda canlı `⏳ 00:00'A` geri sayımı, Pekin (`UTC+8`) / Türkiye (`UTC+3`) saatleri, manuel NTP yenileme, otomatik USB Hotplug rozeti (`🟢 ADB` / `🟠 Fastboot` / `🟡 ADB Yetkisiz` / `⚪ USB Yok`) ve anlık dil değiştirici
- ⏰ **Milisaniyelik NTP & Sapma Analizi:** 5 sunucuda paralel ölçüm, monotonic saatle sıfır kayma, 5 örnekle medyan ping testi ve ertesi gün için tek tıkla `Feedtime (ms)` önerisi
- 👤 **Çoklu Hesap Profilleri:** Birden fazla hesabın Token, User ID ve Fastboot oturum/bölge bilgilerini isimlendirip `settings.json` üzerinden yönetme
- 🔓 **Entegre 2. Aşama Fastboot Kilit Açma:** `unlockApi` oturumu, cihaz/ARB teşhisi (`getvar`), Türkçe hata kodları (`10013`–`30002`), kod `20036` 72/168 saat canlı geri sayım bandı ve Fastboot Reboot
- 🛠️ **Portable `tools/` & Resmi USB Sürücü:** Otomatik Google `platform-tools`, HTTP Range ile Xiaomi resmi USB Driver kurulumu, `MiUsbDriver.exe` kısayolu, `Get-PnpDevice` sürücü teşhisi ve ADB yeniden başlatma kontrolleri
- 🔔 **Bildirimler & Güvenli Günlük:** 5 dakika kala ve onay/kilit açma anında sesli + System Tray bildirimi, **`📋 Güvenli Kopyala`** ile maskeli log paylaşımı ve **`📂 Loglar`** kısayolu
- 🔄 **Otomatik Güncelleme Kontrolü:** Alt bardan veya Gelişmiş Ayarlar'dan GitHub Releases API sürüm kontrolü

---

## 🛠️ Kurulum

### 📥 Windows Kullanıcıları (Önerilen)

1. [**Releases sayfasından `HyperOSUnlocker.exe` (v2.2.1)**](https://github.com/SerdarOnline/HyperosUnlocker/releases/tag/v2.2.1) dosyasını indirin.
2. Dosyayı çift tıklayarak çalıştırın (kurulum gerektirmez).
3. Windows Defender uyarısı çıkarsa: **"Daha fazla bilgi" → "Yine de çalıştır"**.

### 🐍 Kaynak Koddan Çalıştırma

```bash
pip install -r requirements.txt

# GUI sürümü (önerilen)
python hyperosunlocker_gui.py

# CLI sürümü (1. aşama)
python hyperosunlocker.py

# İsteğe bağlı: Tek dosya EXE derleme
pip install pyinstaller>=6.10.0
python build_exe.py
```

### 📦 Bağımlılıklar (`requirements.txt`)

| Paket | Sürüm | Kullanım Amacı |
| :--- | :--- | :--- |
| `PyQt5` | `>=5.15.11,<6.0` | Masaüstü grafiksel arayüz ve `QThread` işçileri |
| `selenium` | `>=4.25.0,<5.0` | Otomatik token/CDP oturum yakalama ve dahili Selenium Manager |
| `urllib3` | `>=2.3.0,<3.0` | Kalıcı ve düşük gecikmeli HTTP bağlantı havuzu |
| `ntplib` | `>=0.4.0,<1.0` | Paralel çoklu NTP zaman senkronizasyonu |
| `requests` | `>=2.31.0,<3.0` | 2. Aşama `unlockApi` iletişimi ve HTTP Range ZIP indirme |
| `pyaes` | `>=1.6.1,<2.0` | `unlockApi` `AES-128-CBC` şifreleme/çözme |

> ℹ️ `pytz` ve `webdriver-manager` bağımlılıkları v2.0.0 ile kaldırılmıştır; saat dilimleri Python standart kütüphanesiyle, ChromeDriver ise Selenium 4 Selenium Manager ile yönetilir.

---

## 📖 Kullanım Kılavuzu

### 🖥️ GUI Sürümü

> 💡 **Üst Bar & Alt Bar:** Üst barda canlı **⏳ 00:00'A** geri sayımı, NTP senkronlu **Pekin (UTC+8)** / **Türkiye (UTC+3)** saatleri, manuel **🔄** NTP yenileme, otomatik **USB Hotplug rozeti** ve canlı **TR / EN** dil butonu; alt barda ise **🔄 Güncelleme** kontrolü bulunur.

#### Sekme 1 — Kota Başvurusu
1. **Token Al & Profil Yönet:** **"🔑 Otomatik Token ve User ID Al"** ile Chrome üzerinden Xiaomi Community hesabınıza giriş yapın. Birden fazla hesap için **`Profil:`** alanından **"➕ Kaydet"** / **"🗑️ Sil"** ile profil yönetebilir, **"🔍 Durum Kontrol Et"** ile uygunluğu anında doğrulayabilirsiniz.
2. **Zamanlama Ayarları:** **"⚡ Otomatik Optimizasyon (Ping Testi)"** ile 5 örnekle medyan ping ölçüp optimal `Feedtime (ms)` ve thread aralığını otomatik uygulayın (önerilen thread: `10–20`, feedtime: `300–500ms`).
3. **Başlat & İzle:** Saat `23:59:00` civarında **"🚀 Başlat"** butonuna basın. Program DNS ön bellekleme, ön durum kontrolü, çoklu NTP senkronizasyonu, monotonic bekleme (5 dk kala sesli/tray uyarı), ateşleme ve sessiz onay doğrulamasını otomatik yürütür.
4. **Sapma Analizi & Test:** İstekler sonrası önerilen `Feedtime (ms)` değerini **"⚡ Öneriyi Uygula"** ile tek tıkla kaydedebilir, zaman beklemeden denemek için **"🧪 Test Et"** butonunu kullanabilirsiniz.

#### Sekme 2 — Fastboot Kilit Aç
1. **Mi Hesabı Oturumu:** **"🔑 Mi Hesabı ile Giriş Yap (Tarayıcı)"** ile giriş yapın; `passToken`, `userId` ve sunucu bölgesi otomatik algılanır. İsteğe bağlı olarak **"💾 Fastboot oturumunu kaydet (settings.json)"** işaretlenebilir.
2. **Fastboot Kurulumu & Teşhis:** Telefonu Fastboot modunda bağlayın. Gerekirse **"📦 Fastboot İndir / Kontrol"** ile `platform-tools` indirilir; **"📱 Fastboot Cihazı Tara"** ile kod adı, kilit durumu ve `deviceToken`, **"🔎 Teşhis (getvar)"** ile ayrıntılı cihaz/ARB değişkenleri okunur.
3. **Kilit Açma & Bekleme Takibi:** **"🔓 Bootloader Kilidini Aç"** butonuna basın; veri silme uyarısını onayladıktan sonra `encryptData` indirilir ve `fastboot stage` + `fastboot oem unlock` çalıştırılır. Sunucu kod **`20036`** döndürürse kalan 72 / 168 saat canlı geri sayım bandında takip edilir. Gerekirse **"🔄 Fastboot Reboot"** ile cihaz yeniden başlatılır.

#### Sekme 3 — ADB & Sürücüler
- **Portable `tools/` Yönetimi:** `platform-tools` (`tools/platform-tools/`) ve Xiaomi Resmi USB Driver (`tools/xiaomi_driver/`) EXE/script yanında saklanır.
- **USB Sürücü Kurulumu & Teşhis:** **"🔌 Xiaomi USB Driver Kur"** resmi arşivden HTTP Range ile yalnızca sürücü dosyalarını (~3–5 MB) indirip `pnputil.exe` (UAC) ile kurar; isterseniz **"🚀 MiUsbDriver.exe"** ile grafik kurucuyu açabilirsiniz. **"🩺 Sürücü Teşhisi"** Windows `Get-PnpDevice` üzerinden sürücü hatalarını raporlar; **"📂 tools Klasörü"** ve **"🖥️ Aygıt Yöneticisi"** kısayolları hazırdır.
- **ADB İşlemleri:** USB Hata Ayıklama açıkken cihaz bilgilerini tarama, tek tıkla **Fastboot / Recovery / Normal** yeniden başlatma ve **ADB Sunucuyu Yenile** (`kill-server` + `start-server`).

### 💻 CLI Sürümü

```bash
python hyperosunlocker.py
```

1. 🚀 Zamanlanmış Başvuru Başlat (Pekin 00:00)
2. 🔍 Hesap / Token Durumunu Kontrol Et
3. ⚡ Ping Testi ve Otomatik Optimizasyon
4. 🧪 Test Modu (Beklemeden İstek Gönder)
5. 🚪 Çıkış

> 💡 `HYPEROS_TOKEN` ve `HYPEROS_USER_ID` ortam değişkenleri veya `settings.json` dosyası doğrudan okunabilir.

---

## 📁 Log Sistemi

Program çalıştığında EXE/script yanında otomatik olarak `logs/` klasörü oluşturulur (`hyperosunlocker_YYYYMMDD_HHMMSS.log` / `hyperosunlocker_cli_YYYYMMDD_HHMMSS.log`).

```log
============================================================
HyperOS Bootloader Unlocker v2.2.1 - Log Dosyası
Başlangıç: 2026-12-31 14:30:55
Copyright © 2026 SerdarOnline
============================================================

[2026-12-31 14:30:55] [SUCCESS] 🚀 Program başlatıldı - HyperOS Bootloader Unlocker v2.2.1
[2026-12-17 14:30:55] [INFO] [NTP] time.cloudflare.com 54.45ms
[2026-12-17 14:30:55] [INFO] [NTP] pool.ntp.org 26.65ms
[2026-12-17 14:30:55] [SUCCESS] ✅ En hızlı NTP: pool.ntp.org (26.65ms) | Pekin: 19:30:55 | Türkiye: 14:30:55
...
[2026-12-17 23:59:59] [SUCCESS] 🎉 BAŞARILI! Kilit açma izni alındı!
```

### 🔒 Güvenli Log Paylaşımı (`📋 Güvenli Kopyala`)
Forum veya destek konularında günlük paylaşırken **"📋 Güvenli Kopyala"** butonunu kullanın; `new_bbs_serviceToken`, `passToken`, `serviceToken`, `popRunToken`, `ssecurity`, `userId` ve oturumdaki aktif hassas değerler otomatik olarak `***GİZLENDİ***` ifadesiyle maskelenir. Ham loglara **"📂 Loglar"** ile erişebilirsiniz.

---

## 🔧 Gelişmiş Ayarlar

**"🔧 Gelişmiş Ayarlar..."** penceresindeki yapılandırma seçenekleri:

| Ayar | Varsayılan | Açıklama |
| :--- | :---: | :--- |
| **Hata Yeniden Deneme** | `2` | `429`/`5xx` veya ağ hatasında thread başına maksimum yeniden deneme (`0–5`) |
| **Thread Aralığı** | `5 ms` | Ardışık thread başlatmaları arasındaki gecikme (`0–50 ms`) |
| **İstek Timeout** | `2 sn` | HTTP istekleri için maksimum bekleme süresi (`1–10 sn`) |
| **Uygulama Sürümü (Cookie)** | `500411` / `5.4.11` | Başlıklarda gönderilen `versionCode` ve `versionName` değerleri |
| **DNS Ön Belleğe Alma** | `Aktif` | `sgp-api.buy.mi.com` için işlem öncesi DNS çözümlemesi ve ilk bağlantı |
| **İşlem Öncesi Durum Kontrolü** | `Aktif` | Beklemeye geçmeden token geçerliliği ve uygunluk kontrolü |
| **İşlem Sonrası Sessiz Onay** | `Aktif` | İstekler sonrası `bl-switch/state` ile gizli onay doğrulaması |
| **Sesli Bildirim** | `Aktif` | Onay/kilit açma anında ve Pekin `00:00:00`'a 5 dk kala sesli uyarı |
| **GitHub Güncelleme Deposu** | — | Sürüm kontrolü için depo yolu (`sahip/depo`, ör. `SerdarOnline/HyperosUnlocker`) |

---

## 📂 Proje Yapısı

```text
HyperosUnlocker/
├── core.py                 # Ortak çekirdek (API, NTP, profiller, sapma analizi, log maskeleme, GitHub güncelleme)
├── fastboot_unlock.py      # 2. Aşama unlockApi/Fastboot, HTTP Range sürücü indirme, ADB & PnP teşhis
├── i18n.py                 # Canlı Türkçe / İngilizce (TR / EN) yerelleştirme sözlüğü
├── hyperosunlocker_gui.py  # 3 sekmeli PyQt5 grafiksel arayüz
├── hyperosunlocker.py      # 1. Aşama etkileşimli CLI sürümü
├── build_exe.py            # PyInstaller tek dosya EXE derleme betiği
├── HyperOSUnlocker.spec    # PyInstaller yapılandırma dosyası
└── requirements.txt        # Python bağımlılıkları
```

---

## ❓ Sorun Giderme

| Sorun | Çözüm |
| :--- | :--- |
| **Token geçersiz / oturum dolmuş (`100001` / `100003`)** | **"🔑 Otomatik Token ve User ID Al"** ile yeniden giriş yapın ve **"🔍 Durum Kontrol Et"** ile doğrulayın. |
| **NTP zaman senkronizasyon hatası** | İnternet bağlantınızı ve firewall/antivirüs üzerinde `123/UDP` portunun açık olduğunu kontrol edin. |
| **Kota dolmuş (`100004` / `apply_result=3`)** | Ping testiyle `Feedtime` ve thread aralığını optimize edin; ertesi gün sapma analizi önerisini uygulayın. |
| **Chrome / `Session Not Created` hatası** | Chrome'u güncelleyin (`chrome://settings/help`), açık pencereleri kapatın ve `pip install --upgrade selenium` çalıştırın. |
| **Fastboot / ADB cihazı görünmüyor** | Sekme 3'te **"🩺 Sürücü Teşhisi"** çalıştırın; **"🔌 Xiaomi USB Driver Kur"** veya **"🚀 MiUsbDriver.exe"** ile resmi sürücüyü kurup USB 2.0 portu deneyin. |
| **Kod `20036` — Zorunlu bekleme süresi** | 72/168 saatlik süreyi Sekme 2'deki canlı banttan takip edin; telefonda **tekrar "Hesap ve cihaz ekle" yapmayın** (süre sıfırlanabilir). |
| **Kod `20031` / `30002` — Hesap bağlı değil veya izin yok** | Önce Sekme 1'den izin alın; telefonda *Geliştirici Seçenekleri → Mi Kilit Açma Durumu → Hesap ve cihaz ekle* adımını mobil veriyle tamamlayın. |
| **Destek için log paylaşma** | Hassas bilgilerin sızmaması için **"📋 Güvenli Kopyala"** ile maskeli logu kopyalayın. |
| **Windows Defender uyarısı** | **"Daha fazla bilgi" → "Yine de çalıştır"** seçin; tüm kaynak kod açık ve incelenebilir durumdadır. |

---

## 🔄 Değişiklik Günlüğü

### `v2.2.1` — *31 Aralık 2026* ⭐ Güncel
- 🐛 **EXE Tarayıcı Girişi Hatası Düzeltildi (`No module named 'selenium.webdriver.chrome.options'`):** Selenium 4'ün lazy (`__getattr__`) modül yükleme yapısı nedeniyle PyInstaller paketinde eksik kalan Chrome/Chromium/Remote alt modülleri statik import (`ChromeOptions`, `ChromeWebDriver`) ve `--collect-submodules`/`--hidden-import` ile eksiksiz paketlendi (`13 → 86` Selenium modülü + `selenium-manager.exe`).
- 🛠️ **Temiz Build Yapılandırması:** `build_exe.py` geçici `.spec` çıktısını `build/` dizinine yönlendirir (`--specpath=build`) ve mutlak `--add-data` yolları kullanır; `HyperOSUnlocker.spec` yerel yollarla bozulmadan korunur.

### `v2.2.0` — *17 Aralık 2026*
- 📊 **Sunucu Saati Sapma Analizi & Otomatik Feedtime Önerisi** (HTTP `Date` + medyan RTT analizi ve tek tıkla uygulama)
- ⏳ **Canlı Geri Sayım Sayacı & Ses/Tray Bildirimleri** (Pekin `00:00:00`'a geri sayım, 5 dk kala ve onay/kilit açma uyarısı)
- 👤 **Çoklu Hesap Profilleri (`settings.json`)** (isimlendirerek kaydetme, tek tıkla geçiş, silme)
- ⏱️ **72 / 168 Saat Bekleme Takibi (Kod `20036`)** (Sekme 2'de canlı geri sayım bandı)
- 🔌 **Otomatik USB Hotplug Rozeti** (`🟢 ADB` / `🟠 Fastboot` / `🟡 ADB Yetkisiz` / `⚪ USB Yok`)
- 🩺 **Tek Tıkla Cihaz & Windows Sürücü Teşhisi** (Fastboot `getvar` özeti ve Windows `Get-PnpDevice` denetimi)
- 📋 **Token Maskeli Güvenli Log Paylaşımı** (`📋 Güvenli Kopyala` + `📂 Loglar` kısayolu)
- 🔄 **GitHub Otomatik Güncelleme Kontrolü** ve 🌐 **Canlı Türkçe / İngilizce (TR / EN) Dil Seçeneği** (`i18n.py`)

### `v2.1.0` — *17 Aralık 2026*
- 🔓 **Sekme 2 — Fastboot Kilit Aç (`fastboot_unlock.py`):** `MiForge/MiUnlockTool` (Apache 2.0) protokolü entegre edildi (+ Fastboot Reboot)
- 🛠️ **Sekme 3 — ADB Modu & Xiaomi Resmi USB Driver:** HTTP Range ile yalnızca sürücü dosyalarını (~3–5 MB) indirip `pnputil` veya `MiUsbDriver.exe` ile kurma, ADB tarama/yeniden başlatma/sunucu yenileme
- 📁 **Portable `tools/` Klasörü:** `platform-tools` ve `tools/xiaomi_driver/` EXE/script yanında saklama
- 🔑 **CDP ile `unlockApi` Oturumu**, 🔐 **Güvenli Çift Aşamalı Kilit Açma** (`check_device_clear` + `encryptData`) ve 📖 **Türkçe Hata Kodları** (`10013`–`30002`)

### `v2.0.0` — *17 Aralık 2026*
- 🧩 Ortak `core.py` çekirdek mimarisi, 🔍 `bl-switch/state` ön kontrolü ve 🔎 sessiz onay doğrulaması
- 🖥️ Kompakt üst başlıkta canlı NTP senkronlu **Pekin / Türkiye** saatleri + manuel **🔄** yenileme
- ⏰ Paralel çoklu NTP ölçümü + `time.monotonic()` desteği, ⚡ arka plan 5 örnekli medyan ping testi
- 💾 Kalıcı `settings.json`, 🌐 Selenium 4 dahili Selenium Manager (`webdriver-manager` ve `pytz` kaldırıldı)
- 🐛 Kritik GUI/CLI hata düzeltmeleri, thread-safe HTML-güvenli loglama ve PyInstaller EXE paketleme düzeltmeleri

<details>
<summary><strong>Önceki Sürümler (v1.0.0 – v1.2.0)</strong></summary>

#### `v1.2.0` — *13 Şubat 2026* (cloude33 bildirisi için teşekkürler)
- EXE yanında `logs/` konumu optimizasyonu ve `sys.frozen` akıllı path tespiti
- ChromeDriver yönetimi ve hata raporlama iyileştirmeleri, `cache_valid_range` uyumluluk düzeltmesi

#### `v1.1.0` — *10 Şubat 2026*
- Kalıcı log sistemi, oturum yaşam döngüsü takibi ve HTML etiket temizliği
- CLI sürümünde log desteği ve ChromeDriver otomatik güncelleme / bot koruması iyileştirmesi

#### `v1.0.0` — *9 Şubat 2026*
- PyQt5 GUI, Selenium otomatik token alma, ping bazlı optimizasyon, gelişmiş ayarlar, splash screen ve System Tray desteği

</details>

---

## 🔱 Kaynak ve Teşekkür

Bu proje, **[pwnj/auto-hyperos-unlocker](https://github.com/pwnj/auto-hyperos-unlocker)** ve **[MiForge/MiUnlockTool](https://github.com/MiForge/MiUnlockTool)** (`offici5l`, Apache 2.0) projelerinden esinlenilerek geliştirilmiştir. Orijinal API keşifleri ve Fastboot `encryptData` protokolü için **pwnj** ve **offici5l**'e teşekkürlerimi sunarım.

**MiuiTürkiye Community** için **SerdarOnline** tarafından geliştirilmiş ve genişletilmiştir.

---

## ⚠️ Feragatname

Bu araç tamamen **eğitim amaçlı** ve Xiaomi'nin resmi başvuru/kilit açma sürecini kolaylaştırmak için geliştirilmiştir.
- Hesabınızın Xiaomi başvuru kriterlerini karşılaması gerekir (30 günlük hesap, topluluk puanı vb.).
- Kullanımdan doğabilecek veri kaybı, garanti kaybı veya cihaz sorunlarından geliştirici sorumlu tutulamaz.

---

## 📄 Lisans

**Copyright © 2026 SerdarOnline. Tüm hakları saklıdır.**

- ✅ Kişisel kullanım için ücretsiz
- ✅ Kaynak kod incelenebilir
- ❌ Ticari kullanım, yetkisiz değişiklik/dağıtım ve yazar bilgisinin silinmesi yasaktır

---

## 👨‍💻 Geliştirici

**SerdarOnline** — MiuiTürkiye Forum Üyesi  
🌐 [MiuiTürkiye Forum](https://forum.miuiturkiye.net/) · 👤 [SerdarOnline Profili](https://forum.miuiturkiye.net/uyeler/serdaronline.99036/) · 💬 Forum üzerinden özel mesaj

<div align="center">

---

[![MiuiTürkiye](https://img.shields.io/badge/MiuiTürkiye-Forum-FF6600?style=for-the-badge&logo=xiaomi&logoColor=white)](https://forum.miuiturkiye.net/)
[![SerdarOnline](https://img.shields.io/badge/Developer-SerdarOnline-2563EB?style=for-the-badge&logo=github&logoColor=white)](https://forum.miuiturkiye.net/uyeler/serdaronline.99036/)
[![Original](https://img.shields.io/badge/Inspired_by-pwnj_%26_offici5l-16A34A?style=for-the-badge&logo=git&logoColor=white)](https://github.com/pwnj/auto-hyperos-unlocker)

</div>
