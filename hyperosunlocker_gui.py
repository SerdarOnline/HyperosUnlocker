"""
HyperOS Bootloader Unlocker - GUI Version
Copyright © 2026 SerdarOnline
https://forum.miuiturkiye.net/uyeler/serdaronline.99036/
MiuiTürkiye Forum: https://forum.miuiturkiye.net/
"""

import ctypes
import html
import json
import os
import sys
import threading
import time
from datetime import datetime, timedelta

from PyQt5.QtCore import Qt, QThread, QTimer, QUrl, pyqtSignal
from PyQt5.QtGui import QFont, QIcon, QPixmap
from PyQt5.QtWidgets import (
    QAction,
    QApplication,
    QCheckBox,
    QDialog,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSpinBox,
    QSplashScreen,
    QSystemTrayIcon,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)
from selenium import webdriver
from selenium.common.exceptions import InvalidSessionIdException, NoSuchWindowException
from selenium.webdriver.chrome.service import Service

from core import (
    APP_NAME,
    APP_VERSION,
    BEIJING_TZ,
    DEFAULT_SETTINGS,
    DEFAULT_VERSION_CODE,
    DEFAULT_VERSION_NAME,
    PREWARM_URL,
    TURKEY_TZ,
    UNLOCK_URL,
    SessionLogger,
    build_headers,
    check_author_integrity,
    check_unlock_status,
    create_http_pool,
    current_beijing_time,
    current_turkey_time,
    generate_device_id,
    get_resource_path,
    get_user_agents,
    load_settings,
    measure_ping_samples,
    next_beijing_midnight,
    parse_apply_response,
    prefetch_dns,
    recommend_timing,
    save_settings,
    sync_beijing_time,
)


class TokenFetcherThread(QThread):
    """Selenium ile token ve User ID çeken thread - By SerdarOnline"""

    log_signal = pyqtSignal(str, str)
    success_signal = pyqtSignal(str, str)  # token, user_id
    error_signal = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        check_author_integrity(gui_mode=True)
        self._stop_event = threading.Event()

    def stop(self):
        self._stop_event.set()

    def _create_driver(self, options):
        """Önce Selenium Manager ile, başarısız olursa varsa webdriver-manager ile Chrome başlat."""
        try:
            self.log_signal.emit("🔄 ChromeDriver hazırlanıyor (Selenium Manager)...", "info")
            return webdriver.Chrome(options=options)
        except Exception as sm_error:
            try:
                from webdriver_manager.chrome import ChromeDriverManager
            except ImportError:
                raise sm_error

            self.log_signal.emit(
                f"⚠️ Selenium Manager başarısız, webdriver-manager deneniyor: {str(sm_error)[:120]}",
                "warning",
            )
            driver_path = ChromeDriverManager().install()
            return webdriver.Chrome(service=Service(driver_path), options=options)

    def run(self):
        driver = None
        try:
            self.log_signal.emit("🌐 Tarayıcı açılıyor...", "info")

            options = webdriver.ChromeOptions()
            options.add_argument("--start-maximized")
            options.add_argument("--disable-blink-features=AutomationControlled")
            options.add_argument("--disable-dev-shm-usage")
            options.add_argument("--no-sandbox")
            options.add_experimental_option("excludeSwitches", ["enable-logging", "enable-automation"])
            options.add_experimental_option("useAutomationExtension", False)

            driver = self._create_driver(options)
            driver.get("https://new.c.mi.com/global/")
            self.log_signal.emit("✅ Tarayıcı açıldı. Lütfen Xiaomi Community hesabınıza giriş yapın...", "warning")
            self.log_signal.emit("⏳ Token ve User ID bekleniyor...", "info")

            token = None
            pop_token = None
            user_id = None
            max_wait = 300
            wait_count = 0

            while wait_count < max_wait and not self._stop_event.is_set():
                try:
                    if not driver.window_handles:
                        self.log_signal.emit("ℹ️ Tarayıcı penceresi kapatıldı, token alma iptal edildi.", "warning")
                        self.error_signal.emit("Tarayıcı penceresi kapatıldı, token alma iptal edildi.")
                        return

                    cookies = driver.get_cookies()
                    for cookie in cookies:
                        name = cookie.get("name")
                        value = cookie.get("value")
                        if not value:
                            continue
                        if name == "new_bbs_serviceToken":
                            token = value
                        elif name == "popRunToken" and not pop_token:
                            pop_token = value
                        elif name == "userId":
                            user_id = value

                    if not token and pop_token:
                        token = pop_token

                    if token and not user_id:
                        try:
                            user_id = driver.execute_script(
                                "return document.cookie.match(/userId=([^;]+)/)?.[1] || "
                                "localStorage.getItem('userId') || "
                                "sessionStorage.getItem('userId')"
                            )
                        except Exception:
                            pass

                    if not token:
                        try:
                            js_token = driver.execute_script(
                                "return document.cookie.match(/new_bbs_serviceToken=([^;]+)/)?.[1] || "
                                "document.cookie.match(/popRunToken=([^;]+)/)?.[1] || "
                                "localStorage.getItem('new_bbs_serviceToken')"
                            )
                            if js_token:
                                token = js_token
                        except Exception:
                            pass

                    if token and user_id:
                        self.log_signal.emit(f"✅ Token bulundu: {token[:30]}...", "success")
                        self.log_signal.emit(f"✅ User ID bulundu: {user_id}", "success")
                        break

                except (InvalidSessionIdException, NoSuchWindowException):
                    self.log_signal.emit("ℹ️ Tarayıcı penceresi kapatıldı, token alma iptal edildi.", "warning")
                    self.error_signal.emit("Tarayıcı penceresi kapatıldı, token alma iptal edildi.")
                    return
                except Exception as e:
                    err_lower = str(e).lower()
                    if any(k in err_lower for k in ("no such window", "target window already closed", "invalid session")):
                        self.log_signal.emit("ℹ️ Tarayıcı penceresi kapatıldı, token alma iptal edildi.", "warning")
                        self.error_signal.emit("Tarayıcı penceresi kapatıldı, token alma iptal edildi.")
                        return

                self._stop_event.wait(2.0)
                wait_count += 2

            if self._stop_event.is_set():
                self.log_signal.emit("⛔ Token alma işlemi durduruldu.", "warning")
                return

            if token and user_id:
                self.success_signal.emit(token, str(user_id))
            else:
                error_msg = "Token veya User ID zaman aşımında bulunamadı. Lütfen düzgün giriş yaptığınızdan emin olun."
                self.log_signal.emit(f"❌ {error_msg}", "error")
                self.error_signal.emit(error_msg)

        except Exception as e:
            error_str = str(e)
            if "This version of ChromeDriver only supports Chrome version" in error_str:
                error_msg = (
                    "ChromeDriver sürüm uyumsuzluğu!\n\n"
                    "Çözüm:\n"
                    "1. Chrome tarayıcınızı güncelleyin (chrome://settings/help)\n"
                    "2. Selenium paketini güncelleyin: pip install --upgrade selenium\n"
                    "3. Gerekirse cache temizleyin (%USERPROFILE%\\.cache\\selenium)"
                )
            elif "session not created" in error_str.lower():
                error_msg = (
                    "Tarayıcı oturumu oluşturulamadı!\n\n"
                    "Çözüm:\n"
                    "1. Açık Chrome pencerelerini kapatıp tekrar deneyin\n"
                    "2. Chrome tarayıcınızın güncel olduğundan emin olun\n"
                    "3. Antivirüs/Güvenlik yazılımının ChromeDriver'ı engellemediğini doğrulayın"
                )
            else:
                error_msg = f"Tarayıcı hatası: {error_str}"

            self.log_signal.emit(f"❌ {error_msg}", "error")
            self.error_signal.emit(error_msg)
        finally:
            if driver is not None:
                try:
                    driver.quit()
                except Exception:
                    pass


class OptimizeThread(QThread):
    """Arka planda çoklu ping ölçümü yapan thread."""

    log_signal = pyqtSignal(str, str)
    result_signal = pyqtSignal(dict)
    error_signal = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)

    def run(self):
        http = create_http_pool(maxsize=4, connect_timeout=3.0, read_timeout=3.0)
        try:
            self.log_signal.emit("📡 Bağlantı hızı ölçülüyor (ısınma + 5 örnek)...", "info")
            stats = measure_ping_samples(http, url=PREWARM_URL, samples=5, timeout=3.0, warmup=True)
            if not stats:
                msg = "Ping testi başarısız oldu, sunucuya ulaşılamadı."
                self.log_signal.emit(f"❌ {msg}", "error")
                self.error_signal.emit(msg)
                return

            median_ms = stats["median_ms"]
            feedtime_ms, stagger_ms, quality = recommend_timing(median_ms)
            samples_str = ", ".join(f"{x:.0f}ms" for x in stats["samples_ms"])

            self.log_signal.emit(f"📍 Örnekler (sgp-api.buy.mi.com): [{samples_str}]", "info")
            self.log_signal.emit(
                f"📊 Min: {stats['min_ms']:.0f}ms | Medyan: {median_ms:.0f}ms | Ort: {stats['avg_ms']:.0f}ms | Maks: {stats['max_ms']:.0f}ms",
                "info",
            )
            self.log_signal.emit(f"✨ Optimizasyon Tamamlandı! Bağlantı: {quality}", "success")
            self.log_signal.emit(f"   Önerilen Feed Time: {feedtime_ms}ms | Thread Aralığı: {stagger_ms}ms", "success")

            self.result_signal.emit(
                {
                    "stats": stats,
                    "feedtime_ms": feedtime_ms,
                    "stagger_ms": stagger_ms,
                    "quality": quality,
                }
            )
        except Exception as e:
            msg = f"Optimizasyon hatası: {e}"
            self.log_signal.emit(f"❌ {msg}", "error")
            self.error_signal.emit(msg)
        finally:
            try:
                http.clear()
            except Exception:
                pass


class StatusCheckThread(QThread):
    """bl-switch/state üzerinden hesap ve token durumunu kontrol eden thread."""

    log_signal = pyqtSignal(str, str)
    result_signal = pyqtSignal(dict)

    def __init__(self, token, user_id, version_code, version_name, timeout=5.0, parent=None):
        super().__init__(parent)
        self.token = token
        self.user_id = user_id
        self.version_code = version_code
        self.version_name = version_name
        self.timeout = timeout

    def run(self):
        http = create_http_pool(maxsize=2, connect_timeout=self.timeout, read_timeout=self.timeout + 2.0)
        try:
            self.log_signal.emit("🔍 Hesap ve token durumu sorgulanıyor (bl-switch/state)...", "info")
            result = check_unlock_status(
                http=http,
                token=self.token,
                user_id=self.user_id,
                device_id=generate_device_id(),
                timeout=self.timeout,
                version_code=self.version_code,
                version_name=self.version_name,
            )

            status = result.get("status")
            msg = result.get("message", "")
            if status in ("approved", "eligible"):
                self.log_signal.emit(f"✅ {msg}", "success")
            elif status in ("cooldown_or_quota", "ineligible", "unknown"):
                self.log_signal.emit(f"⚠️ {msg}", "warning")
            else:
                self.log_signal.emit(f"❌ {msg}", "error")

            self.result_signal.emit(result)
        finally:
            try:
                http.clear()
            except Exception:
                pass


class NtpSyncThread(QThread):
    """Tüm NTP sunucularını ölçerek en hızlı sunucu ile saat senkronize eden thread."""

    log_signal = pyqtSignal(str, str)
    synced_signal = pyqtSignal(object, float, str, float)
    error_signal = pyqtSignal(str)

    def _on_ntp_result(self, server: str, rtt_ms, err):
        if err is None and rtt_ms is not None:
            self.log_signal.emit(f"[NTP] {server} {rtt_ms:.2f}ms", "info")
        else:
            self.log_signal.emit(f"[NTP] {server} başarısız ({err})", "warning")

    def run(self):
        try:
            start_beijing, start_monotonic, server, rtt_ms = sync_beijing_time(on_result=self._on_ntp_result)
            bj_str = start_beijing.strftime("%H:%M:%S")
            tr_str = start_beijing.astimezone(TURKEY_TZ).strftime("%H:%M:%S")
            self.log_signal.emit(
                f"✅ En hızlı NTP: {server} ({rtt_ms:.2f}ms) | Pekin: {bj_str} | Türkiye: {tr_str}",
                "success",
            )
            self.synced_signal.emit(start_beijing, start_monotonic, server, rtt_ms)
        except Exception as e:
            msg = f"NTP senkronizasyon hatası: {e}"
            self.log_signal.emit(f"❌ {msg}", "error")
            self.error_signal.emit(msg)


class WorkerThread(QThread):
    """Arka planda çalışan ana başvuru thread'i - By SerdarOnline"""

    log_signal = pyqtSignal(str, str)
    progress_signal = pyqtSignal(int)
    ntp_synced_signal = pyqtSignal(object, float, str, float)
    finished_signal = pyqtSignal(bool, str)  # başarı durumu, mesaj

    def __init__(self, token, user_id, thread_count, feedtime_ms, test_mode=False, advanced_settings=None):
        super().__init__()
        check_author_integrity(gui_mode=True)
        self.token = token
        self.user_id = user_id
        self.thread_count = thread_count
        self.feedtime_ms = feedtime_ms
        self.test_mode = test_mode

        settings = dict(DEFAULT_SETTINGS)
        if isinstance(advanced_settings, dict):
            settings.update(advanced_settings)
        self.advanced_settings = settings

        self.device_id = generate_device_id()
        self.version_code = str(self.advanced_settings.get("version_code") or DEFAULT_VERSION_CODE).strip()
        self.version_name = str(self.advanced_settings.get("version_name") or DEFAULT_VERSION_NAME).strip()
        self.user_agents = get_user_agents(self.version_name)

        self.stop_event = threading.Event()
        self.success_event = threading.Event()
        self.auth_failed_event = threading.Event()
        self._result_lock = threading.Lock()
        self._last_progress = -1

        timeout_val = float(self.advanced_settings.get("request_timeout", 2.0))
        self.http = create_http_pool(
            maxsize=self.thread_count + 5,
            connect_timeout=timeout_val,
            read_timeout=timeout_val + 3.0,
        )

    def stop(self):
        self.stop_event.set()

    def _emit_progress(self, value: int):
        clamped = max(0, min(100, int(value)))
        if clamped != self._last_progress:
            self._last_progress = clamped
            self.progress_signal.emit(clamped)

    def send_request(self, thread_id: int, attempt: int = 0):
        """Tekil başvuru isteği gönder ve yanıt koduna göre yönet."""
        max_attempts = int(self.advanced_settings.get("retry_attempts", self.advanced_settings.get("failover_attempts", 2)))
        if (
            self.stop_event.is_set()
            or self.success_event.is_set()
            or self.auth_failed_event.is_set()
            or attempt > max_attempts
        ):
            return

        user_agent = self.user_agents[thread_id % len(self.user_agents)]
        headers = build_headers(
            token=self.token,
            user_id=self.user_id,
            device_id=self.device_id,
            user_agent=user_agent,
            version_code=self.version_code,
            version_name=self.version_name,
        )
        body = json.dumps({"is_retry": True}).encode("utf-8")
        timeout_val = float(self.advanced_settings.get("request_timeout", 2.0))

        try:
            resp = self.http.request("POST", UNLOCK_URL, headers=headers, body=body, timeout=timeout_val)
            server_date = resp.headers.get("Date", "Bilinmiyor")
            parsed = parse_apply_response(resp.status, resp.data)
            outcome = parsed["outcome"]

            if outcome == "approved":
                with self._result_lock:
                    first_win = not self.success_event.is_set()
                    self.success_event.set()
                if first_win:
                    self.log_signal.emit(
                        f"🎯 [T-{thread_id}] Sunucu Onayı Alındı | Saat: {server_date}",
                        "success",
                    )
                    self.log_signal.emit("🎉 BAŞARILI! Kilit açma izni alındı!", "success")
                return

            if outcome == "quota_reached":
                self.log_signal.emit(
                    f"⚠️ [T-{thread_id}] {parsed['message']} | Saat: {server_date}",
                    "warning",
                )
                return

            if outcome == "blocked":
                self.log_signal.emit(
                    f"⛔ [T-{thread_id}] {parsed['message']} | Saat: {server_date}",
                    "error",
                )
                return

            if outcome == "auth_error":
                with self._result_lock:
                    first_auth_err = not self.auth_failed_event.is_set()
                    self.auth_failed_event.set()
                if first_auth_err:
                    self.log_signal.emit(f"❌ [T-{thread_id}] {parsed['message']}", "error")
                return

            if outcome == "retryable":
                if attempt < max_attempts and not self.stop_event.is_set() and not self.success_event.is_set():
                    self.log_signal.emit(
                        f"🔄 [T-{thread_id}] {parsed['message']} - Yeniden deneniyor ({attempt + 1}/{max_attempts})...",
                        "warning",
                    )
                    if not self.stop_event.wait(0.05):
                        self.send_request(thread_id, attempt + 1)
                else:
                    self.log_signal.emit(
                        f"❌ [T-{thread_id}] Maksimum denemeye ulaşıldı: {parsed['message']}",
                        "error",
                    )
                return

            self.log_signal.emit(
                f"ℹ️ [T-{thread_id}] {parsed['message']} | Saat: {server_date}",
                "warning",
            )

        except Exception as e:
            if attempt < max_attempts and not self.stop_event.is_set() and not self.success_event.is_set():
                self.log_signal.emit(
                    f"📡 [T-{thread_id}] Bağlantı hatası ({str(e)[:40]}), yeniden deneniyor ({attempt + 1}/{max_attempts})...",
                    "warning",
                )
                if not self.stop_event.wait(0.05):
                    self.send_request(thread_id, attempt + 1)
            else:
                self.log_signal.emit(f"❌ [T-{thread_id}] İstek başarısız: {str(e)[:80]}", "error")

    def attack_sequence(self):
        """Tüm thread'leri kademeli gecikme ile başlat."""
        self.log_signal.emit("🚀 === BAŞVURU İSTEKLERİ BAŞLATILDI (sgp-api.buy.mi.com) === 🚀", "success")
        staggered_delay = float(self.advanced_settings.get("staggered_delay_ms", 5)) / 1000.0

        threads = []
        for i in range(self.thread_count):
            if self.stop_event.is_set() or self.success_event.is_set() or self.auth_failed_event.is_set():
                break

            t = threading.Thread(target=self.send_request, args=(i,), daemon=True)
            threads.append(t)
            t.start()

            if staggered_delay > 0:
                if self.stop_event.wait(staggered_delay):
                    break

            self._emit_progress(int((i + 1) / self.thread_count * 100))

        for t in threads:
            t.join()

        self._emit_progress(100)

    def _safe_prewarm(self):
        try:
            self.http.request("HEAD", PREWARM_URL, retries=False, timeout=2.0)
        except Exception:
            pass

    def _verify_post_status(self) -> bool:
        """Sessiz onay durumunu tespit etmek için işlem sonrası bl-switch/state sorgula."""
        self.log_signal.emit("🔎 İşlem sonrası hesap durumu doğrulanıyor (sessiz onay kontrolü)...", "info")
        result = check_unlock_status(
            http=self.http,
            token=self.token,
            user_id=self.user_id,
            device_id=self.device_id,
            timeout=5.0,
            version_code=self.version_code,
            version_name=self.version_name,
        )
        status = result.get("status")
        msg = result.get("message", "")
        if status == "approved":
            self.log_signal.emit(f"🎉 SESSİZ ONAY TESPİT EDİLDİ! {msg}", "success")
            return True
        if status in ("eligible", "cooldown_or_quota", "ineligible"):
            self.log_signal.emit(f"ℹ️ Doğrulama sonucu: {msg}", "warning")
        else:
            self.log_signal.emit(f"⚠️ Doğrulama sonucu: {msg}", "warning")
        return False

    def run(self):
        """Ana iş akışı; her çıkış yolunda tam bir kez finished_signal yayar."""
        try:
            # TEST MODU
            if self.test_mode:
                self.log_signal.emit("🧪 TEST MODU - Beklemeden istek gönderiliyor...", "warning")
                self.attack_sequence()

                if self.stop_event.is_set():
                    self.finished_signal.emit(False, "Test kullanıcı tarafından durduruldu.")
                    return
                if self.success_event.is_set():
                    self.finished_signal.emit(True, "Test başarılı! Bootloader kilit açma izni alındı!")
                    return
                if self.auth_failed_event.is_set():
                    self.finished_signal.emit(False, "Token geçersiz veya süresi dolmuş! Yeni token alıp tekrar deneyin.")
                    return
                if self.advanced_settings.get("check_status_after", True):
                    if self._verify_post_status():
                        self.finished_signal.emit(True, "Doğrulama başarılı! Kilit açma izni hesabınıza tanımlanmış!")
                        return
                self.finished_signal.emit(False, "Test tamamlandı, kilit açma izni alınamadı.")
                return

            # 0. DNS Prefetching
            if self.advanced_settings.get("dns_prefetch", True):
                self.log_signal.emit("🌐 DNS ön belleğe alınıyor...", "info")
                if prefetch_dns(self.http, timeout=1.5):
                    self.log_signal.emit("✅ DNS önbelleği hazır (sgp-api.buy.mi.com)", "success")
                else:
                    self.log_signal.emit("⚠️ DNS önbellekleme kısmen başarısız, devam ediliyor...", "warning")
            else:
                self.log_signal.emit("ℹ️ DNS ön bellekleme ayarlardan devre dışı bırakılmış.", "info")

            if self.stop_event.is_set():
                self.finished_signal.emit(False, "İşlem kullanıcı tarafından durduruldu.")
                return

            # 1. İşlem öncesi token ve hesap uygunluk kontrolü
            if self.advanced_settings.get("check_status_before", True):
                self.log_signal.emit("🔍 Başvuru öncesi token ve hesap durumu kontrol ediliyor...", "info")
                pre_status = check_unlock_status(
                    http=self.http,
                    token=self.token,
                    user_id=self.user_id,
                    device_id=self.device_id,
                    timeout=5.0,
                    version_code=self.version_code,
                    version_name=self.version_name,
                )
                status_code = pre_status.get("status")
                status_msg = pre_status.get("message", "")

                if status_code == "auth_error":
                    self.log_signal.emit(f"❌ {status_msg}", "error")
                    self.finished_signal.emit(False, status_msg)
                    return
                if status_code == "approved":
                    self.log_signal.emit(f"🎉 {status_msg}", "success")
                    self.finished_signal.emit(True, status_msg)
                    return
                if status_code == "eligible":
                    self.log_signal.emit(f"✅ {status_msg}", "success")
                else:
                    self.log_signal.emit(f"⚠️ {status_msg} (Zamanlanmış denemeye devam ediliyor)", "warning")

            if self.stop_event.is_set():
                self.finished_signal.emit(False, "İşlem kullanıcı tarafından durduruldu.")
                return

            # 2. Çoklu NTP ile paralel hız ölçümü ve zaman senkronizasyonu
            self.log_signal.emit("⏰ NTP sunucuları ölçülüyor ve Pekin saati senkronize ediliyor...", "info")

            def _log_ntp(server, rtt_ms, err):
                if err is None and rtt_ms is not None:
                    self.log_signal.emit(f"[NTP] {server} {rtt_ms:.2f}ms", "info")
                else:
                    self.log_signal.emit(f"[NTP] {server} başarısız ({err})", "warning")

            try:
                start_beijing, start_monotonic, ntp_server, rtt_ms = sync_beijing_time(on_result=_log_ntp)
                self.ntp_synced_signal.emit(start_beijing, start_monotonic, ntp_server, rtt_ms)
                tr_time = start_beijing.astimezone(TURKEY_TZ)
                self.log_signal.emit(
                    f"✅ En hızlı NTP: {ntp_server} ({rtt_ms:.2f}ms) | "
                    f"Pekin: {start_beijing.strftime('%Y-%m-%d %H:%M:%S')} | "
                    f"Türkiye: {tr_time.strftime('%H:%M:%S')}",
                    "success",
                )
            except Exception as e:
                self.log_signal.emit(f"❌ NTP Hatası: {e}", "error")
                self.finished_signal.emit(False, "Zaman senkronizasyonu başarısız!")
                return

            # 3. Hedef zaman hesaplama
            target_time = next_beijing_midnight(start_beijing)
            trigger_time = target_time - timedelta(milliseconds=self.feedtime_ms)

            self.log_signal.emit(f"🎯 Hedef Saat (Pekin): {target_time.strftime('%Y-%m-%d %H:%M:%S')}", "info")
            self.log_signal.emit(f"🚀 Tetiklenme: {trigger_time.strftime('%H:%M:%S.%f')[:-3]}", "info")
            self.log_signal.emit("⏳ Hedef saat bekleniyor (sapmasız monotonic saat aktif)...", "info")

            # 4. Bekleme döngüsü
            ping_checked = False
            warmed = False

            while not self.stop_event.is_set():
                now_beijing = current_beijing_time(start_beijing, start_monotonic)
                time_until_trigger = (trigger_time - now_beijing).total_seconds()

                if 0 < time_until_trigger < 3600:
                    self._emit_progress(int((3600.0 - time_until_trigger) / 3600.0 * 100))

                if 9.5 < time_until_trigger < 10.0 and not ping_checked:
                    stats = measure_ping_samples(self.http, url=PREWARM_URL, samples=3, timeout=2.0, warmup=False)
                    if stats:
                        self.log_signal.emit(f"📡 Güncel Medyan Ping: {stats['median_ms']:.1f} ms", "info")
                    ping_checked = True

                if 1.5 < time_until_trigger < 2.0 and not warmed:
                    self.log_signal.emit("🔥 Bağlantı önceden ısıtılıyor...", "info")
                    threading.Thread(target=self._safe_prewarm, daemon=True).start()
                    warmed = True

                if now_beijing >= trigger_time:
                    self.attack_sequence()
                    break

                # Kalan süre uzunsa daha az CPU harca; son 2 saniyede 1ms hassasiyete geç
                if time_until_trigger > 2.5:
                    self.stop_event.wait(0.05)
                else:
                    time.sleep(0.001)

            # 5. Sonuç değerlendirme ve garanti edilen finished_signal
            if self.stop_event.is_set():
                self.finished_signal.emit(False, "İşlem kullanıcı tarafından durduruldu.")
                return

            if self.success_event.is_set():
                self.finished_signal.emit(True, "Bootloader kilit açma izni başarıyla alındı!")
                return

            if self.auth_failed_event.is_set():
                self.finished_signal.emit(False, "Token geçersiz veya süresi dolmuş! Yeni token alıp tekrar deneyin.")
                return

            if self.advanced_settings.get("check_status_after", True):
                if not self.stop_event.wait(1.5):
                    if self._verify_post_status():
                        self.finished_signal.emit(
                            True,
                            "Doğrulama başarılı! Bootloader kilit açma izni hesabınıza tanımlanmış!",
                        )
                        return

            self.finished_signal.emit(False, "Denemeler tamamlandı, kilit açma izni henüz alınamadı.")

        except Exception as e:
            self.log_signal.emit(f"❌ Kritik Hata: {e}", "error")
            self.finished_signal.emit(False, f"Kritik hata: {e}")
        finally:
            try:
                self.http.clear()
            except Exception:
                pass


class AdvancedSettingsDialog(QDialog):
    """Gelişmiş ayarlar popup penceresi - By SerdarOnline"""

    def __init__(self, parent=None, current_settings=None):
        super().__init__(parent)
        check_author_integrity(gui_mode=True)
        self.setWindowTitle("🔧 Gelişmiş Ayarlar - By SerdarOnline")
        self.setModal(True)
        self.setMinimumWidth(620)

        self.setStyleSheet("""
            QDialog {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                                          stop:0 #1a1c2e, stop:1 #2d3250);
            }
            QLabel {
                color: #e8e8e8;
            }
            QSpinBox, QCheckBox, QLineEdit {
                color: #e8e8e8;
            }
            QLineEdit, QSpinBox {
                padding: 6px 10px;
                border: 2px solid #3d4463;
                border-radius: 6px;
                background-color: #1e1f35;
            }
            QPushButton {
                padding: 10px 20px;
                border: 2px solid #3d4463;
                border-radius: 8px;
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                          stop:0 #3a7bd5, stop:1 #00d2ff);
                color: white;
                font-weight: bold;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                          stop:0 #2a6bc5, stop:1 #00c2ef);
            }
            QPushButton:pressed {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                          stop:0 #1a5bb5, stop:1 #00b2df);
            }
        """)

        merged = dict(DEFAULT_SETTINGS)
        if isinstance(current_settings, dict):
            merged.update(current_settings)

        self.init_ui(merged)

    def init_ui(self, settings):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        title = QLabel("⚙️ Gelişmiş Ayarlar")
        title.setStyleSheet("font-size: 18px; font-weight: bold; color: #00d2ff; padding: 8px;")
        layout.addWidget(title)

        # Hata Yeniden Deneme
        retry_layout = QHBoxLayout()
        retry_label = QLabel("Hata Yeniden Deneme:")
        retry_label.setMinimumWidth(180)
        retry_label.setToolTip("Sunucu 5xx/429 veya ağ hatası verdiğinde aynı thread kaç kez yeniden dener")
        self.retry_spin = QSpinBox()
        self.retry_spin.setMinimum(0)
        self.retry_spin.setMaximum(5)
        self.retry_spin.setValue(int(settings.get("retry_attempts", 2)))
        self.retry_spin.setSuffix(" deneme")
        retry_layout.addWidget(retry_label)
        retry_layout.addWidget(self.retry_spin)
        retry_layout.addStretch()
        layout.addLayout(retry_layout)

        # Thread Aralığı
        stagger_layout = QHBoxLayout()
        stagger_label = QLabel("Thread Aralığı:")
        stagger_label.setMinimumWidth(180)
        stagger_label.setToolTip("Her thread başlatılması arasındaki gecikme (ms)")
        self.stagger_spin = QSpinBox()
        self.stagger_spin.setMinimum(0)
        self.stagger_spin.setMaximum(50)
        self.stagger_spin.setValue(int(settings.get("staggered_delay_ms", 5)))
        self.stagger_spin.setSuffix(" ms")
        stagger_layout.addWidget(stagger_label)
        stagger_layout.addWidget(self.stagger_spin)
        stagger_layout.addStretch()
        layout.addLayout(stagger_layout)

        # İstek Timeout
        timeout_layout = QHBoxLayout()
        timeout_label = QLabel("İstek Timeout:")
        timeout_label.setMinimumWidth(180)
        timeout_label.setToolTip("HTTP istekleri için maksimum bekleme süresi")
        self.timeout_spin = QSpinBox()
        self.timeout_spin.setMinimum(1)
        self.timeout_spin.setMaximum(10)
        self.timeout_spin.setValue(int(settings.get("request_timeout", 2.0)))
        self.timeout_spin.setSuffix(" saniye")
        timeout_layout.addWidget(timeout_label)
        timeout_layout.addWidget(self.timeout_spin)
        timeout_layout.addStretch()
        layout.addLayout(timeout_layout)

        # Xiaomi Community App Sürüm Başlıkları
        version_layout = QHBoxLayout()
        version_label = QLabel("Uygulama Sürümü (Cookie):")
        version_label.setMinimumWidth(180)
        version_label.setToolTip("Cookie başlığında gönderilen versionCode ve versionName değerleri")
        self.version_code_input = QLineEdit(str(settings.get("version_code", DEFAULT_VERSION_CODE)))
        self.version_code_input.setPlaceholderText("versionCode (ör. 500411)")
        self.version_code_input.setMaximumWidth(140)
        self.version_name_input = QLineEdit(str(settings.get("version_name", DEFAULT_VERSION_NAME)))
        self.version_name_input.setPlaceholderText("versionName (ör. 5.4.11)")
        self.version_name_input.setMaximumWidth(140)
        version_layout.addWidget(version_label)
        version_layout.addWidget(QLabel("Code:"))
        version_layout.addWidget(self.version_code_input)
        version_layout.addWidget(QLabel("Name:"))
        version_layout.addWidget(self.version_name_input)
        version_layout.addStretch()
        layout.addLayout(version_layout)

        # Checkboxes
        self.dns_checkbox = QCheckBox("🌐 DNS Ön Belleğe Alma (sgp-api.buy.mi.com)")
        self.dns_checkbox.setChecked(bool(settings.get("dns_prefetch", True)))
        self.dns_checkbox.setToolTip("İşlem başlamadan önce DNS çözümlemesi ve ilk bağlantıyı hazırla")
        layout.addWidget(self.dns_checkbox)

        self.precheck_checkbox = QCheckBox("🔍 İşlem öncesi token ve hesap uygunluğunu kontrol et")
        self.precheck_checkbox.setChecked(bool(settings.get("check_status_before", True)))
        self.precheck_checkbox.setToolTip("Beklemeye geçmeden önce bl-switch/state üzerinden token geçerliliğini doğrular")
        layout.addWidget(self.precheck_checkbox)

        self.postcheck_checkbox = QCheckBox("🔎 İşlem sonrası sessiz onay doğrulaması yap")
        self.postcheck_checkbox.setChecked(bool(settings.get("check_status_after", True)))
        self.postcheck_checkbox.setToolTip("Yoğunlukta kota hatası dönüp arka planda onaylanan durumları yakalar")
        layout.addWidget(self.postcheck_checkbox)

        # Bölge Bilgisi
        region_label = QLabel("🌍 API Bölgesi:")
        region_label.setStyleSheet("font-weight: bold; margin-top: 6px; color: #00d2ff;")
        layout.addWidget(region_label)

        region_info = QLabel("🇸🇬 Singapur Global API (sgp-api.buy.mi.com) - Doğrulanmış aktif endpoint ✅")
        region_info.setStyleSheet("color: #28a745; font-size: 12px; padding-left: 4px;")
        layout.addWidget(region_info)

        # Butonlar
        button_layout = QHBoxLayout()
        button_layout.addStretch()

        self.ok_button = QPushButton("✅ Tamam")
        self.ok_button.setMinimumWidth(120)
        self.ok_button.setMinimumHeight(35)
        self.ok_button.clicked.connect(self.accept)

        self.cancel_button = QPushButton("❌ İptal")
        self.cancel_button.setMinimumWidth(120)
        self.cancel_button.setMinimumHeight(35)
        self.cancel_button.clicked.connect(self.reject)

        button_layout.addWidget(self.ok_button)
        button_layout.addWidget(self.cancel_button)
        layout.addLayout(button_layout)

    def get_settings(self):
        """Dialog'dan ayarları al."""
        v_code = self.version_code_input.text().strip() or DEFAULT_VERSION_CODE
        v_name = self.version_name_input.text().strip() or DEFAULT_VERSION_NAME
        return {
            "retry_attempts": self.retry_spin.value(),
            "staggered_delay_ms": self.stagger_spin.value(),
            "request_timeout": float(self.timeout_spin.value()),
            "dns_prefetch": self.dns_checkbox.isChecked(),
            "check_status_before": self.precheck_checkbox.isChecked(),
            "check_status_after": self.postcheck_checkbox.isChecked(),
            "version_code": v_code,
            "version_name": v_name,
        }


class HyperOSUnlockerGUI(QMainWindow):
    """Ana pencere sınıfı - Copyright © 2026 SerdarOnline"""

    def __init__(self):
        super().__init__()
        check_author_integrity(gui_mode=True)
        self.worker = None
        self.token_fetcher = None
        self.optimize_thread = None
        self.status_thread = None
        self.ntp_sync_thread = None

        self.ntp_beijing_base = None
        self.ntp_monotonic_base = None
        self.ntp_source_info = "Yerel Saat"

        self.logger = SessionLogger("hyperosunlocker")
        self.log_file_path = self.logger.file_path
        self.advanced_settings = load_settings()

        self.init_ui()

        self.clock_timer = QTimer(self)
        self.clock_timer.timeout.connect(self.update_clocks)
        self.clock_timer.start(200)
        self.update_clocks()
        QTimer.singleShot(300, lambda: self.sync_ntp_clock(silent=True))

    def init_ui(self):
        self.setWindowTitle(f"🔓 {APP_NAME} v{APP_VERSION} - By SerdarOnline")
        self.setGeometry(100, 100, 920, 740)
        self.setStyleSheet(self.get_stylesheet())

        main_widget = QWidget()
        self.setCentralWidget(main_widget)
        main_layout = QVBoxLayout(main_widget)
        main_layout.setSpacing(14)
        main_layout.setContentsMargins(20, 20, 20, 20)

        # Kompakt Üst Başlık + Canlı Pekin & Türkiye Saatleri
        header_frame = QFrame()
        header_frame.setObjectName("headerBar")
        header_layout = QHBoxLayout(header_frame)
        header_layout.setContentsMargins(14, 10, 14, 10)
        header_layout.setSpacing(10)

        title_label = QLabel(f"🔓 {APP_NAME}")
        title_label.setObjectName("headerTitle")
        title_label.setAlignment(Qt.AlignVCenter | Qt.AlignLeft)
        header_layout.addWidget(title_label)

        header_layout.addStretch()

        self.beijing_clock_box = QFrame()
        self.beijing_clock_box.setObjectName("clockBox")
        self.beijing_clock_box.setToolTip("Pekin Saati (UTC+8) - Başlangıç senkronu bekleniyor")
        bj_layout = QVBoxLayout(self.beijing_clock_box)
        bj_layout.setContentsMargins(10, 4, 10, 4)
        bj_layout.setSpacing(1)
        bj_caption = QLabel("🇨🇳 PEKİN (UTC+8)")
        bj_caption.setObjectName("clockCaption")
        bj_caption.setAlignment(Qt.AlignCenter)
        self.beijing_clock_label = QLabel("--:--:--")
        self.beijing_clock_label.setObjectName("beijingClock")
        self.beijing_clock_label.setAlignment(Qt.AlignCenter)
        bj_layout.addWidget(bj_caption)
        bj_layout.addWidget(self.beijing_clock_label)
        header_layout.addWidget(self.beijing_clock_box)

        self.turkey_clock_box = QFrame()
        self.turkey_clock_box.setObjectName("clockBox")
        self.turkey_clock_box.setToolTip("Türkiye Saati (UTC+3) - Başlangıç senkronu bekleniyor")
        tr_layout = QVBoxLayout(self.turkey_clock_box)
        tr_layout.setContentsMargins(10, 4, 10, 4)
        tr_layout.setSpacing(1)
        tr_caption = QLabel("🇹🇷 TÜRKİYE (UTC+3)")
        tr_caption.setObjectName("clockCaption")
        tr_caption.setAlignment(Qt.AlignCenter)
        self.turkey_clock_label = QLabel("--:--:--")
        self.turkey_clock_label.setObjectName("turkeyClock")
        self.turkey_clock_label.setAlignment(Qt.AlignCenter)
        tr_layout.addWidget(tr_caption)
        tr_layout.addWidget(self.turkey_clock_label)
        header_layout.addWidget(self.turkey_clock_box)

        self.ntp_refresh_button = QPushButton("🔄")
        self.ntp_refresh_button.setObjectName("ntpRefreshButton")
        self.ntp_refresh_button.setFixedSize(36, 36)
        self.ntp_refresh_button.setToolTip("NTP sunucularını ölç ve saatleri senkronize et")
        self.ntp_refresh_button.clicked.connect(lambda: self.sync_ntp_clock(silent=False))
        header_layout.addWidget(self.ntp_refresh_button)

        main_layout.addWidget(header_frame)

        # Ayarlar Paneli
        settings_group = QGroupBox("⚙️ Ayarlar")
        settings_group.setObjectName("groupBox")
        settings_layout = QVBoxLayout()

        # Otomatik Token Al Butonu
        auto_token_layout = QHBoxLayout()
        self.auto_token_button = QPushButton("🔑 Otomatik Token ve User ID Al")
        self.auto_token_button.setObjectName("autoTokenButton")
        self.auto_token_button.setMinimumHeight(40)
        self.auto_token_button.clicked.connect(self.fetch_token_automatically)
        auto_token_layout.addWidget(self.auto_token_button)
        settings_layout.addLayout(auto_token_layout)

        # Token girişi
        token_layout = QHBoxLayout()
        token_label = QLabel("Token:")
        token_label.setMinimumWidth(110)
        self.token_input = QLineEdit()
        self.token_input.setPlaceholderText("new_bbs_serviceToken değerini buraya yapıştırın")
        token_layout.addWidget(token_label)
        token_layout.addWidget(self.token_input)
        settings_layout.addLayout(token_layout)

        # User ID girişi
        userid_layout = QHBoxLayout()
        userid_label = QLabel("User ID:")
        userid_label.setMinimumWidth(110)
        self.userid_input = QLineEdit()
        self.userid_input.setPlaceholderText("Kullanıcı ID'niz")
        userid_layout.addWidget(userid_label)
        userid_layout.addWidget(self.userid_input)
        settings_layout.addLayout(userid_layout)

        # Token & User ID kaydetme seçeneği
        creds_layout = QHBoxLayout()
        self.save_creds_checkbox = QCheckBox("💾 Token ve User ID'yi kaydet (settings.json)")
        self.save_creds_checkbox.setStyleSheet("color: #b8b8d1; font-size: 12px;")
        self.save_creds_checkbox.setChecked(bool(self.advanced_settings.get("save_credentials", False)))
        if self.save_creds_checkbox.isChecked():
            self.token_input.setText(str(self.advanced_settings.get("token", "")))
            self.userid_input.setText(str(self.advanced_settings.get("user_id", "")))
        creds_layout.addWidget(self.save_creds_checkbox)
        creds_layout.addStretch()
        settings_layout.addLayout(creds_layout)

        # Thread Count & Feedtime yan yana
        timing_row = QHBoxLayout()
        thread_label = QLabel("Thread Sayısı:")
        thread_label.setMinimumWidth(110)
        self.thread_spin = QSpinBox()
        self.thread_spin.setMinimum(1)
        self.thread_spin.setMaximum(50)
        self.thread_spin.setValue(int(self.advanced_settings.get("thread_count", 10)))

        feedtime_label = QLabel("Feedtime (ms):")
        feedtime_label.setMinimumWidth(100)
        self.feedtime_spin = QSpinBox()
        self.feedtime_spin.setMinimum(0)
        self.feedtime_spin.setMaximum(5000)
        self.feedtime_spin.setValue(int(self.advanced_settings.get("feedtime_ms", 450)))

        timing_row.addWidget(thread_label)
        timing_row.addWidget(self.thread_spin)
        timing_row.addSpacing(20)
        timing_row.addWidget(feedtime_label)
        timing_row.addWidget(self.feedtime_spin)
        timing_row.addStretch()
        settings_layout.addLayout(timing_row)

        # Otomatik Optimizasyon ve Durum Kontrolü Butonları
        tools_layout = QHBoxLayout()
        self.optimize_button = QPushButton("⚡ Otomatik Optimizasyon (Ping Testi)")
        self.optimize_button.setObjectName("optimizeButton")
        self.optimize_button.setMinimumHeight(36)
        self.optimize_button.setToolTip("5 örnekle ping ölçümü yapıp Feed Time ve Thread Aralığını otomatik ayarlar")
        self.optimize_button.clicked.connect(self.auto_optimize_settings)

        self.status_check_button = QPushButton("🔍 Durum Kontrol Et")
        self.status_check_button.setObjectName("statusCheckButton")
        self.status_check_button.setMinimumHeight(36)
        self.status_check_button.setToolTip("Token geçerliliğini ve hesap başvuru uygunluğunu kontrol eder")
        self.status_check_button.clicked.connect(self.check_account_status)

        tools_layout.addWidget(self.optimize_button)
        tools_layout.addWidget(self.status_check_button)
        settings_layout.addLayout(tools_layout)

        settings_group.setLayout(settings_layout)
        main_layout.addWidget(settings_group)

        # Gelişmiş Ayarlar Butonu
        advanced_button_layout = QHBoxLayout()
        self.advanced_button = QPushButton("🔧 Gelişmiş Ayarlar...")
        self.advanced_button.setObjectName("advancedButton")
        self.advanced_button.setMinimumHeight(38)
        self.advanced_button.clicked.connect(self.open_advanced_settings)
        advanced_button_layout.addWidget(self.advanced_button)
        main_layout.addLayout(advanced_button_layout)

        # Progress Bar
        self.progress_bar = QProgressBar()
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(True)
        main_layout.addWidget(self.progress_bar)

        # Log Alanı
        log_group = QGroupBox("📋 İşlem Günlüğü")
        log_group.setObjectName("groupBox")
        log_layout = QVBoxLayout()

        log_file_info = QLabel(f"📁 Loglar kaydediliyor: {os.path.basename(self.log_file_path)}")
        log_file_info.setStyleSheet("""
            QLabel {
                color: #00d2ff;
                font-size: 10px;
                padding: 2px;
                background: transparent;
            }
        """)
        log_file_info.setToolTip(self.log_file_path)
        log_layout.addWidget(log_file_info)

        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setMinimumHeight(230)
        log_layout.addWidget(self.log_text)

        log_group.setLayout(log_layout)
        main_layout.addWidget(log_group)

        # Kontrol Butonları
        button_layout = QHBoxLayout()

        self.start_button = QPushButton("🚀 Başlat")
        self.start_button.setObjectName("startButton")
        self.start_button.setMinimumHeight(45)
        self.start_button.clicked.connect(self.start_process)

        self.stop_button = QPushButton("⛔ Durdur")
        self.stop_button.setObjectName("stopButton")
        self.stop_button.setMinimumHeight(45)
        self.stop_button.setEnabled(False)
        self.stop_button.clicked.connect(self.stop_process)

        self.test_button = QPushButton("🧪 Test Et")
        self.test_button.setObjectName("testButton")
        self.test_button.setMinimumHeight(45)
        self.test_button.clicked.connect(self.test_process)

        self.clear_button = QPushButton("🗑️ Temizle")
        self.clear_button.setObjectName("clearButton")
        self.clear_button.setMinimumHeight(45)
        self.clear_button.clicked.connect(self.clear_log)

        button_layout.addWidget(self.start_button)
        button_layout.addWidget(self.stop_button)
        button_layout.addWidget(self.test_button)
        button_layout.addWidget(self.clear_button)

        main_layout.addLayout(button_layout)

        # Footer
        footer_frame = QFrame()
        footer_frame.setFrameShape(QFrame.NoFrame)
        footer_frame.setStyleSheet("""
            QFrame {
                background: transparent;
                border: none;
                padding: 0px;
                margin-top: 0px;
            }
        """)
        footer_layout = QHBoxLayout(footer_frame)
        footer_layout.setContentsMargins(5, 0, 5, 0)

        footer_icon = QLabel("🔐")
        footer_icon.setStyleSheet("font-size: 16px; background: transparent; border: none;")
        footer_layout.addWidget(footer_icon)

        copyright_label = QLabel(
            '© 2026 <a href="https://forum.miuiturkiye.net/uyeler/serdaronline.99036/" '
            'style="color: #00d2ff; text-decoration: none;">SerdarOnline</a> | '
            '<a href="https://forum.miuiturkiye.net/" '
            'style="color: #3a7bd5; text-decoration: none;">MiuiTürkiye</a>'
        )
        copyright_label.setOpenExternalLinks(True)
        copyright_label.setStyleSheet("""
            QLabel {
                color: #b0b3c1;
                font-size: 11px;
                background: transparent;
                border: none;
            }
        """)
        footer_layout.addWidget(copyright_label)
        footer_layout.addStretch()

        version_label = QLabel(f"v{APP_VERSION}")
        version_label.setStyleSheet("""
            QLabel {
                color: #3a7bd5;
                font-size: 10px;
                font-weight: bold;
                background: transparent;
                border: none;
            }
        """)
        footer_layout.addWidget(version_label)

        main_layout.addWidget(footer_frame)

        # Durum Çubuğu
        self.statusBar().showMessage(f"Hazır (v{APP_VERSION}) - By SerdarOnline")

        # System Tray Icon
        self.setup_tray_icon()

        # Başlangıç log mesajları
        self.add_log(f"🚀 Program başlatıldı - {APP_NAME} v{APP_VERSION}", "success")
        self.add_log(f"📁 Log dosyası: {self.log_file_path}", "info")
        self.add_log("ℹ️ Tüm işlem günlükleri otomatik olarak kaydediliyor", "info")

    def setup_tray_icon(self):
        """System tray icon'u kur."""
        icon_path = get_resource_path("xiaomi.ico")

        self.tray_icon = QSystemTrayIcon(self)
        if os.path.exists(icon_path):
            self.tray_icon.setIcon(QIcon(icon_path))
        self.tray_icon.setToolTip(f"{APP_NAME} v{APP_VERSION}")

        tray_menu = QMenu()
        show_action = QAction("Göster", self)
        show_action.triggered.connect(self.show_window)
        tray_menu.addAction(show_action)

        hide_action = QAction("Gizle", self)
        hide_action.triggered.connect(self.hide)
        tray_menu.addAction(hide_action)

        tray_menu.addSeparator()

        quit_action = QAction("Çıkış", self)
        quit_action.triggered.connect(self.quit_application)
        tray_menu.addAction(quit_action)

        self.tray_icon.setContextMenu(tray_menu)
        self.tray_icon.activated.connect(self.on_tray_icon_activated)
        self.tray_icon.show()

    def on_tray_icon_activated(self, reason):
        if reason == QSystemTrayIcon.DoubleClick:
            self.show_window()

    def show_window(self):
        self.show()
        self.activateWindow()
        self.raise_()

    def _collect_current_settings(self) -> dict:
        settings = dict(self.advanced_settings)
        settings["thread_count"] = self.thread_spin.value()
        settings["feedtime_ms"] = self.feedtime_spin.value()
        settings["save_credentials"] = self.save_creds_checkbox.isChecked()
        settings["token"] = self.token_input.text().strip() if settings["save_credentials"] else ""
        settings["user_id"] = self.userid_input.text().strip() if settings["save_credentials"] else ""
        return settings

    def _persist_settings(self):
        self.advanced_settings = self._collect_current_settings()
        save_settings(self.advanced_settings)

    def quit_application(self):
        """Aktif thread'leri durdur, ayarları kaydet ve uygulamayı tamamen kapat."""
        self._persist_settings()
        if hasattr(self, "clock_timer"):
            self.clock_timer.stop()

        if self.worker and self.worker.isRunning():
            self.worker.stop()
            self.worker.wait(3000)

        if self.token_fetcher and self.token_fetcher.isRunning():
            self.token_fetcher.stop()
            self.token_fetcher.wait(3000)

        if self.optimize_thread and self.optimize_thread.isRunning():
            self.optimize_thread.wait(2000)

        if self.status_thread and self.status_thread.isRunning():
            self.status_thread.wait(2000)

        if self.ntp_sync_thread and self.ntp_sync_thread.isRunning():
            self.ntp_sync_thread.wait(2000)

        self.logger.close("Program Kapandı")
        self.tray_icon.hide()
        QApplication.quit()

    def closeEvent(self, event):
        """Pencere kapatıldığında ayarları kaydedip tray'e küçült."""
        self._persist_settings()
        event.ignore()
        self.hide()
        self.tray_icon.showMessage(
            APP_NAME,
            "Program arka planda çalışmaya devam ediyor. Pencereyi açmak için simgeye çift tıklayın.",
            QSystemTrayIcon.Information,
            2000,
        )

    def get_stylesheet(self):
        """Premium Modern Tema - Dark Accent"""
        return """
            QMainWindow {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                                          stop:0 #1a1c2e, stop:1 #2d3250);
            }
            QFrame#headerBar {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                          stop:0 #3a7bd5, stop:1 #00d2ff);
                border-radius: 10px;
            }
            QLabel#headerTitle {
                font-size: 18px;
                font-weight: bold;
                color: white;
                letter-spacing: 1px;
                background: transparent;
                padding: 2px 4px;
            }
            QFrame#clockBox {
                background-color: rgba(13, 14, 26, 180);
                border: 1px solid rgba(255, 255, 255, 70);
                border-radius: 8px;
            }
            QLabel#clockCaption {
                font-size: 9px;
                font-weight: bold;
                color: #b8d8ff;
                letter-spacing: 0.5px;
                background: transparent;
            }
            QLabel#beijingClock {
                font-family: 'Consolas', 'Courier New', monospace;
                font-size: 15px;
                font-weight: bold;
                color: #00ffcc;
                background: transparent;
            }
            QLabel#turkeyClock {
                font-family: 'Consolas', 'Courier New', monospace;
                font-size: 15px;
                font-weight: bold;
                color: #ffd166;
                background: transparent;
            }
            QPushButton#ntpRefreshButton {
                background-color: rgba(13, 14, 26, 175);
                border: 1px solid rgba(255, 255, 255, 80);
                border-radius: 8px;
                padding: 0px;
                font-size: 15px;
                color: white;
            }
            QPushButton#ntpRefreshButton:hover {
                background-color: rgba(13, 14, 26, 225);
                border: 1px solid #ffffff;
            }
            QGroupBox {
                font-size: 15px;
                font-weight: bold;
                border: 2px solid #3d4463;
                border-radius: 12px;
                margin-top: 12px;
                padding-top: 15px;
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                                          stop:0 #252842, stop:1 #1e1f35);
            }
            QGroupBox::title {
                color: #00d2ff;
                subcontrol-origin: margin;
                left: 20px;
                padding: 0 8px;
                font-weight: 600;
            }
            QLineEdit, QSpinBox {
                padding: 9px 14px;
                border: 2px solid #3d4463;
                border-radius: 8px;
                background-color: #1e1f35;
                color: #e8e8e8;
                font-size: 13px;
                selection-background-color: #3a7bd5;
            }
            QSpinBox::up-button, QSpinBox::down-button {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                                          stop:0 #3d4463, stop:1 #2d3250);
                border: none;
                border-radius: 4px;
                width: 20px;
                margin: 3px;
            }
            QSpinBox::up-button:hover, QSpinBox::down-button:hover {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                                          stop:0 #4d5473, stop:1 #3d4260);
            }
            QSpinBox::up-arrow {
                image: none;
                border-left: 4px solid transparent;
                border-right: 4px solid transparent;
                border-bottom: 5px solid #00d2ff;
                width: 0;
                height: 0;
            }
            QSpinBox::down-arrow {
                image: none;
                border-left: 4px solid transparent;
                border-right: 4px solid transparent;
                border-top: 5px solid #00d2ff;
                width: 0;
                height: 0;
            }
            QLineEdit:focus, QSpinBox:focus {
                border: 2px solid #00d2ff;
                background-color: #252842;
            }
            QLabel {
                color: #b8b8d1;
                font-size: 13px;
                font-weight: 500;
            }
            QPushButton {
                border: none;
                border-radius: 8px;
                padding: 10px 20px;
                font-size: 14px;
                font-weight: bold;
                color: white;
            }
            QPushButton:disabled {
                background-color: #4a4c5e;
                color: #7a7a8a;
            }
            QPushButton#startButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                          stop:0 #0ba360, stop:1 #3cba92);
            }
            QPushButton#startButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                          stop:0 #0d9454, stop:1 #36a884);
            }
            QPushButton#stopButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                          stop:0 #eb3349, stop:1 #f45c43);
            }
            QPushButton#stopButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                          stop:0 #d42d3f, stop:1 #db4a39);
            }
            QPushButton#clearButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                          stop:0 #667eea, stop:1 #764ba2);
            }
            QPushButton#clearButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                          stop:0 #5568d3, stop:1 #643d8a);
            }
            QPushButton#autoTokenButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                          stop:0 #fa709a, stop:1 #fee140);
                color: #1a1c2e;
            }
            QPushButton#autoTokenButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                          stop:0 #e8608a, stop:1 #eed530);
            }
            QPushButton#advancedButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                          stop:0 #667eea, stop:1 #764ba2);
            }
            QPushButton#advancedButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                          stop:0 #556eda, stop:1 #663b92);
            }
            QPushButton#optimizeButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                          stop:0 #f093fb, stop:1 #f5576c);
            }
            QPushButton#optimizeButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                          stop:0 #e083eb, stop:1 #e5475c);
            }
            QPushButton#statusCheckButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                          stop:0 #3a7bd5, stop:1 #00d2ff);
            }
            QPushButton#statusCheckButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                          stop:0 #2a6bc5, stop:1 #00c2ef);
            }
            QPushButton#testButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                          stop:0 #ff9a56, stop:1 #ffce54);
                color: #1a1c2e;
            }
            QPushButton#testButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                          stop:0 #e88a46, stop:1 #e8be44);
            }
            QTextEdit {
                border: 2px solid #3d4463;
                border-radius: 8px;
                background-color: #0d0e1a;
                color: #e8e8e8;
                font-family: 'Consolas', 'Courier New', monospace;
                font-size: 12px;
                padding: 10px;
                selection-background-color: #3a7bd5;
            }
            QScrollBar:vertical {
                background: #1e1f35;
                width: 12px;
                border-radius: 6px;
                margin: 0px;
            }
            QScrollBar::handle:vertical {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                          stop:0 #3a7bd5, stop:1 #00d2ff);
                border-radius: 6px;
                min-height: 30px;
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                height: 0px;
            }
            QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
                background: none;
            }
            QProgressBar {
                border: 2px solid #3d4463;
                border-radius: 8px;
                text-align: center;
                background-color: #1e1f35;
                height: 30px;
                font-weight: bold;
                font-size: 13px;
                color: #e8e8e8;
            }
            QProgressBar::chunk {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                          stop:0 #3a7bd5, stop:1 #00d2ff);
                border-radius: 6px;
                margin: 2px;
            }
            QStatusBar {
                background-color: #1e1f35;
                color: #b8b8d1;
                border-top: 2px solid #3d4463;
                font-size: 12px;
            }
            QMessageBox {
                background-color: #252842;
            }
            QMessageBox QLabel {
                color: #e8e8e8;
                font-size: 13px;
            }
            QMessageBox QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                          stop:0 #3a7bd5, stop:1 #00d2ff);
                color: white;
                border: none;
                border-radius: 6px;
                padding: 8px 20px;
                font-size: 13px;
                font-weight: bold;
                min-width: 80px;
            }
        """

    def open_advanced_settings(self):
        """Gelişmiş ayarlar popup'ını aç."""
        dialog = AdvancedSettingsDialog(self, self.advanced_settings)
        if dialog.exec_() == QDialog.Accepted:
            self.advanced_settings.update(dialog.get_settings())
            self._persist_settings()
            self.add_log("✅ Gelişmiş ayarlar güncellendi ve kaydedildi", "success")

    def auto_optimize_settings(self):
        """Arka plan thread'i ile çoklu ping testi ve optimizasyon."""
        if self.optimize_thread and self.optimize_thread.isRunning():
            return

        self.optimize_button.setEnabled(False)
        self.optimize_button.setText("⏳ Ölçülüyor...")

        self.optimize_thread = OptimizeThread(self)
        self.optimize_thread.log_signal.connect(self.add_log)
        self.optimize_thread.result_signal.connect(self._on_optimize_result)
        self.optimize_thread.error_signal.connect(self._on_optimize_error)
        self.optimize_thread.finished.connect(self._on_optimize_finished)
        self.optimize_thread.start()

    def _on_optimize_result(self, payload: dict):
        stats = payload["stats"]
        feedtime_ms = payload["feedtime_ms"]
        stagger_ms = payload["stagger_ms"]
        quality = payload["quality"]

        self.feedtime_spin.setValue(feedtime_ms)
        self.advanced_settings["staggered_delay_ms"] = stagger_ms
        self._persist_settings()

        QMessageBox.information(
            self,
            "✨ Optimizasyon Tamamlandı",
            f"Bağlantı Kalitesi: {quality}\n"
            f"Medyan Ping: {stats['median_ms']:.0f}ms "
            f"(Min: {stats['min_ms']:.0f}ms / Maks: {stats['max_ms']:.0f}ms)\n\n"
            f"⚙️ Optimal Ayarlar:\n"
            f"Feed Time: {feedtime_ms}ms\n"
            f"Thread Aralığı: {stagger_ms}ms\n\n"
            "Bu ayarlar otomatik olarak uygulandı ve kaydedildi.",
        )

    def _on_optimize_error(self, error_msg: str):
        QMessageBox.warning(self, "Optimizasyon Hatası", error_msg)

    def _on_optimize_finished(self):
        self.optimize_button.setEnabled(True)
        self.optimize_button.setText("⚡ Otomatik Optimizasyon (Ping Testi)")

    def check_account_status(self):
        """Token ve hesap uygunluğunu arka planda kontrol et."""
        token = self.token_input.text().strip()
        user_id = self.userid_input.text().strip()
        if not token or not user_id:
            QMessageBox.warning(self, "Uyarı", "Lütfen Token ve User ID alanlarını doldurun!")
            return

        if self.status_thread and self.status_thread.isRunning():
            return

        self.status_check_button.setEnabled(False)
        self.status_check_button.setText("⏳ Kontrol ediliyor...")

        v_code = str(self.advanced_settings.get("version_code", DEFAULT_VERSION_CODE))
        v_name = str(self.advanced_settings.get("version_name", DEFAULT_VERSION_NAME))
        timeout = float(self.advanced_settings.get("request_timeout", 5.0))

        self.status_thread = StatusCheckThread(token, user_id, v_code, v_name, max(3.0, timeout), self)
        self.status_thread.log_signal.connect(self.add_log)
        self.status_thread.result_signal.connect(self._on_status_result)
        self.status_thread.finished.connect(self._on_status_finished)
        self.status_thread.start()

    def _on_status_result(self, result: dict):
        status = result.get("status")
        msg = result.get("message", "")
        if status in ("approved", "eligible"):
            QMessageBox.information(self, "✅ Durum Kontrolü", msg)
        elif status in ("cooldown_or_quota", "ineligible", "unknown"):
            QMessageBox.warning(self, "⚠️ Durum Kontrolü", msg)
        else:
            QMessageBox.critical(self, "❌ Durum Kontrolü", msg)

    def _on_status_finished(self):
        self.status_check_button.setEnabled(True)
        self.status_check_button.setText("🔍 Durum Kontrol Et")

    def update_clocks(self):
        """Üst bardaki canlı Pekin ve Türkiye saatlerini güncelle."""
        if self.ntp_beijing_base is not None and self.ntp_monotonic_base is not None:
            bj_now = current_beijing_time(self.ntp_beijing_base, self.ntp_monotonic_base)
            tr_now = current_turkey_time(self.ntp_beijing_base, self.ntp_monotonic_base)
        else:
            bj_now = datetime.now(BEIJING_TZ)
            tr_now = datetime.now(TURKEY_TZ)

        self.beijing_clock_label.setText(bj_now.strftime("%H:%M:%S"))
        self.turkey_clock_label.setText(tr_now.strftime("%H:%M:%S"))

    def sync_ntp_clock(self, silent: bool = False):
        """NTP sunucularının gecikmelerini ölç ve en hızlı sunucuya göre saatleri eşitle."""
        if self.ntp_sync_thread and self.ntp_sync_thread.isRunning():
            return

        self._ntp_silent = silent
        self.ntp_refresh_button.setEnabled(False)
        self.add_log("⏰ NTP sunucuları ölçülüyor...", "info")

        self.ntp_sync_thread = NtpSyncThread(self)
        self.ntp_sync_thread.log_signal.connect(self.add_log)
        self.ntp_sync_thread.synced_signal.connect(self._on_ntp_synced)
        self.ntp_sync_thread.error_signal.connect(self._on_ntp_sync_error)
        self.ntp_sync_thread.finished.connect(self._on_ntp_sync_finished)
        self.ntp_sync_thread.start()

    def _on_ntp_synced(self, start_beijing, start_monotonic, server, rtt_ms):
        self.ntp_beijing_base = start_beijing
        self.ntp_monotonic_base = start_monotonic
        self.ntp_source_info = f"{server} ({rtt_ms:.2f}ms)"
        tooltip = f"NTP Senkron: {self.ntp_source_info}"
        self.beijing_clock_box.setToolTip(f"Pekin Saati (UTC+8) | {tooltip}")
        self.turkey_clock_box.setToolTip(f"Türkiye Saati (UTC+3) | {tooltip}")
        self.update_clocks()

    def _on_ntp_sync_error(self, error_msg: str):
        if not getattr(self, "_ntp_silent", True):
            QMessageBox.warning(self, "NTP Hatası", error_msg)

    def _on_ntp_sync_finished(self):
        self.ntp_refresh_button.setEnabled(True)

    def add_log(self, message, log_type="info"):
        """Renkli log ekleme ve thread-safe dosyaya kaydetme."""
        timestamp = time.strftime("%H:%M:%S")
        color_map = {
            "info": "#17a2b8",
            "success": "#28a745",
            "warning": "#ffc107",
            "error": "#dc3545",
        }
        color = color_map.get(log_type, "#f8f9fa")
        escaped_msg = html.escape(str(message))
        self.log_text.append(f'<span style="color: {color};">[{timestamp}] {escaped_msg}</span>')

        scrollbar = self.log_text.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())

        self.logger.write(str(message), log_type)

    def _start_worker(self, test_mode: bool):
        token = self.token_input.text().strip()
        user_id = self.userid_input.text().strip()

        if not token or not user_id:
            QMessageBox.warning(self, "Uyarı", "Lütfen Token ve User ID alanlarını doldurun!")
            return

        self._persist_settings()
        thread_count = self.thread_spin.value()
        feedtime_ms = self.feedtime_spin.value()

        self.start_button.setEnabled(False)
        self.test_button.setEnabled(False)
        self.stop_button.setEnabled(True)
        self.progress_bar.setValue(0)
        self.statusBar().showMessage("Test işlemi başlatıldı..." if test_mode else "İşlem başlatıldı...")

        if not test_mode:
            self.add_log("🚀 Zamanlanmış başvuru işlemi başlatılıyor...", "info")

        self.worker = WorkerThread(
            token=token,
            user_id=user_id,
            thread_count=thread_count,
            feedtime_ms=feedtime_ms,
            test_mode=test_mode,
            advanced_settings=self.advanced_settings,
        )
        self.worker.log_signal.connect(self.add_log)
        self.worker.progress_signal.connect(self.progress_bar.setValue)
        self.worker.ntp_synced_signal.connect(self._on_ntp_synced)
        self.worker.finished_signal.connect(self.on_process_finished)
        self.worker.start()

    def start_process(self):
        self._start_worker(test_mode=False)

    def test_process(self):
        self._start_worker(test_mode=True)

    def stop_process(self):
        if self.worker and self.worker.isRunning():
            self.add_log("⛔ İşlem durduruluyor...", "warning")
            self.stop_button.setEnabled(False)
            self.worker.stop()
            self.worker.wait(5000)
            self.start_button.setEnabled(True)
            self.test_button.setEnabled(True)
            self.statusBar().showMessage("İşlem durduruldu")

    def on_process_finished(self, success, message):
        """İşlem tamamlandığında butonları sıfırla ve sonucu göster."""
        self.start_button.setEnabled(True)
        self.stop_button.setEnabled(False)
        self.test_button.setEnabled(True)

        if success:
            self.statusBar().showMessage("İşlem başarıyla tamamlandı!")
            QMessageBox.information(self, "🎉 Başarılı", message)
        else:
            self.statusBar().showMessage(message)
            QMessageBox.information(self, "ℹ️ İşlem Sonucu", message)

    def clear_log(self):
        self.log_text.clear()
        self.progress_bar.setValue(0)
        self.logger.write_separator("LOG TEMİZLENDİ - Yeni Oturum Başladı")
        self.add_log("Log ekranı temizlendi", "info")

    def fetch_token_automatically(self):
        if self.token_fetcher and self.token_fetcher.isRunning():
            return

        self.auto_token_button.setEnabled(False)
        self.add_log("🔍 Otomatik token alma işlemi başlatılıyor...", "info")

        self.token_fetcher = TokenFetcherThread(self)
        self.token_fetcher.log_signal.connect(self.add_log)
        self.token_fetcher.success_signal.connect(self.on_token_fetched)
        self.token_fetcher.error_signal.connect(self.on_token_fetch_error)
        self.token_fetcher.finished.connect(lambda: self.auto_token_button.setEnabled(True))
        self.token_fetcher.start()

    def on_token_fetched(self, token, user_id):
        self.token_input.setText(token)
        self.userid_input.setText(user_id)
        self._persist_settings()
        self.add_log("✅ Token ve User ID otomatik olarak alındı!", "success")
        QMessageBox.information(self, "Başarılı", "Token ve User ID başarıyla alındı!")

    def on_token_fetch_error(self, error_msg):
        QMessageBox.warning(self, "Hata", error_msg)


def main():
    check_author_integrity(gui_mode=True)

    # Qt plugin path'i ayarla
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        qt_plugin_path = os.path.join(sys._MEIPASS, "PyQt5", "Qt5", "plugins")
        if os.path.exists(qt_plugin_path):
            os.environ["QT_QPA_PLATFORM_PLUGIN_PATH"] = qt_plugin_path
    else:
        python_dir = os.path.dirname(sys.executable)
        possible_paths = [
            os.path.join(python_dir, "Lib", "site-packages", "PyQt5", "Qt5", "plugins"),
            os.path.join(os.path.dirname(__file__), ".venv", "Lib", "site-packages", "PyQt5", "Qt5", "plugins"),
        ]
        try:
            import site

            for sp in site.getsitepackages():
                possible_paths.append(os.path.join(sp, "PyQt5", "Qt5", "plugins"))
        except Exception:
            pass

        for qt_plugin_path in possible_paths:
            if os.path.exists(qt_plugin_path):
                os.environ["QT_QPA_PLATFORM_PLUGIN_PATH"] = qt_plugin_path
                break

    if sys.platform == "win32":
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("hyperosunlocker.app.2.0")

    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)

    app = QApplication(sys.argv)

    icon_path = get_resource_path("xiaomi.ico")
    if os.path.exists(icon_path):
        app.setWindowIcon(QIcon(icon_path))

    app.setFont(QFont("Segoe UI", 10))

    # Splash screen
    logo_path = get_resource_path("forum_logo.png")
    if os.path.exists(logo_path):
        pixmap = QPixmap(logo_path)
        if pixmap.width() > 400 or pixmap.height() > 400:
            pixmap = pixmap.scaled(400, 400, Qt.KeepAspectRatio, Qt.SmoothTransformation)

        splash = QSplashScreen(pixmap, Qt.WindowStaysOnTopHint)
        splash.setStyleSheet("""
            QSplashScreen {
                background-color: #1a1c2e;
                border: 3px solid #3a7bd5;
                border-radius: 15px;
            }
        """)
        splash.show()
        splash.showMessage(
            "\n\n\n\n\n\n\n\n\n\n"
            f"{APP_NAME} v{APP_VERSION}\n"
            "━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
            "Yazar: SerdarOnline\n"
            "Forum: MiuiTürkiye\n\n"
            "Yükleniyor...",
            Qt.AlignCenter | Qt.AlignBottom,
            Qt.white,
        )
        app.processEvents()

        window = HyperOSUnlockerGUI()
        QTimer.singleShot(2500, splash.close)
        QTimer.singleShot(2500, window.show)
    else:
        window = HyperOSUnlockerGUI()
        window.show()

    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
