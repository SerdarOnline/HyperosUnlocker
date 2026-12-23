# 🔓 HyperOS Bootloader Unlocker v2.2.0 (All-in-One GUI & CLI Edition)

<div align="center">

![Version](https://img.shields.io/badge/version-2.2.0-blue.svg)
![License](https://img.shields.io/badge/license-Proprietary-red.svg)
![Platform](https://img.shields.io/badge/platform-Windows-lightgrey.svg)
![Python](https://img.shields.io/badge/python-3.8+-green.svg)

**Xiaomi HyperOS cihazlar için milisaniyelik hassasiyete sahip profesyonel bootloader kilit açma aracı**

[MiuiTürkiye Forum](https://forum.miuiturkiye.net/) | [SerdarOnline](https://forum.miuiturkiye.net/uyeler/serdaronline.99036/)

</div>

---

## 🔱 Kaynak ve Teşekkür

Bu proje, **[pwnj/auto-hyperos-unlocker](https://github.com/pwnj/auto-hyperos-unlocker)** ve **[MiForge/MiUnlockTool](https://github.com/MiForge/MiUnlockTool)** (`offici5l`, Apache 2.0) projelerinden esinlenilerek geliştirilmiştir. Orijinal API keşifleri ve Fastboot `encryptData` protokolü için **pwnj** ve **offici5l**'e teşekkürlerimi sunarım.

**Forked & Enhanced by SerdarOnline (All-in-One Edition):** Hem **1. Aşama (Xiaomi Community İzin / Kota Başvurusu)** hem de **2. Aşama (Fastboot Bootloader Kilit Açma)** süreçlerini tek bir profesyonel **PyQt5 GUI** altında birleştirir.

**MiuiTürkiye Community Edition** - Türk Xiaomi topluluğu için optimize edilmiş.

---

## ✨ Öne Çıkan Özellikler

### 🖥️ **Modern Arayüz & Çoklu Dil (TR / EN)**
* **PyQt5 GUI:** Kullanımı kolay, profesyonel karanlık tema
* **Kompakt Üst Başlık & Canlı Saatler:** Daraltılmış başlık barının sağında canlı **⏳ 00:00'A** geri sayım sayacı, NTP senkronlu **🇨🇳 Pekin (UTC+8)** ve **🇹🇷 Türkiye (UTC+3)** saatleri, manuel **🔄** NTP yenileme butonu, canlı **TR / EN** dil seçici (`i18n.py`) ve otomatik **USB Hotplug rozeti** (`🟢 ADB` / `🟠 Fastboot` / `🟡 ADB Yetkisiz` / `⚪ USB Yok`)
* **Canlı Log & Güvenli Paylaşım:** Renkli, HTML-güvenli işlem günlüğü; **"📋 Güvenli Kopyala"** ile token/çerez/ID değerleri maskelenerek panoya kopyalanır ve **"📂 Loglar"** ile `logs/` klasörüne hızlı erişim sağlanır
* 📁 **Thread-Safe Kalıcı Log Sistemi:** Tüm işlemler EXE/script yanında `logs/` klasörüne kaydedilir
* **System Tray & Sesli Bildirimler:** Arka planda çalışma desteği, Pekin 00:00'a 5 dakika kala ve onay/kilit açma anında masaüstü + sesli bildirim
* **GitHub Otomatik Güncelleme Kontrolü:** Alt bardaki **"🔄 Güncelleme"** butonuyla GitHub Releases API üzerinden yeni sürüm kontrolü
* **Splash Screen:** MiuiTürkiye forum logosu ile profesyonel açılış

### 🕒 **Milisaniyelik Hassasiyet & Sapma Analizi**
* **Paralel Çoklu NTP Hız Ölçümü:** `time.cloudflare.com`, `time.google.com`, `pool.ntp.org`, `ntp.aliyun.com` ve `time.windows.com` sunucularının tamamını eşzamanlı ölçer, her birinin gecikmesini (`[NTP] time.cloudflare.com 54.45ms`) loglar ve en düşük gecikmeli sunucuyu otomatik seçer
* **Açılışta Otomatik Saat Eşitleme:** Program açılır açılmaz en hızlı NTP sunucusuna göre Pekin ve Türkiye saatlerini senkronize eder
* **Monotonic Saat Desteği:** Bekleme döngüsünde Windows saat senkronizasyonu sıçramalarından etkilenmez
* **Feed Time Kontrolü:** İnternet hızınıza göre optimize edilebilir (varsayılan: 450ms)
* **Çoklu Ping Ölçümü:** Isınma isteği sonrası 5 örnekle gerçekçi medyan ping hesabı
* **Sunucu Saati Sapma Analizi & Otomatik Feedtime Önerisi:** İstekler sonrası HTTP `Date` başlıklarını ve medyan RTT değerini analiz ederek ertesi gün için en uygun `Feedtime (ms)` önerisini hesaplar ve **"⚡ Öneriyi Uygula"** ile tek tıkla uygular

### 🔍 **Hesap / Token Durum Kontrolü & Sessiz Onay Doğrulaması**
* **Ön Kontrol (`bl-switch/state`):** Beklemeye geçmeden önce token geçerliliği, `is_pass` ve `button_state` durumunu doğrular
* **Sessiz Onay Doğrulaması:** Başvuru sonrası yoğunluk nedeniyle kota uyarısı dönse bile arka planda tanımlanan onayları otomatik tespit eder
* **Detaylı Yanıt Ayrıştırma:** `apply_result` (`1`, `3`, `4`), `100001`/`100003`/`100004` ve `deadline_format` bilgilerini anlaşılır şekilde raporlar

### 🌍 **Global API & Bağlantı Optimizasyonu**
* **Singapur Global API (`sgp-api.buy.mi.com`):** Doğrulanmış aktif endpoint ✅
* **DNS Ön Bellekleme:** İstek öncesi DNS çözümlemesi ve bağlantı hazırlığı
* **Connection Pre-warming:** Hedef saatten 2 saniye önce TCP/SSL bağlantısını önceden ısıtma
* **Yapılandırılabilir App Sürümü:** Gelişmiş ayarlardan Cookie `versionCode` / `versionName` özelleştirilebilir

### 🔑 **Otomatik Token Sistemi, Çoklu Profiller & Kalıcı Ayarlar**
* **Selenium 4 Dahili Selenium Manager:** Harici driver yöneticisine gerek kalmadan Chrome sürümüne uygun ChromeDriver'ı otomatik yönetir
* **Anında Kapatma Algılama:** Tarayıcı penceresi kapatıldığında takılmadan işlemi sonlandırır
* **Çoklu Hesap Profilleri (`settings.json`):** Birden fazla Xiaomi hesabının Token, User ID ve Fastboot oturum/bölge bilgilerini isimlendirerek kaydetme, tek tıkla profil değiştirme ve silme
* **Kalıcı Ayarlar (`settings.json`):** Thread sayısı, feedtime, gelişmiş ayarlar, dil seçimi, sesli bildirim tercihi ve isteğe bağlı kimlik/oturum kaydı

### 💻 **All-in-One (3 Sekmeli) Yapı & Ortak Çekirdek**
* **Ortak Çekirdek (`core.py`, `fastboot_unlock.py`, `i18n.py`):** Zamanlama/API, 2. aşama Fastboot/ADB/USB sürücü ve TR/EN yerelleştirme modülleri temiz şekilde ayrılmıştır
* **Sekme 1 — Kota Başvurusu (`core.py`):** Pekin 00:00 kotasını yakalamak için çoklu NTP, pre-warming, paralel API başvurusu, çoklu hesap profilleri ve sunucu saati sapma analizi
* **Sekme 2 — Fastboot Kilit Aç (`fastboot_unlock.py`):** İzin alındıktan ve bekleme süresi dolduktan sonra `unlockApi` oturumu açma, cihaz/token tarama, **🔎 Teşhis (`getvar`)** (`product`, `unlocked`, `current-slot`, `slot-count`, `anti` ARB, `secure`, `version-bootloader`, `serialno`), **⏱️ 72 / 168 Saat Bekleme Takibi (Kod `20036`)** canlı geri sayım bandı, `encryptData` imzalama, `fastboot stage` + `fastboot oem unlock` ve Fastboot Reboot
* **Sekme 3 — ADB & Sürücüler (`tools/`):** Portable `tools/` klasörü altına otomatik **ADB + Fastboot (`platform-tools`)** ve **Xiaomi Resmi USB Driver (`tools/xiaomi_driver/`, imzalı `driver/win10/android_winusb.inf` + `MiUsbDriver.exe`)** indirme/kurma; **🩺 Sürücü Teşhisi** (Windows `Get-PnpDevice` ile Android/Xiaomi/Fastboot/ADB sürücü ve sarı ünlem kontrolü), ADB cihaz tarama, tek tıkla Fastboot/Recovery/Normal yeniden başlatma ve ADB sunucu yenileme
* **GUI Version:** 3 sekmeli grafiksel arayüz (önerilen)
* **CLI Version:** Etkileşimli 5 seçenekli menü ile 1. aşama komut satırı sürümü

---

## 📖 İçindekiler

- [Kurulum](#-kurulum)
- [Kullanım](#-kullanım-kılavuzu)
- [Log Sistemi](#-log-sistemi)
- [Gelişmiş Ayarlar](#-gelişmiş-ayarlar)
- [Proje Yapısı](#-proje-yapısı)
- [Sorun Giderme](#-sorun-giderme)
- [Değişiklik Günlüğü](#-değişiklik-günlüğü)
- [Lisans](#-lisans)

---

## 🛠️ Kurulum

### 📥 Windows Kullanıcıları (Önerilen)

**EXE ile Kullanım (Kurulum Gerektirmez):**
1. Release sayfasından `HyperOSUnlocker.exe` dosyasını indirin
2. Dosyayı çift tıklayarak çalıştırın
3. Windows Defender uyarısı gelirse: "Daha fazla bilgi" → "Yine de çalıştır"

> 💡 EXE dosyası PyInstaller ile paketlenmiştir. Kaynak kod tamamen açık ve incelenebilir.

### 🐍 Python ile Çalıştırma

1. Python 3.8 veya üzeri bir sürümün yüklü olduğundan emin olun
2. Gerekli kütüphaneleri yükleyin:
   ```bash
   pip install -r requirements.txt
   ```
3. **GUI** uygulamasını çalıştırın:
   ```bash
   python hyperosunlocker_gui.py
   ```
4. **CLI** versiyonunu çalıştırın:
   ```bash
   python hyperosunlocker.py
   ```
5. **EXE Derlemek İçin (İsteğe Bağlı):**
   ```bash
   pip install pyinstaller>=6.10.0
   python build_exe.py
   ```

**Gerekli Paketler (`requirements.txt`):**
- `PyQt5>=5.15.11,<6.0` - GUI framework
- `selenium>=4.25.0,<5.0` - Otomatik token alma, `unlockApi` girişi ve dahili Selenium Manager
- `urllib3>=2.3.0,<3.0` - Hızlı HTTP bağlantı havuzu
- `ntplib>=0.4.0,<1.0` - Çoklu NTP zaman senkronizasyonu
- `requests>=2.31.0,<3.0` & `pyaes>=1.6.1,<2.0` - 2. Aşama Fastboot `unlockApi` şifreli iletişim protokolü

> ℹ️ `pytz` ve `webdriver-manager` bağımlılıkları v2.0.0 ile kaldırılmıştır; Pekin saati (`UTC+8`) Python standart kütüphanesiyle, ChromeDriver ise Selenium 4'ün dahili Selenium Manager'ı ile yönetilir.

---

## 📖 Kullanım Kılavuzu

### 🖥️ GUI Versiyonu (Önerilen)

> 💡 **Üst Bar & Alt Bar Kısayolları:** Üst barda canlı **⏳ 00:00'A** geri sayımı, NTP senkronlu **Pekin (UTC+8)** / **Türkiye (UTC+3)** saatleri, manuel **🔄** NTP yenileme, otomatik **USB Hotplug rozeti** (`🟢 ADB` / `🟠 Fastboot` / `🟡 ADB Yetkisiz` / `⚪ USB Yok`) ve canlı **TR / EN** dil butonu yer alır. Alt bardaki **🔄 Güncelleme** butonuyla GitHub Releases üzerinden yeni sürüm kontrol edilebilir.

#### **Hızlı Başlangıç (Sekme 1 — Kota Başvurusu):**

1. **Token Al, Profil Yönet ve Durumu Kontrol Et:**
   - Uygulamayı açın ve **"🔑 Otomatik Token ve User ID Al"** butonuna tıklayın
   - Açılan Chrome penceresinde **Xiaomi Community** hesabınıza giriş yapın
   - Token ve User ID otomatik alınacak ve kutulara yazılacak
   - İsterseniz **"💾 Bilgileri kaydet"** kutucuğunu işaretleyerek `settings.json`'a kaydedin
   - Birden fazla hesap kullanıyorsanız üstteki **`Profil:`** seçicisinden **"➕ Kaydet"** ile isimlendirerek kaydedebilir, tek tıkla profiller arası geçiş yapabilir veya **"🗑️ Sil"** ile kaldırabilirsiniz
   - **"🔍 Durum Kontrol Et"** butonuyla token geçerliliğini ve hesap uygunluğunu anında test edin

2. **Ayarlar:**
   - **Thread Sayısı:** İnternet hızınıza göre 10-20 arası önerilir
   - **Feedtime (ms):** İnternet pinginize göre 300-500ms arası idealdir
   - **⚡ Otomatik Optimizasyon (Ping Testi):** Arka planda 5 örnekle medyan ping ölçüp optimal ayarları uygular

3. **Gelişmiş Ayarlar (İsteğe Bağlı):**
   - **"🔧 Gelişmiş Ayarlar..."** butonuyla yeniden deneme sayısı, thread aralığı, timeout, DNS ön bellekleme, işlem öncesi/sonrası durum kontrolü, sesli bildirim, GitHub güncelleme deposu ve `versionCode`/`versionName` ayarlarını yapılandırın

4. **Başlat:**
   - Saat **23:59:00** civarında **"🚀 Başlat"** butonuna basın
   - Program otomatik olarak:
     - 🌐 DNS ön belleğe alma işlemini yapar
     - 🔍 Token ve hesap uygunluğunu doğrular
     - ⏰ Çoklu NTP sunucusu ile Pekin saatini senkronize eder
     - ⏳ Gece 00:00'a kadar sapmasız monotonic saatle bekler (5 dk kala sesli/tray uyarısı verir)
     - 🚀 Feed Time süresi kadar önce istekleri ateşler
     - 🔎 Gerekirse işlem sonrası sessiz onay kontrolü yapar

5. **İzle & Sapma Analizi:**
   - Log ekranından sunucu yanıtlarını ve milisaniyeleri takip edin
   - İstekler tamamlandıktan sonra sunucu `Date` başlıkları ve medyan RTT analiz edilir; ertesi gün için önerilen `Feedtime (ms)` değerini **"⚡ Öneriyi Uygula"** butonuyla tek tıkla kaydedebilirsiniz
   - 📁 Tüm işlemler otomatik olarak `logs/` klasörüne kaydedilir

#### **Test Modu:**
- **"🧪 Test Et"** butonuyla zaman beklemeden direkt istek gönderip sisteminizi kontrol edebilirsiniz

#### **Sekme 2 — 🔓 Fastboot Kilit Aç (2. Aşama):**
1. **Mi Hesabı Girişi:** **"🔑 Mi Hesabı ile Giriş Yap (Tarayıcı)"** ile giriş yapın; `passToken`, `userId` ve sunucu bölgesi (`Singapore` / `Europe` / `Russia` / `India` / `China`) otomatik algılanır. İsterseniz **"💾 Fastboot oturumunu kaydet (settings.json)"** seçeneğiyle oturumu saklayabilirsiniz.
2. **Fastboot Kurulumu, Cihaz Tarama & Teşhis:** Telefonu **Fastboot** modunda USB ile bağlayın. Gerekirse **"📦 Fastboot İndir / Kontrol"** ile Google resmi `platform-tools` EXE/script yanındaki `tools/` klasörüne otomatik indirilir; **"📱 Fastboot Cihazı Tara"** ile kod adı, kilit durumu ve `deviceToken` okunur. **"🔎 Teşhis (getvar)"** ile `product`, `unlocked`, `current-slot`, `slot-count`, `anti` (ARB), `secure`, `version-bootloader` ve `serialno` bilgilerini görüntüleyebilirsiniz.
3. **Kilit Açma, Bekleme Takibi & Reboot:** **"🔓 Bootloader Kilidini Aç"** butonuna basın; sunucudan veri silme durumu sorulup onayınız alındıktan sonra `encryptData` indirilir ve `fastboot stage` + `fastboot oem unlock` çalıştırılır. Sunucu kod **`20036`** döndürürse kalan 72 / 168 saat otomatik ayrıştırılır ve sekmede canlı geri sayım bandı olarak takip edilir. Gerekirse **"🔄 Fastboot Reboot"** ile cihazı yeniden başlatabilirsiniz.

#### **Sekme 3 — 🛠️ ADB & Sürücüler:**
- **Portable `tools/` Klasörü:** İndirilen `platform-tools` (`tools/platform-tools/`) ve Xiaomi Resmi USB Driver (`tools/xiaomi_driver/`) doğrudan EXE/script yanındaki `tools/` klasörüne kaydedilir.
- **Xiaomi Resmi USB Sürücü Kurulumu & Teşhis:** **"🔌 Xiaomi USB Driver Kur"** butonu Xiaomi resmi arşivinden HTTP Range ile yalnızca sürücü dosyalarını (~3–5 MB: imzalı `driver/win10/android_winusb.inf`, `xiaomiwinusba64.cat`, `xiaomiwinusb86.cat`, `MiUsbDriver.exe`) indirip Windows `pnputil.exe` (UAC yönetici onayıyla) üzerinden kurar; isterseniz **"🚀 MiUsbDriver.exe"** ile Xiaomi'nin resmi grafik kurucusunu da doğrudan başlatabilirsiniz. **"🩺 Sürücü Teşhisi"** butonu Windows `Get-PnpDevice` üzerinden Android/Xiaomi/Fastboot/ADB aygıtlarını tarayıp sarı ünlemli sürücü sorunlarını raporlar. Hızlı erişim için **"📂 tools Klasörü"** ve **"🖥️ Aygıt Yöneticisi"** kısayolları mevcuttur.
- **ADB Modu:** USB Hata Ayıklama açıkken cihaz model/kod adı/Android & HyperOS sürümü/kilit durumunu tarama, tek tıkla **Fastboot** / **Recovery** / **Normal** moda yeniden başlatma ve **ADB Sunucuyu Yenile** (`kill-server` + `start-server`) işlemleri yapılabilir.

---

### 💻 CLI Versiyonu

```bash
python hyperosunlocker.py
```

CLI açıldığında etkileşimli menü üzerinden:
1. 🚀 Zamanlanmış Başvuru Başlat (Pekin 00:00)
2. 🔍 Hesap / Token Durumunu Kontrol Et
3. ⚡ Ping Testi ve Otomatik Optimizasyon
4. 🧪 Test Modu (Beklemeden İstek Gönder)
5. 🚪 Çıkış

> 💡 İsterseniz `HYPEROS_TOKEN` ve `HYPEROS_USER_ID` ortam değişkenlerini veya `settings.json` dosyasını da kullanabilirsiniz.

---

## 📁 Log Sistemi

### Otomatik Log Kaydı

Program çalıştığında **EXE/script yanında** otomatik olarak `logs/` klasörü oluşturur ve tüm işlemleri thread-safe şekilde kaydeder.

#### GUI Log Formatı:
```
logs/hyperosunlocker_20261217_143055.log
```

#### CLI Log Formatı:
```
logs/hyperosunlocker_cli_20261217_143055.log
```

### Log Dosyası İçeriği

```log
============================================================
HyperOS Bootloader Unlocker v2.2.0 - Log Dosyası
Başlangıç: 2026-12-17 14:30:55
Copyright © 2026 SerdarOnline
============================================================

[2026-12-17 14:30:55] [SUCCESS] 🚀 Program başlatıldı - HyperOS Bootloader Unlocker v2.2.0
[2026-12-17 14:30:55] [INFO] 📁 Log dosyası: C:\...\logs\hyperosunlocker_20261217_143055.log
[2026-12-17 14:30:55] [INFO] ⏰ NTP sunucuları ölçülüyor...
[2026-12-17 14:30:55] [INFO] [NTP] time.cloudflare.com 54.45ms
[2026-12-17 14:30:55] [INFO] [NTP] time.google.com 63.71ms
[2026-12-17 14:30:55] [INFO] [NTP] pool.ntp.org 26.65ms
[2026-12-17 14:30:55] [SUCCESS] ✅ En hızlı NTP: pool.ntp.org (26.65ms) | Pekin: 19:30:55 | Türkiye: 14:30:55
...
[2026-12-17 23:59:59] [SUCCESS] 🎉 BAŞARILI! Kilit açma izni alındı!

============================================================
Program Kapandı: 2026-12-17 19:01:10
============================================================
```

### 🔒 Güvenli Log Paylaşımı (`📋 Güvenli Kopyala`)

Forumda veya destek konularında log paylaşırken kişisel verilerinizi korumak için işlem günlüğü başlığındaki **"📋 Güvenli Kopyala"** butonunu kullanabilirsiniz. Bu işlem `new_bbs_serviceToken`, `passToken`, `serviceToken`, `popRunToken`, `ssecurity`, `userId` ve oturumda aktif olan hassas değerleri otomatik olarak `***GİZLENDİ***` ifadesiyle maskeler. Tüm ham log dosyalarına **"📂 Loglar"** butonuyla doğrudan ulaşabilirsiniz.

---

## 🔧 Gelişmiş Ayarlar

**"🔧 Gelişmiş Ayarlar..."** butonu ile açılan pencerede:

1. **Hata Yeniden Deneme (0-5):** Sunucu `429`/`5xx` veya ağ hatası verirse aynı thread'in kaç kez yeniden deneyeceği (varsayılan: **2 deneme**)
2. **Thread Aralığı (0-50ms):** Her thread arasındaki başlatma gecikmesi (varsayılan: **5ms**)
3. **İstek Timeout (1-10 saniye):** HTTP istekleri için maksimum bekleme süresi (varsayılan: **2 saniye**)
4. **Uygulama Sürümü (Cookie):** İstek başlıklarında gönderilen `versionCode` (varsayılan: `500411`) ve `versionName` (varsayılan: `5.4.11`)
5. **DNS Ön Belleğe Alma:** `sgp-api.buy.mi.com` için ön çözümleme (varsayılan: **Aktif**)
6. **İşlem Öncesi Durum Kontrolü:** Beklemeye geçmeden token ve hesap uygunluğunu kontrol eder (varsayılan: **Aktif**)
7. **İşlem Sonrası Sessiz Onay Doğrulaması:** İstekler sonrası `bl-switch/state` ile arka plan onaylarını yakalar (varsayılan: **Aktif**)
8. **Sesli Bildirim:** Onay alındığında ve Pekin `00:00:00`'a 5 dakika kala sesli bildirim çalar (varsayılan: **Aktif**)
9. **GitHub Güncelleme Deposu:** Sürüm kontrolü için kullanılacak GitHub deposu (`sahip/depo`, ör. `SerdarOnline/HyperosUnlocker`)

---

## 📂 Proje Yapısı

```text
HyperosUnlocker/
├── core.py                 # Ortak çekirdek (API, NTP, profiller, sapma analizi, log maskeleme, GitHub güncelleme)
├── fastboot_unlock.py      # 2. Aşama unlockApi/Fastboot, platform-tools, Xiaomi USB sürücü, ADB & teşhis
├── i18n.py                 # Canlı Türkçe / İngilizce (TR / EN) yerelleştirme sözlüğü
├── hyperosunlocker_gui.py  # 3 sekmeli All-in-One PyQt5 grafiksel arayüz
├── hyperosunlocker.py      # 1. Aşama etkileşimli CLI sürümü
├── build_exe.py            # PyInstaller tek dosya EXE derleme betiği
├── HyperOSUnlocker.spec    # PyInstaller yapılandırma dosyası
└── requirements.txt        # Python bağımlılıkları
```

---

## 🔄 Değişiklik Günlüğü

### **v2.2.0** - *17 Aralık 2026* ⭐ **GÜNCEL (Pro Utility Pack)**
- 📊 **Sunucu Saati Sapma Analizi & Otomatik Feedtime Önerisi (Sekme 1):** İstekler sonrası HTTP `Date` yanıtları ile medyan RTT analiz edilir, ertesi gün için en uygun `Feedtime (ms)` önerilip tek tıkla uygulanabilir
- ⏳ **Canlı Geri Sayım Sayacı & Ses/Tray Bildirimleri:** Üst barda Pekin `00:00:00`'a canlı geri sayım, hedefe 5 dakika kala masaüstü + sesli bildirim ve onay alındığında sesli/tray uyarısı
- 👤 **Çoklu Hesap Profilleri (`settings.json`):** Birden fazla Xiaomi hesabının Token, User ID ve Fastboot oturum bilgilerini isimlendirerek kaydetme, tek tıkla profil değiştirme ve silme
- ⏱️ **72 / 168 Saat Bekleme Takibi (Kod `20036`):** Xiaomi `/api/v3/ahaUnlock` kod `20036` döndürdüğünde kalan saat otomatik ayrıştırılır ve Sekme 2'de canlı geri sayım bandı olarak takip edilir
- 🔌 **Otomatik USB Cihaz Algılama (Hotplug İzleme):** Yerelde kurulu `adb`/`fastboot` varsa üst bardaki rozette cihaz bağlantı durumu (`🟢 ADB` / `🟠 Fastboot` / `⚪ USB Yok`) otomatik gösterilir
- 🩺 **Tek Tıkla Cihaz & Windows Sürücü Teşhisi:** Fastboot `getvar` (`product`, `unlocked`, `current-slot`, `anti` ARB, `secure`) özeti ve Windows `Get-PnpDevice` üzerinden sarı ünlemli sürücü sorun tespiti
- 📋 **Token Maskeli Güvenli Log Paylaşımı:** Log başlığındaki **"📋 Güvenli Kopyala"** butonu ile tüm hassas token/çerez/ID değerleri maskelenerek panoya kopyalanır (+ **"📂 Loglar"** klasör kısayolu)
- 🔄 **GitHub Otomatik Güncelleme Kontrolü:** Gelişmiş ayarlardan veya alt bardan GitHub Releases API üzerinden yeni sürüm kontrolü
- 🌐 **Türkçe / İngilizce (TR / EN) Canlı Dil Seçeneği:** Üst bardaki dil butonuyla arayüz metinleri anında Türkçe/İngilizce arasında değiştirilebilir

### **v2.1.0** - *17 Aralık 2026* (All-in-One Edition)
- 🔓 **2. Sekme — Fastboot Kilit Aç (`fastboot_unlock.py`):** `MiForge/MiUnlockTool` (Apache 2.0) protokolü GUI'ye entegre edildi; izin alma ve fiziksel Fastboot kilit açma tek uygulamada birleştirildi (+ **Fastboot Reboot**)
- 🛠️ **3. Sekme — ADB Modu & Xiaomi Resmi USB Driver:** ADB cihaz tarama, tek tıkla Fastboot/Recovery/Normal yeniden başlatma, ADB sunucu yenileme ve Xiaomi'nin resmi imzalı USB Driver paketini (`driver/win10/android_winusb.inf` + `xiaomiwinusba64.cat` + `MiUsbDriver.exe`) HTTP Range ile sadece ~3–5 MB indirip `pnputil` veya `MiUsbDriver.exe` ile kurma eklendi
- 📁 **Portable `tools/` Klasörü:** İndirilen tüm `platform-tools` (`adb`, `fastboot`) ve Xiaomi USB sürücü dosyaları (`tools/xiaomi_driver/`) doğrudan EXE/script yanındaki `tools/` klasörüne indirilir
- 🔑 **Tarayıcıdan `unlockApi` Oturumu:** CDP çerez yakalama (`Network.getAllCookies`) ile `passToken`, `userId` ve hesap bölgesi otomatik alınır
- 🔐 **Güvenli Çift Aşamalı Kilit Açma:** `check_device_clear` ile veri silme uyarısı ve kullanıcı onayı sonrası `/api/v3/ahaUnlock` (`encryptData`) + `fastboot stage` + `fastboot oem unlock`
- 📖 **Türkçe Hata Kodları:** `10013`, `10023`, `20030`, `20031`, `20036`, `20045`, `30002` gibi Xiaomi Fastboot hata kodları Türkçe açıklamalarla gösterilir

### **v2.0.0** - *17 Aralık 2026*
- 🧩 **Ortak `core.py` Mimarisi:** GUI, CLI ve build script tek çekirdek üzerinde birleştirildi
- 🔍 **Hesap ve Token Durum Kontrolü:** `bl-switch/state` entegrasyonu ile işlem öncesi token/uygunluk kontrolü ve GUI'de **"🔍 Durum Kontrol Et"** butonu
- 🔎 **Sessiz Onay Doğrulaması:** İşlem sonrası otomatik durum kontrolü ile yoğunluk anındaki gizli onayları tespit etme
- 🖥️ **Kompakt Üst Başlık & Canlı Saatler:** Daraltılmış başlık barı içine canlı NTP senkronlu **Pekin (UTC+8)** ve **Türkiye (UTC+3)** saatleri ile manuel **🔄** NTP yenileme butonu eklendi
- ⏰ **Paralel Çoklu NTP Hız Ölçümü + Monotonic Saat:** 5 NTP sunucusu eşzamanlı ölçülür (`[NTP] <sunucu> <ms>ms`), en düşük gecikmeli sunucu otomatik seçilir ve sistem saati sıçramalarına karşı `time.monotonic()` kullanılır
- ⚡ **Arka Plan Çoklu Ping Optimizasyonu:** Arayüzü dondurmadan ısınma + 5 örnekle medyan ping hesabı
- 💾 **Kalıcı Ayarlar (`settings.json`):** Thread, feedtime, gelişmiş ayarlar ve isteğe bağlı kimlik bilgisi saklama
- 🌐 **Selenium 4 Dahili Selenium Manager:** `webdriver-manager` ve `pytz` bağımlılıkları kaldırıldı; tarayıcı kapatma algılama eklendi
- 🐛 **Kritik GUI & CLI Hata Düzeltmeleri:** Normal modda butonların kilitli kalması, çoklu başarı penceresi, CLI başarı takibi, thread-safe loglama ve kapanışta thread temizliği düzeltildi
- 🛠️ **EXE Build Düzeltmesi:** `build_exe.py` içindeki `selenium.webdriver.chrome` ve `email` dışlama hataları kaldırıldı, `HyperOSUnlocker.spec` temizlendi, yedek bozuk `.spec` silindi
- 📦 **Güncel Bağımlılıklar:** `PyQt5>=5.15.11`, `selenium>=4.25.0`, `urllib3>=2.3.0`, `ntplib>=0.4.0`

### **v1.2.0** - *13 Şubat 2026* ( cloude33 Bildiri için teşekkürler )
- 📂 Log klasörü konumu optimize edildi - EXE'nin yanında `logs/` oluşturulur
- 🔧 ChromeDriver yönetimi iyileştirildi - webdriver-manager standart API kullanımı
- 🛠️ EXE ve script modları için akıllı path detection (`sys.frozen` kontrolü)
- 🚨 ChromeDriver hata raporlama detaylandırıldı (150 karakter mesaj)
- 💡 Gelişmiş hata çözüm önerileri eklenildi
- 🐛 `cache_valid_range` uyumluluk sorunu düzeltildi

### **v1.1.0** - *10 Şubat 2026*
- 📁 Kalıcı log sistemi - Tüm işlemler `logs/` klasörüne kaydedilir
- 📊 Session lifecycle tracking (başlangıç/bitiş/hata logları)
- 🧹 HTML tag cleaning - Log dosyalarında temiz metin
- 💻 CLI versiyonunda da log desteği
- 🔄 ChromeDriver otomatik güncelleme ve bot protection bypass

### **v1.0.0** - *9 Şubat 2026*
- 🖥️ PyQt5 GUI ile profesyonel arayüz
- 🔑 Selenium otomatik token alma
- ⚡ Ping bazlı otomatik optimizasyon
- 🔧 Gelişmiş ayarlar paneli
- 🎬 MiuiTürkiye splash screen & System tray desteği

---

## ⚠️ Feragatname (Disclaimer)

Bu araç tamamen **eğitim amaçlı** ve Xiaomi'nin resmi başvuru sistemini kolaylaştırmak için yapılmıştır.

**Önemli Notlar:**
- Hesabınızın başvuru kriterlerini karşılaması gerekir (30 günlük hesap, topluluk puanı vb.)
- Aracın kullanımıyla ilgili sorumluluk kullanıcıya aittir
- Herhangi bir cihaz hasarı, veri kaybı veya garanti kaybından geliştirici sorumlu değildir

---

## ❓ Sorun Giderme

### Yaygın Sorunlar ve Çözümleri:

**🔴 "Token geçersiz veya oturum süresi dolmuş (100001 / 100003)"**
- **"🔑 Otomatik Token ve User ID Al"** ile yeniden giriş yapıp güncel token alın
- **"🔍 Durum Kontrol Et"** ile token geçerliliğini doğrulayın

**🔴 "NTP Hatası" - Zaman Senkronizasyonu**
- İnternet bağlantınızı kontrol edin
- Firewall'un NTP portunu (123/UDP) engellemediğinden emin olun

**🔴 "Kota Dolmuş (Quota Reached)"**
- Günlük kota limitine ulaşmışsınız; Feedtime ve Thread aralığını ping testine göre optimize edin

**🔴 "Session Not Created" - Tarayıcı Başlatılamıyor**
- Chrome tarayıcınızı güncelleyin (`chrome://settings/help`)
- Açık Chrome pencerelerini kapatıp tekrar deneyin
- `pip install --upgrade selenium` ile Selenium'u güncelleyin

**🔴 "Fastboot / ADB cihazı algılanmıyor veya sürücü hatası"**
- Sekme 3 üzerinden **"🩺 Sürücü Teşhisi"** butonunu çalıştırıp sarı ünlemli sürücü uyarısı olup olmadığını kontrol edin
- **"🔌 Xiaomi USB Driver Kur"** (otomatik `pnputil`) veya **"🚀 MiUsbDriver.exe"** ile resmi Xiaomi USB sürücüsünü kurup farklı bir USB 2.0 portu/kablo deneyin

**🔴 "Kod 20036 — Zorunlu bekleme süresi"**
- Xiaomi'nin belirlediği 72 / 168 saatlik bekleme süresi devam ediyor; Sekme 2'deki canlı geri sayım bandı kalan süreyi takip eder
- Bu süreçte telefonda **tekrar "Hesap ve cihaz ekle" yapmayın**, aksi halde bekleme süresi sıfırlanabilir

**🔴 "Kod 20031 / 30002 — Hesap cihaza bağlanmamış veya izin yok"**
- Önce Sekme 1 üzerinden Mi Community kilit açma iznini alın
- Telefonda *Geliştirici Seçenekleri → Mi Kilit Açma Durumu → Hesap ve cihaz ekle* adımını mobil veri açıkken tamamlayın

**🔴 "Destek için log paylaşmam gerekiyor"**
- İşlem günlüğü başlığındaki **"📋 Güvenli Kopyala"** butonunu kullanın; hassas token/çerez/User ID değerleri otomatik olarak `***GİZLENDİ***` şeklinde maskelenir

**🔴 Windows Defender Uyarısı**
- "Daha fazla bilgi" → "Yine de çalıştır"
- Kod açık kaynak - incelenebilir

> 💬 **Daha fazla yardım için:** [MiuiTürkiye Forum](https://forum.miuiturkiye.net/) üzerinden SerdarOnline'a mesaj gönderebilirsiniz.

---

## 📄 Lisans

**Copyright © 2026 SerdarOnline. Tüm hakları saklıdır.**

Bu yazılım SerdarOnline tarafından geliştirilmiştir. Telif hakkı koruması altındadır.

**Kullanım Koşulları:**
- ✅ Kişisel kullanım için ücretsiz
- ✅ Kaynak kod incelenebilir
- ❌ Ticari kullanım yasaktır
- ❌ Kod değiştirme ve dağıtma yasaktır
- ❌ Yazar bilgisi silinmesi yasaktır

---

## 👨‍💻 Geliştirici

**SerdarOnline**  
MiuiTürkiye Forum Üyesi

- 🌐 **Forum:** [MiuiTürkiye](https://forum.miuiturkiye.net/)
- 👤 **Profil:** [SerdarOnline](https://forum.miuiturkiye.net/uyeler/serdaronline.99036/)
- 💬 **Destek:** Forum üzerinden özel mesaj

---

<div align="center">

**🔓 HyperOS özgürlüğünün tadını çıkarın!**

*Made with ❤️ by SerdarOnline for MiuiTürkiye Community*

**v2.2.0 - All-in-One & Pro Utility Pack!** 🚀✨

---

[![MiuiTürkiye](https://img.shields.io/badge/MiuiTürkiye-Forum-FF6600?style=for-the-badge&logo=xiaomi)](https://forum.miuiturkiye.net/)
[![SerdarOnline](https://img.shields.io/badge/Developer-SerdarOnline-blue?style=for-the-badge)](https://forum.miuiturkiye.net/uyeler/serdaronline.99036/)
[![Original](https://img.shields.io/badge/Forked_from-pwnj-green?style=for-the-badge&logo=github)](https://github.com/pwnj/auto-hyperos-unlocker)

</div>
