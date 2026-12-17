# 🔓 HyperOS Bootloader Unlocker v2.0.0 (Pro GUI & CLI Edition)

<div align="center">

![Version](https://img.shields.io/badge/version-2.0.0-blue.svg)
![License](https://img.shields.io/badge/license-Proprietary-red.svg)
![Platform](https://img.shields.io/badge/platform-Windows-lightgrey.svg)
![Python](https://img.shields.io/badge/python-3.8+-green.svg)

**Xiaomi HyperOS cihazlar için milisaniyelik hassasiyete sahip profesyonel bootloader kilit açma aracı**

[MiuiTürkiye Forum](https://forum.miuiturkiye.net/) | [SerdarOnline](https://forum.miuiturkiye.net/uyeler/serdaronline.99036/)

</div>

---

## 🔱 Kaynak ve Teşekkür

Bu proje, **[pwnj/auto-hyperos-unlocker](https://github.com/pwnj/auto-hyperos-unlocker)** projesinden esinlenilerek ve temelleri üzerine inşa edilerek geliştirilmiştir. Orijinal mantık ve API keşifleri için **pwnj**'ye teşekkürlerimi sunarım.

**Forked & Enhanced by SerdarOnline:** Bu sürüm, orijinal scriptin üzerine profesyonel bir **PyQt5 GUI**, **Ortak `core.py` Mimarisi**, **Hesap/Token Durum Kontrolü**, **Sessiz Onay Doğrulaması**, **Çoklu NTP + Monotonic Saat**, **Kalıcı Ayarlar (`settings.json`)**, **Thread-Safe Log Sistemi**, **System Tray Desteği** ve **Selenium Manager ile Otomatik Token Çekici** eklenmiş geliştirilmiş halidir.

**MiuiTürkiye Community Edition** - Türk Xiaomi topluluğu için optimize edilmiş.

---

## ✨ Öne Çıkan Özellikler

### 🖥️ **Modern Arayüz**
* **PyQt5 GUI:** Kullanımı kolay, profesyonel karanlık tema
* **Kompakt Üst Başlık & Canlı Saatler:** Daraltılmış başlık barının sağında NTP senkronlu canlı **🇨🇳 Pekin (UTC+8)** ve **🇹🇷 Türkiye (UTC+3)** saatleri ile manuel **🔄** NTP yenileme butonu
* **Canlı Log:** Renkli, HTML-güvenli ve detaylı işlem günlüğü
* 📁 **Thread-Safe Kalıcı Log Sistemi:** Tüm işlemler EXE/script yanında `logs/` klasörüne kaydedilir
* **System Tray:** Arka planda çalışma desteği
* **Splash Screen:** MiuiTürkiye forum logosu ile profesyonel açılış

### 🕒 **Milisaniyelik Hassasiyet & Sapmasız Zamanlama**
* **Paralel Çoklu NTP Hız Ölçümü:** `time.cloudflare.com`, `time.google.com`, `pool.ntp.org`, `ntp.aliyun.com` ve `time.windows.com` sunucularının tamamını eşzamanlı ölçer, her birinin gecikmesini (`[NTP] time.cloudflare.com 54.45ms`) loglar ve en düşük gecikmeli sunucuyu otomatik seçer
* **Açılışta Otomatik Saat Eşitleme:** Program açılır açılmaz en hızlı NTP sunucusuna göre Pekin ve Türkiye saatlerini senkronize eder
* **Monotonic Saat Desteği:** Bekleme döngüsünde Windows saat senkronizasyonu sıçramalarından etkilenmez
* **Feed Time Kontrolü:** İnternet hızınıza göre optimize edilebilir (varsayılan: 450ms)
* **Çoklu Ping Ölçümü:** Isınma isteği sonrası 5 örnekle gerçekçi medyan ping hesabı

### 🔍 **Hesap / Token Durum Kontrolü & Sessiz Onay Doğrulaması**
* **Ön Kontrol (`bl-switch/state`):** Beklemeye geçmeden önce token geçerliliği, `is_pass` ve `button_state` durumunu doğrular
* **Sessiz Onay Doğrulaması:** Başvuru sonrası yoğunluk nedeniyle kota uyarısı dönse bile arka planda tanımlanan onayları otomatik tespit eder
* **Detaylı Yanıt Ayrıştırma:** `apply_result` (`1`, `3`, `4`), `100001`/`100003`/`100004` ve `deadline_format` bilgilerini anlaşılır şekilde raporlar

### 🌍 **Global API & Bağlantı Optimizasyonu**
* **Singapur Global API (`sgp-api.buy.mi.com`):** Doğrulanmış aktif endpoint ✅
* **DNS Ön Bellekleme:** İstek öncesi DNS çözümlemesi ve bağlantı hazırlığı
* **Connection Pre-warming:** Hedef saatten 2 saniye önce TCP/SSL bağlantısını önceden ısıtma
* **Yapılandırılabilir App Sürümü:** Gelişmiş ayarlardan Cookie `versionCode` / `versionName` özelleştirilebilir

### 🔑 **Otomatik Token Sistemi & Kalıcı Ayarlar**
* **Selenium 4 Dahili Selenium Manager:** Harici driver yöneticisine gerek kalmadan Chrome sürümüne uygun ChromeDriver'ı otomatik yönetir
* **Anında Kapatma Algılama:** Tarayıcı penceresi kapatıldığında takılmadan işlemi sonlandırır
* **Kalıcı Ayarlar (`settings.json`):** Thread sayısı, feedtime, gelişmiş ayarlar ve isteğe bağlı token/userId kaydı

### 💻 **Dual Mode & Ortak Çekirdek**
* **Ortak `core.py` Mimarisi:** GUI ve CLI aynı zamanlama, API ve loglama motorunu kullanır
* **GUI Version:** Grafiksel arayüz ile kolay kullanım (önerilen)
* **CLI Version:** Etkileşimli 5 seçenekli menü ile hafif komut satırı sürümü

---

## 📖 İçindekiler

- [Kurulum](#-kurulum)
- [Kullanım](#-kullanım-kılavuzu)
- [Log Sistemi](#-log-sistemi-v200)
- [Gelişmiş Ayarlar](#-gelişmiş-ayarlar)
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
- `selenium>=4.25.0,<5.0` - Otomatik token alma ve dahili Selenium Manager ile ChromeDriver yönetimi
- `urllib3>=2.3.0,<3.0` - Hızlı HTTP bağlantı havuzu
- `ntplib>=0.4.0,<1.0` - Çoklu NTP zaman senkronizasyonu

> ℹ️ `pytz` ve `webdriver-manager` bağımlılıkları v2.0.0 ile kaldırılmıştır; Pekin saati (`UTC+8`) Python standart kütüphanesiyle, ChromeDriver ise Selenium 4'ün dahili Selenium Manager'ı ile yönetilir.

---

## 📖 Kullanım Kılavuzu

### 🖥️ GUI Versiyonu (Önerilen)

#### **Hızlı Başlangıç:**

1. **Token Al ve Durumu Kontrol Et:**
   - Uygulamayı açın ve **"🔑 Otomatik Token ve User ID Al"** butonuna tıklayın
   - Açılan Chrome penceresinde **Xiaomi Community** hesabınıza giriş yapın
   - Token ve User ID otomatik alınacak ve kutulara yazılacak
   - İsterseniz **"💾 Token ve User ID'yi kaydet"** kutucuğunu işaretleyerek `settings.json`'a kaydedin
   - **"🔍 Durum Kontrol Et"** butonuyla token geçerliliğini ve hesap uygunluğunu anında test edin

2. **Ayarlar:**
   - **Thread Sayısı:** İnternet hızınıza göre 10-20 arası önerilir
   - **Feedtime (ms):** İnternet pinginize göre 300-500ms arası idealdir
   - **⚡ Otomatik Optimizasyon (Ping Testi):** Arka planda 5 örnekle medyan ping ölçüp optimal ayarları uygular

3. **Gelişmiş Ayarlar (İsteğe Bağlı):**
   - **"🔧 Gelişmiş Ayarlar..."** butonuyla yeniden deneme sayısı, thread aralığı, timeout, DNS ön bellekleme, işlem öncesi/sonrası durum kontrolü ve `versionCode`/`versionName` ayarlarını yapılandırın

4. **Başlat:**
   - Saat **23:59:00** civarında **"🚀 Başlat"** butonuna basın
   - Program otomatik olarak:
     - 🌐 DNS ön belleğe alma işlemini yapar
     - 🔍 Token ve hesap uygunluğunu doğrular
     - ⏰ Çoklu NTP sunucusu ile Pekin saatini senkronize eder
     - ⏳ Gece 00:00'a kadar sapmasız monotonic saatle bekler
     - 🚀 Feed Time süresi kadar önce istekleri ateşler
     - 🔎 Gerekirse işlem sonrası sessiz onay kontrolü yapar

5. **İzle:**
   - Log ekranından sunucu yanıtlarını ve milisaniyeleri takip edin
   - 📁 Tüm işlemler otomatik olarak `logs/` klasörüne kaydedilir

#### **Test Modu:**
- **"🧪 Test Et"** butonuyla zaman beklemeden direkt istek gönderip sisteminizi kontrol edebilirsiniz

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

## 📁 Log Sistemi (v2.0.0)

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
HyperOS Bootloader Unlocker v2.0.0 - Log Dosyası
Başlangıç: 2026-12-17 14:30:55
Copyright © 2026 SerdarOnline
============================================================

[2026-12-17 14:30:55] [SUCCESS] 🚀 Program başlatıldı - HyperOS Bootloader Unlocker v2.0.0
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

---

## 🔄 Değişiklik Günlüğü

### **v2.0.0** - *17 Aralık 2026* ⭐ **GÜNCEL**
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

**v2.0.0 - Enhanced & Optimized!** 🚀✨

---

[![MiuiTürkiye](https://img.shields.io/badge/MiuiTürkiye-Forum-FF6600?style=for-the-badge&logo=xiaomi)](https://forum.miuiturkiye.net/)
[![SerdarOnline](https://img.shields.io/badge/Developer-SerdarOnline-blue?style=for-the-badge)](https://forum.miuiturkiye.net/uyeler/serdaronline.99036/)
[![Original](https://img.shields.io/badge/Forked_from-pwnj-green?style=for-the-badge&logo=github)](https://github.com/pwnj/auto-hyperos-unlocker)

</div>
