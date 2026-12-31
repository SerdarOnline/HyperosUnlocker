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
import subprocess
import sys
import threading
import time
import webbrowser
from datetime import datetime, timedelta

from PyQt5.QtCore import Qt, QThread, QTimer, pyqtSignal
from PyQt5.QtGui import QFont, QIcon, QPixmap
from PyQt5.QtWidgets import (
    QAction,
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QSplashScreen,
    QSplitter,
    QSystemTrayIcon,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)
from selenium.common.exceptions import InvalidSessionIdException, NoSuchWindowException
from selenium.webdriver.chrome.options import Options as ChromeOptions
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.webdriver import WebDriver as ChromeWebDriver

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
    analyze_attack_timing,
    build_headers,
    check_author_integrity,
    check_github_update,
    check_unlock_status,
    create_http_pool,
    current_beijing_time,
    current_turkey_time,
    delete_profile,
    generate_device_id,
    get_app_dir,
    get_profile_by_name,
    get_resource_path,
    get_user_agents,
    load_settings,
    mask_sensitive_text,
    measure_ping_samples,
    next_beijing_midnight,
    parse_apply_response,
    prefetch_dns,
    recommend_timing,
    save_settings,
    sync_beijing_time,
    upsert_profile,
)
from fastboot_unlock import (
    CLIENT_VERSION,
    REGION_DOMAINS,
    adb_reboot,
    adb_restart_server,
    check_device_clear,
    check_windows_usb_drivers,
    compute_wait_until_utc,
    detect_account_region,
    detect_connected_device_quick,
    download_usb_driver,
    ensure_adb,
    ensure_fastboot,
    exchange_passtoken_for_unlock_service,
    execute_fastboot_unlock,
    fastboot_reboot,
    find_adb,
    find_fastboot,
    find_mi_usb_driver_exe,
    find_usb_driver_inf,
    format_wait_remaining,
    get_fastboot_diagnostics,
    get_tools_dir,
    install_usb_driver,
    parse_wait_hours,
    request_unlock_encrypt_data,
    run_mi_usb_driver_exe,
    scan_adb_device,
    scan_fastboot_device,
)
from i18n import tr as i18n_tr


def _create_chrome_driver(log_signal, options):
    """Önce Selenium Manager ile, başarısız olursa varsa webdriver-manager ile Chrome başlat."""
    try:
        log_signal.emit("🔄 ChromeDriver hazırlanıyor (Selenium Manager)...", "info")
        return ChromeWebDriver(options=options)
    except Exception as sm_error:
        try:
            from webdriver_manager.chrome import ChromeDriverManager
        except ImportError:
            raise sm_error

        log_signal.emit(
            f"⚠️ Selenium Manager başarısız, webdriver-manager deneniyor: {str(sm_error)[:120]}",
            "warning",
        )
        driver_path = ChromeDriverManager().install()
        return ChromeWebDriver(service=Service(driver_path), options=options)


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
        return _create_chrome_driver(self.log_signal, options)

    def run(self):
        driver = None
        try:
            self.log_signal.emit("🌐 Tarayıcı açılıyor...", "info")

            options = ChromeOptions()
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


class FastbootLoginThread(QThread):
    """Xiaomi unlockApi için tarayıcı üzerinden passToken ve oturum alan thread."""

    log_signal = pyqtSignal(str, str)
    success_signal = pyqtSignal(dict)
    error_signal = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        check_author_integrity(gui_mode=True)
        self._stop_event = threading.Event()

    def stop(self):
        self._stop_event.set()

    def _collect_all_cookies(self, driver) -> list:
        try:
            cdp_res = driver.execute_cdp_cmd("Network.getAllCookies", {})
            cookies = cdp_res.get("cookies") if isinstance(cdp_res, dict) else None
            if cookies:
                return cookies
        except Exception:
            pass
        return driver.get_cookies()

    def run(self):
        driver = None
        try:
            self.log_signal.emit("🌐 Mi Hesabı giriş tarayıcısı açılıyor (unlockApi)...", "info")
            options = ChromeOptions()
            options.add_argument("--start-maximized")
            options.add_argument("--disable-blink-features=AutomationControlled")
            options.add_argument("--disable-dev-shm-usage")
            options.add_argument("--no-sandbox")
            options.add_experimental_option("excludeSwitches", ["enable-logging", "enable-automation"])
            options.add_experimental_option("useAutomationExtension", False)

            driver = _create_chrome_driver(self.log_signal, options)
            driver.get("https://account.xiaomi.com/pass/serviceLogin?sid=unlockApi&checkSafeAddress=true")
            self.log_signal.emit("✅ Tarayıcı açıldı. Lütfen Xiaomi hesabınıza giriş yapın...", "warning")

            pass_token = None
            user_id = None
            device_id = None
            wait_count = 0
            max_wait = 300

            while wait_count < max_wait and not self._stop_event.is_set():
                try:
                    if not driver.window_handles:
                        msg = "Tarayıcı penceresi kapatıldı, giriş iptal edildi."
                        self.log_signal.emit(f"ℹ️ {msg}", "warning")
                        self.error_signal.emit(msg)
                        return

                    for cookie in self._collect_all_cookies(driver):
                        name = cookie.get("name")
                        val = cookie.get("value")
                        if not val:
                            continue
                        if name == "passToken":
                            pass_token = val
                        elif name == "userId":
                            user_id = val
                        elif name == "deviceId" and not device_id:
                            device_id = val

                    if pass_token and user_id:
                        self.log_signal.emit("✅ passToken ve userId yakalandı, bölge doğrulanıyor...", "success")
                        break

                except (InvalidSessionIdException, NoSuchWindowException):
                    msg = "Tarayıcı penceresi kapatıldı, giriş iptal edildi."
                    self.log_signal.emit(f"ℹ️ {msg}", "warning")
                    self.error_signal.emit(msg)
                    return
                except Exception as e:
                    err_lower = str(e).lower()
                    if any(k in err_lower for k in ("no such window", "target window already closed", "invalid session")):
                        msg = "Tarayıcı penceresi kapatıldı, giriş iptal edildi."
                        self.log_signal.emit(f"ℹ️ {msg}", "warning")
                        self.error_signal.emit(msg)
                        return

                self._stop_event.wait(1.5)
                wait_count += 1.5

            if self._stop_event.is_set():
                self.log_signal.emit("⛔ Giriş işlemi durduruldu.", "warning")
                return

            if not pass_token or not user_id:
                msg = "passToken veya userId zaman aşımında alınamadı."
                self.log_signal.emit(f"❌ {msg}", "error")
                self.error_signal.emit(msg)
                return

            region_code, zone = detect_account_region(pass_token, user_id, device_id or "")
            self.log_signal.emit(
                f"🌍 Hesap Bölgesi: {region_code or 'Bilinmiyor'} ➔ Sunucu: {zone}",
                "info",
            )

            service = exchange_passtoken_for_unlock_service(pass_token, user_id, device_id or "")
            if not service.get("ok"):
                err = service.get("error", "unlockApi oturumu kurulamadı.")
                self.log_signal.emit(f"❌ {err}", "error")
                self.error_signal.emit(err)
                return

            self.log_signal.emit("✅ Fastboot unlockApi oturumu başarıyla kuruldu!", "success")
            self.success_signal.emit(
                {
                    "pass_token": pass_token,
                    "user_id": service["userId"],
                    "device_id": service["deviceId"],
                    "region_code": region_code,
                    "zone": zone,
                    "service": service,
                }
            )
        except Exception as e:
            msg = f"Fastboot giriş hatası: {e}"
            self.log_signal.emit(f"❌ {msg}", "error")
            self.error_signal.emit(msg)
        finally:
            if driver is not None:
                try:
                    driver.quit()
                except Exception:
                    pass


class FastbootSetupThread(QThread):
    """Android platform-tools (fastboot) aracını kontrol eden veya indiren thread."""

    log_signal = pyqtSignal(str, str)
    ready_signal = pyqtSignal(str)
    error_signal = pyqtSignal(str)

    def run(self):
        try:
            path = ensure_fastboot(on_log=lambda m, lvl: self.log_signal.emit(m, lvl))
            self.log_signal.emit(f"✅ Fastboot konumu: {path}", "success")
            self.ready_signal.emit(path)
        except Exception as e:
            msg = f"Fastboot kurulum hatası: {e}"
            self.log_signal.emit(f"❌ {msg}", "error")
            self.error_signal.emit(msg)


class FastbootScanThread(QThread):
    """Fastboot modundaki cihazı tarayan thread."""

    log_signal = pyqtSignal(str, str)
    result_signal = pyqtSignal(dict)
    error_signal = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._stop_event = threading.Event()

    def stop(self):
        self._stop_event.set()

    def run(self):
        try:
            self.log_signal.emit("📱 Fastboot cihazı aranıyor...", "info")
            fastboot_cmd = ensure_fastboot(on_log=lambda m, lvl: self.log_signal.emit(m, lvl))
            res = scan_fastboot_device(fastboot_cmd, stop_event=self._stop_event)
            if not res.get("ok"):
                err = res.get("error", "Cihaz taranamadı.")
                self.log_signal.emit(f"❌ {err}", "error")
                self.error_signal.emit(err)
                return

            res["fastboot_cmd"] = fastboot_cmd
            self.log_signal.emit(
                f"✅ Cihaz bulundu! Seri: {res['serial']} | Kod Adı: {res['product']} | Kilit Açık mı: {res['unlocked']}",
                "success",
            )
            self.result_signal.emit(res)
        except Exception as e:
            msg = f"Cihaz tarama hatası: {e}"
            self.log_signal.emit(f"❌ {msg}", "error")
            self.error_signal.emit(msg)


class FastbootPrepareThread(QThread):
    """Kilit açma öncesi oturum, cihaz tarama ve veri silme bilgisini hazırlayan thread."""

    log_signal = pyqtSignal(str, str)
    prepared_signal = pyqtSignal(dict)
    error_signal = pyqtSignal(str)

    def __init__(self, pass_token, user_id, device_id, zone, service_session=None, parent=None):
        super().__init__(parent)
        check_author_integrity(gui_mode=True)
        self.pass_token = pass_token
        self.user_id = user_id
        self.device_id = device_id
        self.zone = zone
        self.service_session = service_session
        self._stop_event = threading.Event()

    def stop(self):
        self._stop_event.set()

    def run(self):
        try:
            fastboot_cmd = ensure_fastboot(on_log=lambda m, lvl: self.log_signal.emit(m, lvl))
            if self._stop_event.is_set():
                self.error_signal.emit("Fastboot hazırlığı kullanıcı tarafından iptal edildi.")
                return

            service = self.service_session
            if not service or not service.get("ok"):
                self.log_signal.emit("🔑 unlockApi servis oturumu yenileniyor...", "info")
                service = exchange_passtoken_for_unlock_service(
                    self.pass_token, self.user_id, self.device_id
                )
                if not service.get("ok"):
                    err = service.get("error", "Oturum kurulamadı.")
                    self.log_signal.emit(f"❌ {err}", "error")
                    self.error_signal.emit(err)
                    return

            if self._stop_event.is_set():
                self.error_signal.emit("Fastboot hazırlığı kullanıcı tarafından iptal edildi.")
                return

            self.log_signal.emit("📱 Fastboot cihaz bilgileri okunuyor...", "info")
            device = scan_fastboot_device(fastboot_cmd, stop_event=self._stop_event)
            if not device.get("ok"):
                err = device.get("error", "Fastboot cihazı okunamadı.")
                self.log_signal.emit(f"❌ {err}", "error")
                self.error_signal.emit(err)
                return

            domain = REGION_DOMAINS.get(self.zone, REGION_DOMAINS["Singapore"])
            self.log_signal.emit(
                f"🌐 Sunucu ({self.zone}) üzerinden cihaz silme durumu sorgulanıyor ({device['product']})...",
                "info",
            )
            clear_info = check_device_clear(
                domain=domain,
                ssecurity=service["ssecurity"],
                cookies=service["cookies"],
                product=device["product"],
            )
            if not clear_info.get("ok"):
                err = clear_info.get("error", "Cihaz bilgisi sunucudan doğrulanamadı.")
                self.log_signal.emit(f"❌ {err}", "error")
                self.error_signal.emit(err)
                return

            device["fastboot_cmd"] = fastboot_cmd
            self.prepared_signal.emit(
                {
                    "fastboot_cmd": fastboot_cmd,
                    "domain": domain,
                    "zone": self.zone,
                    "service": service,
                    "device": device,
                    "clear_info": clear_info,
                }
            )
        except Exception as e:
            msg = f"Hazırlık hatası: {e}"
            self.log_signal.emit(f"❌ {msg}", "error")
            self.error_signal.emit(msg)


class FastbootExecuteThread(QThread):
    """Kullanıcı onayı sonrası /api/v3/ahaUnlock ve fastboot oem unlock yürüten thread."""

    log_signal = pyqtSignal(str, str)
    finished_signal = pyqtSignal(bool, str)
    wait_required_signal = pyqtSignal(int, str, str)  # hours, product, desc_en

    def __init__(self, payload: dict, client_version: str = CLIENT_VERSION, parent=None):
        super().__init__(parent)
        check_author_integrity(gui_mode=True)
        self.payload = payload
        self.client_version = client_version

    def run(self):
        try:
            service = self.payload["service"]
            device = self.payload["device"]
            domain = self.payload["domain"]
            fastboot_cmd = self.payload["fastboot_cmd"]

            self.log_signal.emit("🔐 Xiaomi sunucusundan imzalı encryptData isteniyor...", "info")
            res = request_unlock_encrypt_data(
                domain=domain,
                ssecurity=service["ssecurity"],
                cookies=service["cookies"],
                device_id=service["deviceId"],
                user_id=service["userId"],
                product=device["product"],
                device_token=device["token"],
                client_version=self.client_version,
            )
            if not res.get("ok"):
                msg = res.get("message", "Sunucu kilit açma izni vermedi.")
                self.log_signal.emit(f"❌ {msg}", "error")
                if res.get("code") == 20036:
                    hours = parse_wait_hours(res.get("desc_en", ""))
                    if hours:
                        self.wait_required_signal.emit(hours, device["product"], res.get("desc_en", ""))
                self.finished_signal.emit(False, msg)
                return

            self.log_signal.emit("✅ İmzalı encryptData alındı! Cihaza uygulanıyor...", "success")
            exec_res = execute_fastboot_unlock(
                fastboot_cmd=fastboot_cmd,
                encrypt_data_hex=res["encrypt_data"],
                on_log=lambda m, lvl: self.log_signal.emit(m, lvl),
            )
            if not exec_res.get("ok"):
                err = exec_res.get("error", "Fastboot kilit açma başarısız oldu.")
                self.log_signal.emit(f"❌ {err}", "error")
                self.finished_signal.emit(False, err)
                return

            success_msg = (
                f"🎉 {device['product']} cihazının bootloader kilidi başarıyla açıldı!\n"
                "Cihaz yeniden başlatılacaktır."
            )
            self.log_signal.emit(success_msg, "success")
            self.finished_signal.emit(True, success_msg)
        except Exception as e:
            msg = f"Kilit açma hatası: {e}"
            self.log_signal.emit(f"❌ {msg}", "error")
            self.finished_signal.emit(False, msg)


class DriverInstallThread(QThread):
    """Xiaomi resmi USB Driver paketini tools/xiaomi_driver/ içine indirip kuran thread."""

    log_signal = pyqtSignal(str, str)
    finished_signal = pyqtSignal(bool, str, str)  # success, message, inf_path

    def __init__(self, run_exe: bool = False, parent=None):
        super().__init__(parent)
        self.run_exe = run_exe

    def run(self):
        inf_path = find_usb_driver_inf() or ""
        try:
            if not inf_path or (self.run_exe and not find_mi_usb_driver_exe()):
                inf_path = download_usb_driver(on_log=lambda m, lvl: self.log_signal.emit(m, lvl))
            else:
                self.log_signal.emit(f"ℹ️ Xiaomi USB Driver zaten mevcut: {inf_path}", "info")

            if self.run_exe:
                exe_path = find_mi_usb_driver_exe()
                if not exe_path:
                    err = "MiUsbDriver.exe tools/xiaomi_driver/ içinde bulunamadı."
                    self.log_signal.emit(f"❌ {err}", "error")
                    self.finished_signal.emit(False, err, inf_path)
                    return
                res = run_mi_usb_driver_exe(exe_path)
            else:
                res = install_usb_driver(inf_path, on_log=lambda m, lvl: self.log_signal.emit(m, lvl))

            if not res.get("ok"):
                err = res.get("error", "Sürücü kurulumu başarısız.")
                self.log_signal.emit(f"❌ {err}", "error")
                self.finished_signal.emit(False, err, inf_path)
                return

            out_msg = res.get("output", "Xiaomi USB Driver kuruldu.")
            self.log_signal.emit(f"✅ {out_msg}", "success")
            self.finished_signal.emit(True, out_msg, inf_path)
        except Exception as e:
            msg = f"Xiaomi USB Sürücü hatası: {e}"
            self.log_signal.emit(f"❌ {msg}", "error")
            self.finished_signal.emit(False, msg, inf_path)


class FastbootRebootThread(QThread):
    """Fastboot modundaki cihazı yeniden başlatan thread."""

    log_signal = pyqtSignal(str, str)
    finished_signal = pyqtSignal(bool, str)

    def __init__(self, mode: str = "", parent=None):
        super().__init__(parent)
        self.mode = mode

    def run(self):
        try:
            fastboot_cmd = ensure_fastboot(on_log=lambda m, lvl: self.log_signal.emit(m, lvl))
            self.log_signal.emit("🔄 Fastboot cihazı yeniden başlatılıyor...", "info")
            res = fastboot_reboot(fastboot_cmd, mode=self.mode)
            if not res.get("ok"):
                err = res.get("error", "Yeniden başlatma başarısız.")
                self.log_signal.emit(f"❌ {err}", "error")
                self.finished_signal.emit(False, err)
                return
            self.log_signal.emit("✅ Fastboot yeniden başlatma komutu gönderildi.", "success")
            self.finished_signal.emit(True, "Cihaz yeniden başlatıldı.")
        except Exception as e:
            msg = f"Fastboot reboot hatası: {e}"
            self.log_signal.emit(f"❌ {msg}", "error")
            self.finished_signal.emit(False, msg)


class AdbActionThread(QThread):
    """ADB tarama, yeniden başlatma ve sunucu yenileme işlemlerini yürüten thread."""

    log_signal = pyqtSignal(str, str)
    scan_result_signal = pyqtSignal(dict)
    action_finished_signal = pyqtSignal(bool, str)

    def __init__(self, action: str, parent=None):
        super().__init__(parent)
        self.action = action

    def run(self):
        try:
            adb_cmd = ensure_adb(on_log=lambda m, lvl: self.log_signal.emit(m, lvl))
            if self.action == "scan":
                self.log_signal.emit("🔍 ADB cihazı taranıyor...", "info")
                res = scan_adb_device(adb_cmd)
                if not res.get("ok"):
                    err = res.get("error", "ADB cihazı bulunamadı.")
                    self.log_signal.emit(f"❌ {err}", "error")
                    self.action_finished_signal.emit(False, err)
                    return
                self.log_signal.emit(
                    f"✅ ADB Cihaz: {res['model']} ({res['device']}) | Android {res['android']} | "
                    f"Sürüm: {res['os_version']} | Kilit: {res['locked']}",
                    "success",
                )
                self.scan_result_signal.emit(res)
                self.action_finished_signal.emit(True, "ADB cihaz bilgileri okundu.")
                return

            if self.action == "restart_server":
                self.log_signal.emit("🔌 ADB sunucusu yeniden başlatılıyor...", "info")
                res = adb_restart_server(adb_cmd)
                if not res.get("ok"):
                    err = res.get("error", "ADB sunucu yenileme başarısız.")
                    self.log_signal.emit(f"❌ {err}", "error")
                    self.action_finished_signal.emit(False, err)
                    return
                msg = res.get("output", "ADB sunucusu yenilendi.")
                self.log_signal.emit(f"✅ {msg}", "success")
                self.action_finished_signal.emit(True, msg)
                return

            mode_map = {
                "reboot": ("", "Cihaz normal modda yeniden başlatılıyor..."),
                "reboot_bootloader": ("bootloader", "Cihaz Fastboot (Bootloader) moduna alınıyor..."),
                "reboot_recovery": ("recovery", "Cihaz Recovery moduna alınıyor..."),
            }
            mode, desc = mode_map.get(self.action, ("", "Cihaz yeniden başlatılıyor..."))
            self.log_signal.emit(f"⚡ {desc}", "info")
            res = adb_reboot(adb_cmd, mode=mode)
            if not res.get("ok"):
                err = res.get("error", "ADB yeniden başlatma başarısız.")
                self.log_signal.emit(f"❌ {err}", "error")
                self.action_finished_signal.emit(False, err)
                return

            done_msg = f"Komut gönderildi ({self.action})."
            self.log_signal.emit(f"✅ {done_msg}", "success")
            self.action_finished_signal.emit(True, done_msg)
        except Exception as e:
            msg = f"ADB işlem hatası: {e}"
            self.log_signal.emit(f"❌ {msg}", "error")
            self.action_finished_signal.emit(False, msg)


class UsbMonitorThread(QThread):
    """Yerel ADB/Fastboot ile bağlı USB cihazını sessizce yoklayan thread."""

    result_signal = pyqtSignal(dict)

    def run(self):
        try:
            res = detect_connected_device_quick(timeout=2.0)
        except Exception:
            res = {"mode": "none", "serial": "", "state": "", "count": 0}
        self.result_signal.emit(res)


class FastbootDiagThread(QThread):
    """Fastboot cihazı için ayrıntılı getvar teşhisi çalıştıran thread."""

    log_signal = pyqtSignal(str, str)
    result_signal = pyqtSignal(dict)
    error_signal = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._stop_event = threading.Event()

    def stop(self):
        self._stop_event.set()

    def run(self):
        try:
            self.log_signal.emit("🔎 Fastboot cihaz teşhisi (getvar) başlatılıyor...", "info")
            fastboot_cmd = ensure_fastboot(on_log=lambda m, lvl: self.log_signal.emit(m, lvl))
            res = get_fastboot_diagnostics(fastboot_cmd, stop_event=self._stop_event)
            if not res.get("ok"):
                err = res.get("error", "Fastboot teşhis başarısız.")
                self.log_signal.emit(f"❌ {err}", "error")
                self.error_signal.emit(err)
                return

            v = res["vars"]
            self.log_signal.emit(
                f"🩺 Teşhis [{res['serial']}]: product={v.get('product')} | "
                f"unlocked={v.get('unlocked')} | slot={v.get('current-slot')} | "
                f"anti={v.get('anti')} | secure={v.get('secure')}",
                "success",
            )
            self.result_signal.emit(res)
        except Exception as e:
            msg = f"Fastboot teşhis hatası: {e}"
            self.log_signal.emit(f"❌ {msg}", "error")
            self.error_signal.emit(msg)


class DriverDiagThread(QThread):
    """Windows PnP üzerinden Android/Xiaomi USB sürücü durumunu denetleyen thread."""

    log_signal = pyqtSignal(str, str)
    result_signal = pyqtSignal(dict)
    error_signal = pyqtSignal(str)

    def run(self):
        try:
            self.log_signal.emit("🩺 Windows USB sürücü teşhisi çalıştırılıyor (Get-PnpDevice)...", "info")
            res = check_windows_usb_drivers()
            if not res.get("ok"):
                err = res.get("error", "Sürücü teşhisi başarısız.")
                self.log_signal.emit(f"❌ {err}", "error")
                self.error_signal.emit(err)
                return
            self.result_signal.emit(res)
        except Exception as e:
            msg = f"Sürücü teşhis hatası: {e}"
            self.log_signal.emit(f"❌ {msg}", "error")
            self.error_signal.emit(msg)


class UpdateCheckThread(QThread):
    """GitHub Releases API üzerinden yeni sürüm kontrolü yapan thread."""

    result_signal = pyqtSignal(dict)

    def __init__(self, repo: str, parent=None):
        super().__init__(parent)
        self.repo = repo

    def run(self):
        res = check_github_update(self.repo, APP_VERSION)
        self.result_signal.emit(res)


class WorkerThread(QThread):
    """Arka planda çalışan ana başvuru thread'i - By SerdarOnline"""

    log_signal = pyqtSignal(str, str)
    progress_signal = pyqtSignal(int)
    ntp_synced_signal = pyqtSignal(object, float, str, float)
    analysis_signal = pyqtSignal(dict)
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
        self._timing_lock = threading.Lock()
        self._timing_records = []
        self._ntp_base = None
        self._target_time = None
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
            sent_bj = (
                current_beijing_time(*self._ntp_base)
                if self._ntp_base is not None
                else datetime.now(BEIJING_TZ)
            )
            perf_before = time.perf_counter()
            resp = self.http.request("POST", UNLOCK_URL, headers=headers, body=body, timeout=timeout_val)
            rtt_ms = (time.perf_counter() - perf_before) * 1000.0
            server_date = resp.headers.get("Date", "Bilinmiyor")
            with self._timing_lock:
                self._timing_records.append(
                    {
                        "thread_id": thread_id,
                        "rtt_ms": rtt_ms,
                        "sent_beijing": sent_bj,
                        "server_date_raw": server_date,
                    }
                )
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

        with self._timing_lock:
            records_snapshot = list(self._timing_records)
        analysis = analyze_attack_timing(records_snapshot, self._target_time, self.feedtime_ms)
        if analysis:
            self.log_signal.emit(
                f"📊 Sapma Analizi: {analysis['sample_count']} yanıt | Medyan RTT: {analysis['median_rtt_ms']:.0f}ms | "
                f"Sunucu Saatleri: {analysis['first_server_time']} ~ {analysis['last_server_time']} | "
                f"Önerilen Feedtime: {analysis['recommended_feedtime_ms']}ms",
                "info",
            )
            self.analysis_signal.emit(analysis)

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
                self._ntp_base = (start_beijing, start_monotonic)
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
            self._target_time = target_time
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

    def __init__(self, parent=None, current_settings=None, lang="tr"):
        super().__init__(parent)
        check_author_integrity(gui_mode=True)
        self.lang = lang
        self.setWindowTitle(i18n_tr(self.lang, "adv_title_win"))
        self.setModal(True)
        self.setMinimumWidth(640)

        self.setStyleSheet("""
            QDialog {
                background-color: #0f172a;
                color: #e2e8f0;
            }
            QLabel {
                color: #cbd5e1;
                font-size: 13px;
            }
            QCheckBox {
                color: #cbd5e1;
                font-size: 13px;
                spacing: 8px;
            }
            QCheckBox::indicator {
                width: 16px;
                height: 16px;
                border-radius: 4px;
                border: 1px solid #475569;
                background-color: #020617;
            }
            QCheckBox::indicator:checked {
                background-color: #0284c7;
                border: 1px solid #38bdf8;
            }
            QLineEdit, QSpinBox {
                padding: 7px 11px;
                border: 1px solid #334155;
                border-radius: 7px;
                background-color: #020617;
                color: #f1f5f9;
                font-size: 13px;
            }
            QLineEdit:focus, QSpinBox:focus {
                border: 1px solid #38bdf8;
            }
            QPushButton {
                padding: 8px 16px;
                border: none;
                border-radius: 8px;
                background-color: #2563eb;
                color: #ffffff;
                font-size: 13px;
                font-weight: 600;
            }
            QPushButton:hover {
                background-color: #1d4ed8;
            }
            QPushButton:pressed {
                background-color: #1e40af;
            }
            QPushButton#secondaryButton {
                background-color: #334155;
                border: 1px solid #475569;
                color: #f1f5f9;
            }
            QPushButton#secondaryButton:hover {
                background-color: #475569;
            }
            QPushButton#secondaryButton:pressed {
                background-color: #1e293b;
            }
        """)

        merged = dict(DEFAULT_SETTINGS)
        if isinstance(current_settings, dict):
            merged.update(current_settings)

        self.init_ui(merged)

    def init_ui(self, settings):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        title = QLabel(i18n_tr(self.lang, "adv_title"))
        title.setStyleSheet("font-size: 17px; font-weight: 700; color: #f8fafc; padding: 4px 2px;")
        layout.addWidget(title)

        # Hata Yeniden Deneme
        retry_layout = QHBoxLayout()
        retry_label = QLabel(i18n_tr(self.lang, "adv_retry"))
        retry_label.setMinimumWidth(185)
        self.retry_spin = QSpinBox()
        self.retry_spin.setMinimum(0)
        self.retry_spin.setMaximum(5)
        self.retry_spin.setValue(int(settings.get("retry_attempts", 2)))
        self.retry_spin.setSuffix(i18n_tr(self.lang, "adv_retry_suffix"))
        retry_layout.addWidget(retry_label)
        retry_layout.addWidget(self.retry_spin)
        retry_layout.addStretch()
        layout.addLayout(retry_layout)

        # Thread Aralığı
        stagger_layout = QHBoxLayout()
        stagger_label = QLabel(i18n_tr(self.lang, "adv_stagger"))
        stagger_label.setMinimumWidth(185)
        self.stagger_spin = QSpinBox()
        self.stagger_spin.setMinimum(0)
        self.stagger_spin.setMaximum(50)
        self.stagger_spin.setValue(int(settings.get("staggered_delay_ms", 5)))
        self.stagger_spin.setSuffix(i18n_tr(self.lang, "adv_stagger_suffix"))
        stagger_layout.addWidget(stagger_label)
        stagger_layout.addWidget(self.stagger_spin)
        stagger_layout.addStretch()
        layout.addLayout(stagger_layout)

        # İstek Timeout
        timeout_layout = QHBoxLayout()
        timeout_label = QLabel(i18n_tr(self.lang, "adv_timeout"))
        timeout_label.setMinimumWidth(185)
        self.timeout_spin = QSpinBox()
        self.timeout_spin.setMinimum(1)
        self.timeout_spin.setMaximum(10)
        self.timeout_spin.setValue(int(settings.get("request_timeout", 2.0)))
        self.timeout_spin.setSuffix(i18n_tr(self.lang, "adv_timeout_suffix"))
        timeout_layout.addWidget(timeout_label)
        timeout_layout.addWidget(self.timeout_spin)
        timeout_layout.addStretch()
        layout.addLayout(timeout_layout)

        # Xiaomi Community App Sürüm Başlıkları
        version_layout = QHBoxLayout()
        version_label = QLabel(i18n_tr(self.lang, "adv_version"))
        version_label.setMinimumWidth(185)
        self.version_code_input = QLineEdit(str(settings.get("version_code", DEFAULT_VERSION_CODE)))
        self.version_code_input.setPlaceholderText("versionCode (500411)")
        self.version_code_input.setMaximumWidth(140)
        self.version_name_input = QLineEdit(str(settings.get("version_name", DEFAULT_VERSION_NAME)))
        self.version_name_input.setPlaceholderText("versionName (5.4.11)")
        self.version_name_input.setMaximumWidth(140)
        version_layout.addWidget(version_label)
        version_layout.addWidget(QLabel("Code:"))
        version_layout.addWidget(self.version_code_input)
        version_layout.addWidget(QLabel("Name:"))
        version_layout.addWidget(self.version_name_input)
        version_layout.addStretch()
        layout.addLayout(version_layout)

        # GitHub Güncelleme Deposu
        repo_layout = QHBoxLayout()
        repo_label = QLabel(i18n_tr(self.lang, "adv_github_repo"))
        repo_label.setMinimumWidth(185)
        self.github_repo_input = QLineEdit(str(settings.get("github_repo", "")))
        self.github_repo_input.setPlaceholderText(i18n_tr(self.lang, "adv_github_ph"))
        repo_layout.addWidget(repo_label)
        repo_layout.addWidget(self.github_repo_input, 1)
        layout.addLayout(repo_layout)

        # Checkboxes
        self.dns_checkbox = QCheckBox(i18n_tr(self.lang, "adv_dns"))
        self.dns_checkbox.setChecked(bool(settings.get("dns_prefetch", True)))
        layout.addWidget(self.dns_checkbox)

        self.precheck_checkbox = QCheckBox(i18n_tr(self.lang, "adv_precheck"))
        self.precheck_checkbox.setChecked(bool(settings.get("check_status_before", True)))
        layout.addWidget(self.precheck_checkbox)

        self.postcheck_checkbox = QCheckBox(i18n_tr(self.lang, "adv_postcheck"))
        self.postcheck_checkbox.setChecked(bool(settings.get("check_status_after", True)))
        layout.addWidget(self.postcheck_checkbox)

        self.sound_checkbox = QCheckBox(i18n_tr(self.lang, "adv_sound"))
        self.sound_checkbox.setChecked(bool(settings.get("sound_enabled", True)))
        layout.addWidget(self.sound_checkbox)

        # Bölge Bilgisi
        region_label = QLabel(i18n_tr(self.lang, "adv_region"))
        region_label.setStyleSheet("font-weight: 600; margin-top: 6px; color: #94a3b8;")
        layout.addWidget(region_label)

        region_info = QLabel(i18n_tr(self.lang, "adv_region_info"))
        region_info.setStyleSheet("color: #34d399; font-size: 12px; padding-left: 4px;")
        layout.addWidget(region_info)

        # Butonlar
        button_layout = QHBoxLayout()
        button_layout.addStretch()

        self.ok_button = QPushButton(i18n_tr(self.lang, "adv_ok"))
        self.ok_button.setMinimumWidth(120)
        self.ok_button.setMinimumHeight(36)
        self.ok_button.clicked.connect(self.accept)

        self.cancel_button = QPushButton(i18n_tr(self.lang, "adv_cancel"))
        self.cancel_button.setObjectName("secondaryButton")
        self.cancel_button.setMinimumWidth(120)
        self.cancel_button.setMinimumHeight(36)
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
            "sound_enabled": self.sound_checkbox.isChecked(),
            "github_repo": self.github_repo_input.text().strip().strip("/"),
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
        self.fb_login_thread = None
        self.fb_setup_thread = None
        self.fb_scan_thread = None
        self.fb_prepare_thread = None
        self.fb_execute_thread = None
        self.fb_reboot_thread = None
        self.driver_install_thread = None
        self.adb_action_thread = None
        self.usb_monitor_thread = None
        self.fb_diag_thread = None
        self.driver_diag_thread = None
        self.update_check_thread = None

        self.ntp_beijing_base = None
        self.ntp_monotonic_base = None
        self.ntp_source_info = "Yerel Saat"
        self.fb_service_session = None
        self._fb_pending_payload = None

        self.logger = SessionLogger("hyperosunlocker")
        self.log_file_path = self.logger.file_path
        self.advanced_settings = load_settings()
        self.lang = str(self.advanced_settings.get("language") or "tr")
        if self.lang not in ("tr", "en"):
            self.lang = "tr"
        self.fb_device_id = str(self.advanced_settings.get("fastboot_device_id") or "")
        self._last_5min_alert_date = None
        self._last_usb_state = {"mode": "none", "serial": "", "state": "", "count": 0}
        self._last_analysis = None
        self._recommended_feedtime_ms = None
        self._clock_tick_counter = 0
        self._update_check_silent = True

        self.init_ui()

        self.clock_timer = QTimer(self)
        self.clock_timer.timeout.connect(self.update_clocks)
        self.clock_timer.start(200)
        self.update_clocks()
        QTimer.singleShot(300, lambda: self.sync_ntp_clock(silent=True))

        self.usb_poll_timer = QTimer(self)
        self.usb_poll_timer.timeout.connect(self._poll_usb_device)
        self.usb_poll_timer.start(5000)
        QTimer.singleShot(1200, self._poll_usb_device)

        if str(self.advanced_settings.get("github_repo") or "").strip():
            QTimer.singleShot(2200, lambda: self.check_for_updates(silent=True))

    @staticmethod
    def _create_card(title_text: str):
        """Native Qt layout ile taşma/üst üste binme yapmayan Tailwind kart bileşeni."""
        card = QFrame()
        card.setObjectName("card")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(14, 12, 14, 12)
        card_layout.setSpacing(10)

        title = QLabel(title_text)
        title.setObjectName("cardTitle")
        card_layout.addWidget(title)
        return card, card_layout

    @staticmethod
    def _wrap_scroll_tab(content_widget: QWidget) -> QScrollArea:
        """Pencere küçültüldüğünde içerik sıkışmasını önleyen kaydırılabilir sekme kapsayıcısı."""
        content_widget.setObjectName("scrollContent")
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setWidget(content_widget)
        return scroll

    def init_ui(self):
        self.setWindowTitle(i18n_tr(self.lang, "window_title", app_name=APP_NAME, version=APP_VERSION))
        self.setMinimumSize(840, 620)
        self.resize(1020, 780)
        self.setStyleSheet(self.get_stylesheet())

        main_widget = QWidget()
        self.setCentralWidget(main_widget)
        main_layout = QVBoxLayout(main_widget)
        main_layout.setSpacing(10)
        main_layout.setContentsMargins(14, 12, 14, 10)

        # Sabit Yükseklikli Tailwind Slate Üst Başlık + USB + Geri Sayım + Pekin & Türkiye Saatleri + TR/EN
        header_frame = QFrame()
        header_frame.setObjectName("headerBar")
        header_frame.setFixedHeight(58)
        header_layout = QHBoxLayout(header_frame)
        header_layout.setContentsMargins(14, 8, 14, 8)
        header_layout.setSpacing(8)

        self.title_label = QLabel(i18n_tr(self.lang, "header_title"))
        self.title_label.setObjectName("headerTitle")
        self.title_label.setAlignment(Qt.AlignVCenter | Qt.AlignLeft)
        header_layout.addWidget(self.title_label)

        version_badge = QLabel(f"v{APP_VERSION}")
        version_badge.setObjectName("versionBadge")
        version_badge.setAlignment(Qt.AlignCenter)
        version_badge.setFixedHeight(22)
        header_layout.addWidget(version_badge, 0, Qt.AlignVCenter)

        self.usb_status_badge = QLabel(i18n_tr(self.lang, "usb_none"))
        self.usb_status_badge.setObjectName("usbBadge")
        self.usb_status_badge.setAlignment(Qt.AlignCenter)
        self.usb_status_badge.setFixedHeight(22)
        header_layout.addWidget(self.usb_status_badge, 0, Qt.AlignVCenter)

        header_layout.addStretch()

        self.countdown_box = QFrame()
        self.countdown_box.setObjectName("clockBox")
        cd_layout = QVBoxLayout(self.countdown_box)
        cd_layout.setContentsMargins(9, 3, 9, 3)
        cd_layout.setSpacing(0)
        self.countdown_caption = QLabel(i18n_tr(self.lang, "clock_countdown"))
        self.countdown_caption.setObjectName("clockCaption")
        self.countdown_caption.setAlignment(Qt.AlignCenter)
        self.countdown_label = QLabel("--:--:--")
        self.countdown_label.setObjectName("countdownClock")
        self.countdown_label.setAlignment(Qt.AlignCenter)
        cd_layout.addWidget(self.countdown_caption)
        cd_layout.addWidget(self.countdown_label)
        header_layout.addWidget(self.countdown_box)

        self.beijing_clock_box = QFrame()
        self.beijing_clock_box.setObjectName("clockBox")
        self.beijing_clock_box.setToolTip("Pekin Saati (UTC+8)")
        bj_layout = QVBoxLayout(self.beijing_clock_box)
        bj_layout.setContentsMargins(9, 3, 9, 3)
        bj_layout.setSpacing(0)
        self.bj_caption = QLabel(i18n_tr(self.lang, "clock_bj"))
        self.bj_caption.setObjectName("clockCaption")
        self.bj_caption.setAlignment(Qt.AlignCenter)
        self.beijing_clock_label = QLabel("--:--:--")
        self.beijing_clock_label.setObjectName("beijingClock")
        self.beijing_clock_label.setAlignment(Qt.AlignCenter)
        bj_layout.addWidget(self.bj_caption)
        bj_layout.addWidget(self.beijing_clock_label)
        header_layout.addWidget(self.beijing_clock_box)

        self.turkey_clock_box = QFrame()
        self.turkey_clock_box.setObjectName("clockBox")
        self.turkey_clock_box.setToolTip("Türkiye Saati (UTC+3)")
        tr_layout = QVBoxLayout(self.turkey_clock_box)
        tr_layout.setContentsMargins(9, 3, 9, 3)
        tr_layout.setSpacing(0)
        self.tr_caption = QLabel(i18n_tr(self.lang, "clock_tr"))
        self.tr_caption.setObjectName("clockCaption")
        self.tr_caption.setAlignment(Qt.AlignCenter)
        self.turkey_clock_label = QLabel("--:--:--")
        self.turkey_clock_label.setObjectName("turkeyClock")
        self.turkey_clock_label.setAlignment(Qt.AlignCenter)
        tr_layout.addWidget(self.tr_caption)
        tr_layout.addWidget(self.turkey_clock_label)
        header_layout.addWidget(self.turkey_clock_box)

        self.ntp_refresh_button = QPushButton("🔄")
        self.ntp_refresh_button.setObjectName("ntpRefreshButton")
        self.ntp_refresh_button.setFixedSize(34, 34)
        self.ntp_refresh_button.setToolTip(i18n_tr(self.lang, "ntp_tooltip"))
        self.ntp_refresh_button.clicked.connect(lambda: self.sync_ntp_clock(silent=False))
        header_layout.addWidget(self.ntp_refresh_button)

        self.lang_button = QPushButton(i18n_tr(self.lang, "lang_toggle_btn"))
        self.lang_button.setObjectName("langButton")
        self.lang_button.setFixedSize(36, 34)
        self.lang_button.setToolTip(i18n_tr(self.lang, "lang_tooltip"))
        self.lang_button.clicked.connect(self.toggle_language)
        header_layout.addWidget(self.lang_button)

        main_layout.addWidget(header_frame)

        # Dikey Yeniden Boyutlandırılabilir Splitter (Üst: Sekmeler, Alt: İşlem Günlüğü)
        self.main_splitter = QSplitter(Qt.Vertical)
        self.main_splitter.setChildrenCollapsible(False)
        self.main_splitter.setHandleWidth(6)

        # Ana Sekmeler
        self.tabs = QTabWidget()
        self.tabs.setObjectName("mainTabs")
        self.tabs.setDocumentMode(True)
        self.tabs.setUsesScrollButtons(False)
        self.tabs.tabBar().setExpanding(True)
        self.tabs.tabBar().setElideMode(Qt.ElideNone)
        self.tabs.tabBar().setFont(QFont("Segoe UI", 10, QFont.DemiBold))

        # ── SEKME 1: KOTA BAŞVURUSU ──────────────────────────────────
        stage1_tab = QWidget()
        stage1_layout = QVBoxLayout(stage1_tab)
        stage1_layout.setContentsMargins(10, 10, 10, 10)
        stage1_layout.setSpacing(10)

        s1_card, s1_card_layout = self._create_card(i18n_tr(self.lang, "card_s1_settings"))
        self.s1_card_title = s1_card.findChild(QLabel, "cardTitle")

        profile_row = QHBoxLayout()
        profile_row.setSpacing(8)
        self.profile_label = QLabel(i18n_tr(self.lang, "profile_label"))
        self.profile_label.setMinimumWidth(85)
        self.profile_combo = QComboBox()
        self.profile_combo.setFixedHeight(34)
        self.profile_combo.currentIndexChanged.connect(self._on_profile_selected)
        self.profile_save_btn = QPushButton(i18n_tr(self.lang, "btn_profile_save"))
        self.profile_save_btn.setObjectName("advancedButton")
        self.profile_save_btn.setFixedHeight(34)
        self.profile_save_btn.clicked.connect(self.save_current_profile)
        self.profile_delete_btn = QPushButton(i18n_tr(self.lang, "btn_profile_delete"))
        self.profile_delete_btn.setObjectName("clearButton")
        self.profile_delete_btn.setFixedHeight(34)
        self.profile_delete_btn.clicked.connect(self.delete_selected_profile)
        profile_row.addWidget(self.profile_label)
        profile_row.addWidget(self.profile_combo, 1)
        profile_row.addWidget(self.profile_save_btn)
        profile_row.addWidget(self.profile_delete_btn)
        s1_card_layout.addLayout(profile_row)

        auto_row = QHBoxLayout()
        auto_row.setSpacing(8)
        self.auto_token_button = QPushButton(i18n_tr(self.lang, "btn_auto_token"))
        self.auto_token_button.setObjectName("autoTokenButton")
        self.auto_token_button.setFixedHeight(36)
        self.auto_token_button.clicked.connect(self.fetch_token_automatically)

        self.status_check_button = QPushButton(i18n_tr(self.lang, "btn_status_check"))
        self.status_check_button.setObjectName("statusCheckButton")
        self.status_check_button.setFixedHeight(36)
        self.status_check_button.setToolTip(i18n_tr(self.lang, "status_check_tooltip"))
        self.status_check_button.clicked.connect(self.check_account_status)

        auto_row.addWidget(self.auto_token_button, 2)
        auto_row.addWidget(self.status_check_button, 1)
        s1_card_layout.addLayout(auto_row)

        input_grid = QGridLayout()
        input_grid.setHorizontalSpacing(10)
        input_grid.setVerticalSpacing(8)

        self.token_label = QLabel(i18n_tr(self.lang, "lbl_token"))
        self.token_label.setMinimumWidth(85)
        self.token_input = QLineEdit()
        self.token_input.setFixedHeight(34)
        self.token_input.setPlaceholderText(i18n_tr(self.lang, "ph_token"))

        self.userid_label = QLabel(i18n_tr(self.lang, "lbl_userid"))
        self.userid_label.setMinimumWidth(85)
        self.userid_input = QLineEdit()
        self.userid_input.setFixedHeight(34)
        self.userid_input.setPlaceholderText(i18n_tr(self.lang, "ph_userid"))

        input_grid.addWidget(self.token_label, 0, 0)
        input_grid.addWidget(self.token_input, 0, 1)
        input_grid.addWidget(self.userid_label, 1, 0)
        input_grid.addWidget(self.userid_input, 1, 1)
        input_grid.setColumnStretch(1, 1)
        s1_card_layout.addLayout(input_grid)

        timing_row = QHBoxLayout()
        timing_row.setSpacing(10)
        self.save_creds_checkbox = QCheckBox(i18n_tr(self.lang, "chk_save_creds"))
        self.save_creds_checkbox.setChecked(bool(self.advanced_settings.get("save_credentials", False)))
        if self.save_creds_checkbox.isChecked():
            self.token_input.setText(str(self.advanced_settings.get("token", "")))
            self.userid_input.setText(str(self.advanced_settings.get("user_id", "")))

        self.thread_label = QLabel(i18n_tr(self.lang, "lbl_thread"))
        self.thread_spin = QSpinBox()
        self.thread_spin.setMinimum(1)
        self.thread_spin.setMaximum(50)
        self.thread_spin.setFixedHeight(34)
        self.thread_spin.setFixedWidth(86)
        self.thread_spin.setValue(int(self.advanced_settings.get("thread_count", 10)))

        self.feedtime_label = QLabel(i18n_tr(self.lang, "lbl_feedtime"))
        self.feedtime_spin = QSpinBox()
        self.feedtime_spin.setMinimum(0)
        self.feedtime_spin.setMaximum(5000)
        self.feedtime_spin.setFixedHeight(34)
        self.feedtime_spin.setFixedWidth(96)
        self.feedtime_spin.setValue(int(self.advanced_settings.get("feedtime_ms", 450)))

        timing_row.addWidget(self.save_creds_checkbox)
        timing_row.addStretch()
        timing_row.addWidget(self.thread_label)
        timing_row.addWidget(self.thread_spin)
        timing_row.addWidget(self.feedtime_label)
        timing_row.addWidget(self.feedtime_spin)
        s1_card_layout.addLayout(timing_row)

        tools_row = QHBoxLayout()
        tools_row.setSpacing(8)
        self.optimize_button = QPushButton(i18n_tr(self.lang, "btn_optimize"))
        self.optimize_button.setObjectName("optimizeButton")
        self.optimize_button.setFixedHeight(34)
        self.optimize_button.setToolTip(i18n_tr(self.lang, "optimize_tooltip"))
        self.optimize_button.clicked.connect(self.auto_optimize_settings)

        self.advanced_button = QPushButton(i18n_tr(self.lang, "btn_advanced"))
        self.advanced_button.setObjectName("advancedButton")
        self.advanced_button.setFixedHeight(34)
        self.advanced_button.clicked.connect(self.open_advanced_settings)

        tools_row.addWidget(self.optimize_button, 1)
        tools_row.addWidget(self.advanced_button, 1)
        s1_card_layout.addLayout(tools_row)

        stage1_layout.addWidget(s1_card)

        s1_ctrl_card, s1_ctrl_layout = self._create_card(i18n_tr(self.lang, "card_s1_ctrl"))
        self.s1_ctrl_title = s1_ctrl_card.findChild(QLabel, "cardTitle")
        self.progress_bar = QProgressBar()
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(True)
        self.progress_bar.setFixedHeight(20)
        s1_ctrl_layout.addWidget(self.progress_bar)

        button_layout = QHBoxLayout()
        button_layout.setSpacing(8)

        self.start_button = QPushButton(i18n_tr(self.lang, "btn_start"))
        self.start_button.setObjectName("startButton")
        self.start_button.setFixedHeight(38)
        self.start_button.clicked.connect(self.start_process)

        self.stop_button = QPushButton(i18n_tr(self.lang, "btn_stop"))
        self.stop_button.setObjectName("stopButton")
        self.stop_button.setFixedHeight(38)
        self.stop_button.setEnabled(False)
        self.stop_button.clicked.connect(self.stop_process)

        self.test_button = QPushButton(i18n_tr(self.lang, "btn_test"))
        self.test_button.setObjectName("testButton")
        self.test_button.setFixedHeight(38)
        self.test_button.clicked.connect(self.test_process)

        self.clear_button = QPushButton(i18n_tr(self.lang, "btn_clear"))
        self.clear_button.setObjectName("clearButton")
        self.clear_button.setFixedHeight(38)
        self.clear_button.clicked.connect(self.clear_log)

        button_layout.addWidget(self.start_button)
        button_layout.addWidget(self.stop_button)
        button_layout.addWidget(self.test_button)
        button_layout.addWidget(self.clear_button)
        s1_ctrl_layout.addLayout(button_layout)

        self.analysis_frame = QFrame()
        self.analysis_frame.setObjectName("analysisBanner")
        analysis_row = QHBoxLayout(self.analysis_frame)
        analysis_row.setContentsMargins(10, 8, 10, 8)
        analysis_row.setSpacing(8)
        self.analysis_label = QLabel("")
        self.analysis_label.setWordWrap(True)
        self.analysis_label.setStyleSheet("color: #bae6fd; font-size: 12px; background: transparent;")
        self.apply_feedtime_button = QPushButton(i18n_tr(self.lang, "btn_apply_feedtime", ms=450))
        self.apply_feedtime_button.setObjectName("autoTokenButton")
        self.apply_feedtime_button.setFixedHeight(30)
        self.apply_feedtime_button.clicked.connect(self.apply_recommended_feedtime)
        analysis_row.addWidget(self.analysis_label, 1)
        analysis_row.addWidget(self.apply_feedtime_button)
        self.analysis_frame.setVisible(False)
        s1_ctrl_layout.addWidget(self.analysis_frame)

        stage1_layout.addWidget(s1_ctrl_card)
        stage1_layout.addStretch()
        self.tabs.addTab(self._wrap_scroll_tab(stage1_tab), i18n_tr(self.lang, "tab_1"))

        # ── SEKME 2: FASTBOOT KİLİT AÇ ────────────────────────────────
        stage2_tab = QWidget()
        stage2_layout = QVBoxLayout(stage2_tab)
        stage2_layout.setContentsMargins(10, 10, 10, 10)
        stage2_layout.setSpacing(10)

        fb_auth_card, fb_auth_layout = self._create_card(i18n_tr(self.lang, "card_fb_auth"))
        self.fb_auth_title = fb_auth_card.findChild(QLabel, "cardTitle")

        fb_login_row = QHBoxLayout()
        fb_login_row.setSpacing(8)
        self.fb_login_button = QPushButton(i18n_tr(self.lang, "btn_fb_login"))
        self.fb_login_button.setObjectName("autoTokenButton")
        self.fb_login_button.setFixedHeight(36)
        self.fb_login_button.clicked.connect(self.fb_browser_login)

        self.fb_session_label = QLabel(i18n_tr(self.lang, "fb_session_waiting"))
        self.fb_session_label.setStyleSheet("color: #fbbf24; font-size: 12px; font-weight: 600; background: transparent;")
        fb_login_row.addWidget(self.fb_login_button, 2)
        fb_login_row.addWidget(self.fb_session_label, 1)
        fb_auth_layout.addLayout(fb_login_row)

        fb_grid = QGridLayout()
        fb_grid.setHorizontalSpacing(10)
        fb_grid.setVerticalSpacing(8)

        self.fb_pt_label = QLabel(i18n_tr(self.lang, "lbl_fb_passtoken"))
        self.fb_pt_label.setMinimumWidth(85)
        self.fb_passtoken_input = QLineEdit()
        self.fb_passtoken_input.setFixedHeight(34)
        self.fb_passtoken_input.setPlaceholderText(i18n_tr(self.lang, "ph_fb_passtoken"))

        self.fb_uid_label = QLabel(i18n_tr(self.lang, "lbl_fb_userid"))
        self.fb_uid_label.setMinimumWidth(85)
        self.fb_userid_input = QLineEdit()
        self.fb_userid_input.setFixedHeight(34)
        self.fb_userid_input.setPlaceholderText(i18n_tr(self.lang, "ph_fb_userid"))

        self.fb_region_label = QLabel(i18n_tr(self.lang, "lbl_fb_region"))
        self.fb_region_combo = QComboBox()
        self.fb_region_combo.setFixedHeight(34)
        self.fb_region_combo.setMinimumWidth(130)
        self.fb_region_combo.addItems(list(REGION_DOMAINS.keys()))
        saved_region = str(self.advanced_settings.get("fastboot_region", "Singapore"))
        if saved_region in REGION_DOMAINS:
            self.fb_region_combo.setCurrentText(saved_region)

        fb_grid.addWidget(self.fb_pt_label, 0, 0)
        fb_grid.addWidget(self.fb_passtoken_input, 0, 1, 1, 3)
        fb_grid.addWidget(self.fb_uid_label, 1, 0)
        fb_grid.addWidget(self.fb_userid_input, 1, 1)
        fb_grid.addWidget(self.fb_region_label, 1, 2)
        fb_grid.addWidget(self.fb_region_combo, 1, 3)
        fb_grid.setColumnStretch(1, 2)
        fb_grid.setColumnStretch(3, 1)
        fb_auth_layout.addLayout(fb_grid)

        self.fb_save_session_checkbox = QCheckBox(i18n_tr(self.lang, "chk_fb_save"))
        self.fb_save_session_checkbox.setChecked(bool(self.advanced_settings.get("fastboot_save_session", False)))
        if self.fb_save_session_checkbox.isChecked():
            self.fb_passtoken_input.setText(str(self.advanced_settings.get("fastboot_pass_token", "")))
            self.fb_userid_input.setText(str(self.advanced_settings.get("fastboot_user_id", "")))
        fb_auth_layout.addWidget(self.fb_save_session_checkbox)

        stage2_layout.addWidget(fb_auth_card)

        fb_dev_card, fb_dev_layout = self._create_card(i18n_tr(self.lang, "card_fb_dev"))
        self.fb_dev_title = fb_dev_card.findChild(QLabel, "cardTitle")

        fb_tools_row = QHBoxLayout()
        fb_tools_row.setSpacing(8)
        existing_fb = find_fastboot()
        self.fb_tool_status_label = QLabel(
            i18n_tr(self.lang, "fb_tool_ready", name=os.path.basename(existing_fb))
            if existing_fb
            else i18n_tr(self.lang, "fb_tool_missing")
        )
        self.fb_tool_status_label.setStyleSheet(
            "color: #34d399; font-size: 12px; background: transparent;"
            if existing_fb
            else "color: #fbbf24; font-size: 12px; background: transparent;"
        )
        self.fb_setup_button = QPushButton(i18n_tr(self.lang, "btn_fb_setup"))
        self.fb_setup_button.setObjectName("advancedButton")
        self.fb_setup_button.setFixedHeight(34)
        self.fb_setup_button.clicked.connect(self.fb_setup_tools)

        self.fb_scan_button = QPushButton(i18n_tr(self.lang, "btn_fb_scan"))
        self.fb_scan_button.setObjectName("statusCheckButton")
        self.fb_scan_button.setFixedHeight(34)
        self.fb_scan_button.clicked.connect(self.fb_scan_device)

        self.fb_diag_button = QPushButton(i18n_tr(self.lang, "btn_fb_diag"))
        self.fb_diag_button.setObjectName("optimizeButton")
        self.fb_diag_button.setFixedHeight(34)
        self.fb_diag_button.clicked.connect(self.fb_run_diagnostics)

        fb_tools_row.addWidget(self.fb_tool_status_label, 2)
        fb_tools_row.addWidget(self.fb_setup_button, 1)
        fb_tools_row.addWidget(self.fb_scan_button, 1)
        fb_tools_row.addWidget(self.fb_diag_button, 1)
        fb_dev_layout.addLayout(fb_tools_row)

        self.fb_device_info_label = QLabel(i18n_tr(self.lang, "fb_device_default"))
        self.fb_device_info_label.setObjectName("infoBar")
        self.fb_device_info_label.setFixedHeight(34)
        fb_dev_layout.addWidget(self.fb_device_info_label)

        self.fb_wait_frame = QFrame()
        self.fb_wait_frame.setObjectName("waitBanner")
        wait_row = QHBoxLayout(self.fb_wait_frame)
        wait_row.setContentsMargins(10, 6, 10, 6)
        wait_row.setSpacing(8)
        self.fb_wait_label = QLabel("")
        self.fb_wait_label.setWordWrap(True)
        self.fb_wait_label.setStyleSheet("color: #fde68a; font-size: 12px; font-weight: 600; background: transparent;")
        self.fb_wait_clear_btn = QPushButton("✖")
        self.fb_wait_clear_btn.setObjectName("logActionButton")
        self.fb_wait_clear_btn.setFixedSize(26, 26)
        self.fb_wait_clear_btn.clicked.connect(self.clear_fb_wait_timer)
        wait_row.addWidget(self.fb_wait_label, 1)
        wait_row.addWidget(self.fb_wait_clear_btn)
        self.fb_wait_frame.setVisible(False)
        fb_dev_layout.addWidget(self.fb_wait_frame)

        fb_action_row = QHBoxLayout()
        fb_action_row.setSpacing(8)
        self.fb_unlock_button = QPushButton(i18n_tr(self.lang, "btn_fb_unlock"))
        self.fb_unlock_button.setObjectName("fbUnlockButton")
        self.fb_unlock_button.setFixedHeight(38)
        self.fb_unlock_button.clicked.connect(self.fb_start_unlock)

        self.fb_cancel_button = QPushButton(i18n_tr(self.lang, "btn_fb_cancel"))
        self.fb_cancel_button.setObjectName("stopButton")
        self.fb_cancel_button.setFixedHeight(38)
        self.fb_cancel_button.setEnabled(False)
        self.fb_cancel_button.clicked.connect(self.fb_cancel_operation)

        self.fb_reboot_button = QPushButton(i18n_tr(self.lang, "btn_fb_reboot"))
        self.fb_reboot_button.setObjectName("advancedButton")
        self.fb_reboot_button.setFixedHeight(38)
        self.fb_reboot_button.setToolTip(i18n_tr(self.lang, "fb_reboot_tooltip"))
        self.fb_reboot_button.clicked.connect(self.fb_reboot_device)

        fb_action_row.addWidget(self.fb_unlock_button, 2)
        fb_action_row.addWidget(self.fb_cancel_button, 1)
        fb_action_row.addWidget(self.fb_reboot_button, 1)
        fb_dev_layout.addLayout(fb_action_row)

        stage2_layout.addWidget(fb_dev_card)
        stage2_layout.addStretch()
        self.tabs.addTab(self._wrap_scroll_tab(stage2_tab), i18n_tr(self.lang, "tab_2"))

        # ── SEKME 3: ADB & SÜRÜCÜLER ─────────────────────────────────
        stage3_tab = QWidget()
        stage3_layout = QVBoxLayout(stage3_tab)
        stage3_layout.setContentsMargins(10, 10, 10, 10)
        stage3_layout.setSpacing(10)

        tools_card, tools_card_layout = self._create_card(i18n_tr(self.lang, "card_tools"))
        self.tools_card_title = tools_card.findChild(QLabel, "cardTitle")

        self.tools_dir_label = QLabel(i18n_tr(self.lang, "tools_dir_prefix", path=get_tools_dir()))
        self.tools_dir_label.setStyleSheet("color: #38bdf8; font-size: 11px; background: transparent;")
        tools_card_layout.addWidget(self.tools_dir_label)

        existing_adb = find_adb()
        existing_inf = find_usb_driver_inf()

        status_row = QHBoxLayout()
        status_row.setSpacing(10)
        self.tools_pt_status_label = QLabel(
            i18n_tr(self.lang, "tools_pt_ready", path=os.path.dirname(existing_adb))
            if existing_adb
            else i18n_tr(self.lang, "tools_pt_missing")
        )
        self.tools_pt_status_label.setStyleSheet(
            "color: #34d399; font-size: 12px; background: transparent;"
            if existing_adb
            else "color: #fbbf24; font-size: 12px; background: transparent;"
        )

        self.tools_driver_status_label = QLabel(
            i18n_tr(self.lang, "tools_drv_ready")
            if existing_inf
            else i18n_tr(self.lang, "tools_drv_missing")
        )
        self.tools_driver_status_label.setStyleSheet(
            "color: #34d399; font-size: 12px; background: transparent;"
            if existing_inf
            else "color: #fbbf24; font-size: 12px; background: transparent;"
        )

        status_row.addWidget(self.tools_pt_status_label, 1)
        status_row.addWidget(self.tools_driver_status_label, 1)
        tools_card_layout.addLayout(status_row)

        tools_grid = QGridLayout()
        tools_grid.setSpacing(8)
        self.tools_download_pt_button = QPushButton(i18n_tr(self.lang, "btn_dl_pt"))
        self.tools_download_pt_button.setObjectName("statusCheckButton")
        self.tools_download_pt_button.setFixedHeight(36)
        self.tools_download_pt_button.clicked.connect(self.fb_setup_tools)

        self.tools_install_driver_button = QPushButton(i18n_tr(self.lang, "btn_install_driver"))
        self.tools_install_driver_button.setObjectName("autoTokenButton")
        self.tools_install_driver_button.setFixedHeight(36)
        self.tools_install_driver_button.clicked.connect(lambda: self.tools_install_driver(False))

        self.tools_run_miusb_button = QPushButton(i18n_tr(self.lang, "btn_run_miusb"))
        self.tools_run_miusb_button.setObjectName("optimizeButton")
        self.tools_run_miusb_button.setFixedHeight(36)
        self.tools_run_miusb_button.setToolTip(i18n_tr(self.lang, "miusb_tooltip"))
        self.tools_run_miusb_button.clicked.connect(lambda: self.tools_install_driver(True))

        self.tools_open_folder_button = QPushButton(i18n_tr(self.lang, "btn_open_tools"))
        self.tools_open_folder_button.setObjectName("advancedButton")
        self.tools_open_folder_button.setFixedHeight(34)
        self.tools_open_folder_button.clicked.connect(self.tools_open_folder)

        self.tools_diag_driver_button = QPushButton(i18n_tr(self.lang, "btn_diag_driver"))
        self.tools_diag_driver_button.setObjectName("testButton")
        self.tools_diag_driver_button.setFixedHeight(34)
        self.tools_diag_driver_button.clicked.connect(self.tools_diagnose_drivers)

        self.tools_devmgmt_button = QPushButton(i18n_tr(self.lang, "btn_devmgmt"))
        self.tools_devmgmt_button.setObjectName("clearButton")
        self.tools_devmgmt_button.setFixedHeight(34)
        self.tools_devmgmt_button.clicked.connect(self.tools_open_devmgmt)

        tools_grid.addWidget(self.tools_download_pt_button, 0, 0)
        tools_grid.addWidget(self.tools_install_driver_button, 0, 1)
        tools_grid.addWidget(self.tools_run_miusb_button, 0, 2)
        tools_grid.addWidget(self.tools_open_folder_button, 1, 0)
        tools_grid.addWidget(self.tools_diag_driver_button, 1, 1)
        tools_grid.addWidget(self.tools_devmgmt_button, 1, 2)
        tools_card_layout.addLayout(tools_grid)

        stage3_layout.addWidget(tools_card)

        adb_card, adb_card_layout = self._create_card(i18n_tr(self.lang, "card_adb"))
        self.adb_card_title = adb_card.findChild(QLabel, "cardTitle")

        self.adb_device_info_label = QLabel(i18n_tr(self.lang, "adb_device_default"))
        self.adb_device_info_label.setObjectName("infoBar")
        self.adb_device_info_label.setFixedHeight(34)
        adb_card_layout.addWidget(self.adb_device_info_label)

        adb_grid = QGridLayout()
        adb_grid.setSpacing(8)
        self.adb_scan_button = QPushButton(i18n_tr(self.lang, "btn_adb_scan"))
        self.adb_scan_button.setObjectName("statusCheckButton")
        self.adb_scan_button.setFixedHeight(36)
        self.adb_scan_button.clicked.connect(lambda: self.adb_run_action("scan"))

        self.adb_to_fastboot_button = QPushButton(i18n_tr(self.lang, "btn_adb_fastboot"))
        self.adb_to_fastboot_button.setObjectName("testButton")
        self.adb_to_fastboot_button.setFixedHeight(36)
        self.adb_to_fastboot_button.clicked.connect(lambda: self.adb_run_action("reboot_bootloader"))

        self.adb_to_recovery_button = QPushButton(i18n_tr(self.lang, "btn_adb_recovery"))
        self.adb_to_recovery_button.setObjectName("advancedButton")
        self.adb_to_recovery_button.setFixedHeight(36)
        self.adb_to_recovery_button.clicked.connect(lambda: self.adb_run_action("reboot_recovery"))

        self.adb_reboot_button = QPushButton(i18n_tr(self.lang, "btn_adb_reboot"))
        self.adb_reboot_button.setObjectName("startButton")
        self.adb_reboot_button.setFixedHeight(36)
        self.adb_reboot_button.clicked.connect(lambda: self.adb_run_action("reboot"))

        self.adb_restart_server_button = QPushButton(i18n_tr(self.lang, "btn_adb_restart"))
        self.adb_restart_server_button.setObjectName("optimizeButton")
        self.adb_restart_server_button.setFixedHeight(36)
        self.adb_restart_server_button.clicked.connect(lambda: self.adb_run_action("restart_server"))

        self.adb_clear_button = QPushButton(i18n_tr(self.lang, "btn_adb_clear"))
        self.adb_clear_button.setObjectName("clearButton")
        self.adb_clear_button.setFixedHeight(36)
        self.adb_clear_button.clicked.connect(self.clear_log)

        adb_grid.addWidget(self.adb_scan_button, 0, 0)
        adb_grid.addWidget(self.adb_to_fastboot_button, 0, 1)
        adb_grid.addWidget(self.adb_to_recovery_button, 0, 2)
        adb_grid.addWidget(self.adb_reboot_button, 1, 0)
        adb_grid.addWidget(self.adb_restart_server_button, 1, 1)
        adb_grid.addWidget(self.adb_clear_button, 1, 2)
        adb_card_layout.addLayout(adb_grid)

        stage3_layout.addWidget(adb_card)
        stage3_layout.addStretch()
        self.tabs.addTab(self._wrap_scroll_tab(stage3_tab), i18n_tr(self.lang, "tab_3"))

        # Alt Bölme: Ortak İşlem Günlüğü Kartı
        log_card = QFrame()
        log_card.setObjectName("card")
        log_layout = QVBoxLayout(log_card)
        log_layout.setContentsMargins(14, 10, 14, 10)
        log_layout.setSpacing(6)

        log_header = QHBoxLayout()
        log_header.setSpacing(6)
        self.log_title = QLabel(i18n_tr(self.lang, "card_log"))
        self.log_title.setObjectName("cardTitle")

        self.copy_safe_log_button = QPushButton(i18n_tr(self.lang, "btn_copy_safe_log"))
        self.copy_safe_log_button.setObjectName("logActionButton")
        self.copy_safe_log_button.setFixedHeight(26)
        self.copy_safe_log_button.setToolTip(i18n_tr(self.lang, "copy_safe_log_tooltip"))
        self.copy_safe_log_button.clicked.connect(self.copy_safe_log)

        self.open_logs_button = QPushButton(i18n_tr(self.lang, "btn_open_logs"))
        self.open_logs_button.setObjectName("logActionButton")
        self.open_logs_button.setFixedHeight(26)
        self.open_logs_button.clicked.connect(self.open_logs_folder)

        log_file_info = QLabel(f"📁 {os.path.basename(self.log_file_path)}")
        log_file_info.setStyleSheet("color: #38bdf8; font-size: 11px; background: transparent;")
        log_file_info.setToolTip(self.log_file_path)

        log_header.addWidget(self.log_title)
        log_header.addStretch()
        log_header.addWidget(self.copy_safe_log_button)
        log_header.addWidget(self.open_logs_button)
        log_header.addWidget(log_file_info)
        log_layout.addLayout(log_header)

        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setMinimumHeight(110)
        log_layout.addWidget(self.log_text)

        self.main_splitter.addWidget(self.tabs)
        self.main_splitter.addWidget(log_card)
        self.main_splitter.setStretchFactor(0, 3)
        self.main_splitter.setStretchFactor(1, 2)
        self.main_splitter.setSizes([440, 210])
        main_layout.addWidget(self.main_splitter, 1)

        # Footer
        footer_frame = QFrame()
        footer_frame.setFrameShape(QFrame.NoFrame)
        footer_frame.setStyleSheet("QFrame { background: transparent; border: none; padding: 0px; }")
        footer_layout = QHBoxLayout(footer_frame)
        footer_layout.setContentsMargins(4, 0, 4, 0)
        footer_layout.setSpacing(8)

        footer_icon = QLabel("🔐")
        footer_icon.setStyleSheet("font-size: 14px; background: transparent; border: none;")
        footer_layout.addWidget(footer_icon)

        copyright_label = QLabel(
            '© 2026 <a href="https://forum.miuiturkiye.net/uyeler/serdaronline.99036/" '
            'style="color: #38bdf8; text-decoration: none;">SerdarOnline</a> | '
            '<a href="https://forum.miuiturkiye.net/" '
            'style="color: #94a3b8; text-decoration: none;">MiuiTürkiye</a>'
        )
        copyright_label.setOpenExternalLinks(True)
        copyright_label.setStyleSheet("color: #64748b; font-size: 11px; background: transparent; border: none;")
        footer_layout.addWidget(copyright_label)
        footer_layout.addStretch()

        self.update_check_button = QPushButton(i18n_tr(self.lang, "btn_check_update"))
        self.update_check_button.setObjectName("logActionButton")
        self.update_check_button.setFixedHeight(24)
        self.update_check_button.clicked.connect(lambda: self.check_for_updates(silent=False))
        footer_layout.addWidget(self.update_check_button)

        version_label = QLabel(f"v{APP_VERSION}")
        version_label.setStyleSheet("color: #38bdf8; font-size: 11px; font-weight: 600; background: transparent; border: none;")
        footer_layout.addWidget(version_label)

        main_layout.addWidget(footer_frame)

        # Durum Çubuğu
        self.statusBar().showMessage(i18n_tr(self.lang, "status_ready", version=APP_VERSION))

        # System Tray Icon
        self.setup_tray_icon()

        # Profil & Bekleme Durumu Yükle
        self._populate_profile_combo()
        self._refresh_wait_banner()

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
        self.tray_show_action = QAction(i18n_tr(self.lang, "tray_show"), self)
        self.tray_show_action.triggered.connect(self.show_window)
        tray_menu.addAction(self.tray_show_action)

        self.tray_hide_action = QAction(i18n_tr(self.lang, "tray_hide"), self)
        self.tray_hide_action.triggered.connect(self.hide)
        tray_menu.addAction(self.tray_hide_action)

        tray_menu.addSeparator()

        self.tray_quit_action = QAction(i18n_tr(self.lang, "tray_quit"), self)
        self.tray_quit_action.triggered.connect(self.quit_application)
        tray_menu.addAction(self.tray_quit_action)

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
        settings["language"] = self.lang
        settings["thread_count"] = self.thread_spin.value()
        settings["feedtime_ms"] = self.feedtime_spin.value()
        settings["save_credentials"] = self.save_creds_checkbox.isChecked()
        settings["token"] = self.token_input.text().strip() if settings["save_credentials"] else ""
        settings["user_id"] = self.userid_input.text().strip() if settings["save_credentials"] else ""
        settings["fastboot_region"] = self.fb_region_combo.currentText()
        settings["fastboot_save_session"] = self.fb_save_session_checkbox.isChecked()
        settings["fastboot_pass_token"] = (
            self.fb_passtoken_input.text().strip() if settings["fastboot_save_session"] else ""
        )
        settings["fastboot_user_id"] = (
            self.fb_userid_input.text().strip() if settings["fastboot_save_session"] else ""
        )
        settings["fastboot_device_id"] = (
            self.fb_device_id if settings["fastboot_save_session"] else ""
        )
        return settings

    def _persist_settings(self):
        self.advanced_settings = self._collect_current_settings()
        save_settings(self.advanced_settings)

    def quit_application(self):
        """Aktif thread'leri durdur, ayarları kaydet ve uygulamayı tamamen kapat."""
        self._persist_settings()
        if hasattr(self, "clock_timer"):
            self.clock_timer.stop()
        if hasattr(self, "usb_poll_timer"):
            self.usb_poll_timer.stop()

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

        if self.fb_login_thread and self.fb_login_thread.isRunning():
            self.fb_login_thread.stop()
            self.fb_login_thread.wait(3000)

        if self.fb_setup_thread and self.fb_setup_thread.isRunning():
            self.fb_setup_thread.wait(2000)

        if self.fb_scan_thread and self.fb_scan_thread.isRunning():
            self.fb_scan_thread.stop()
            self.fb_scan_thread.wait(2000)

        if self.fb_prepare_thread and self.fb_prepare_thread.isRunning():
            self.fb_prepare_thread.stop()
            self.fb_prepare_thread.wait(2000)

        if self.fb_execute_thread and self.fb_execute_thread.isRunning():
            self.fb_execute_thread.wait(3000)

        if self.fb_reboot_thread and self.fb_reboot_thread.isRunning():
            self.fb_reboot_thread.wait(2000)

        if self.fb_diag_thread and self.fb_diag_thread.isRunning():
            self.fb_diag_thread.stop()
            self.fb_diag_thread.wait(2000)

        if self.driver_install_thread and self.driver_install_thread.isRunning():
            self.driver_install_thread.wait(3000)

        if self.driver_diag_thread and self.driver_diag_thread.isRunning():
            self.driver_diag_thread.wait(2000)

        if self.adb_action_thread and self.adb_action_thread.isRunning():
            self.adb_action_thread.wait(2000)

        if self.usb_monitor_thread and self.usb_monitor_thread.isRunning():
            self.usb_monitor_thread.wait(2000)

        if self.update_check_thread and self.update_check_thread.isRunning():
            self.update_check_thread.wait(2000)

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
        """Tailwind CSS Dark Slate Tema"""
        return """
            QMainWindow {
                background-color: #0f172a;
                color: #e2e8f0;
            }
            QWidget {
                color: #e2e8f0;
            }
            QFrame#headerBar {
                background-color: #1e293b;
                border: 1px solid #334155;
                border-radius: 10px;
            }
            QLabel#headerTitle {
                font-size: 16px;
                font-weight: 700;
                color: #f8fafc;
                letter-spacing: 0.3px;
                background: transparent;
                padding: 2px 4px;
            }
            QLabel#versionBadge {
                background-color: rgba(14, 165, 233, 38);
                color: #38bdf8;
                border: 1px solid rgba(56, 189, 248, 90);
                border-radius: 10px;
                padding: 2px 8px;
                font-size: 11px;
                font-weight: 600;
            }
            QLabel#usbBadge {
                background-color: #0f172a;
                color: #94a3b8;
                border: 1px solid #334155;
                border-radius: 10px;
                padding: 2px 9px;
                font-size: 11px;
                font-weight: 600;
            }
            QFrame#clockBox {
                background-color: #0f172a;
                border: 1px solid #334155;
                border-radius: 8px;
            }
            QLabel#clockCaption {
                font-size: 9px;
                font-weight: 700;
                color: #94a3b8;
                letter-spacing: 0.5px;
                background: transparent;
            }
            QLabel#countdownClock {
                font-family: 'Consolas', 'Courier New', monospace;
                font-size: 14px;
                font-weight: 700;
                color: #38bdf8;
                background: transparent;
            }
            QLabel#beijingClock {
                font-family: 'Consolas', 'Courier New', monospace;
                font-size: 14px;
                font-weight: 700;
                color: #34d399;
                background: transparent;
            }
            QLabel#turkeyClock {
                font-family: 'Consolas', 'Courier New', monospace;
                font-size: 14px;
                font-weight: 700;
                color: #fbbf24;
                background: transparent;
            }
            QPushButton#ntpRefreshButton, QPushButton#langButton {
                background-color: #0f172a;
                border: 1px solid #334155;
                border-radius: 8px;
                padding: 0px;
                font-size: 12px;
                font-weight: 700;
                color: #e2e8f0;
            }
            QPushButton#ntpRefreshButton:hover, QPushButton#langButton:hover {
                background-color: #334155;
                border: 1px solid #38bdf8;
            }
            QPushButton#logActionButton {
                background-color: #0f172a;
                border: 1px solid #334155;
                border-radius: 6px;
                padding: 2px 9px;
                font-size: 11px;
                font-weight: 600;
                color: #cbd5e1;
            }
            QPushButton#logActionButton:hover {
                background-color: #334155;
                border: 1px solid #38bdf8;
                color: #f8fafc;
            }
            QFrame#analysisBanner {
                background-color: rgba(14, 165, 233, 24);
                border: 1px solid rgba(56, 189, 248, 85);
                border-radius: 8px;
            }
            QFrame#waitBanner {
                background-color: rgba(245, 158, 11, 24);
                border: 1px solid rgba(251, 191, 36, 95);
                border-radius: 8px;
            }
            QFrame#card {
                background-color: #1e293b;
                border: 1px solid #334155;
                border-radius: 10px;
            }
            QLabel#cardTitle {
                font-size: 13px;
                font-weight: 700;
                color: #f1f5f9;
                background: transparent;
                padding-bottom: 2px;
            }
            QLabel#infoBar {
                background-color: #020617;
                border: 1px solid #334155;
                border-radius: 7px;
                padding: 0px 10px;
                color: #38bdf8;
                font-family: 'Consolas', 'Courier New', monospace;
                font-size: 12px;
            }
            QScrollArea, QWidget#scrollContent {
                background-color: #0f172a;
                border: none;
            }
            QSplitter::handle {
                background-color: #334155;
                border-radius: 2px;
                margin: 2px 40px;
            }
            QSplitter::handle:hover {
                background-color: #38bdf8;
            }
            QTabWidget#mainTabs::pane {
                border: 1px solid #334155;
                border-radius: 10px;
                background-color: #0f172a;
                top: -1px;
            }
            QTabBar::tab {
                background-color: #1e293b;
                color: #94a3b8;
                padding: 9px 18px;
                min-height: 20px;
                margin-right: 4px;
                border-top-left-radius: 8px;
                border-top-right-radius: 8px;
                border: 1px solid #334155;
                border-bottom: none;
                font-weight: 600;
                font-size: 13px;
            }
            QTabBar::tab:hover:!selected {
                background-color: #0f172a;
                color: #f8fafc;
            }
            QTabBar::tab:selected {
                background-color: #0f172a;
                color: #38bdf8;
                border: 1px solid #38bdf8;
                border-bottom: 2px solid #0f172a;
            }
            QComboBox {
                padding: 0px 10px;
                border: 1px solid #334155;
                border-radius: 7px;
                background-color: #020617;
                color: #f1f5f9;
                font-size: 13px;
            }
            QComboBox:focus {
                border: 1px solid #38bdf8;
            }
            QComboBox QAbstractItemView {
                background-color: #0f172a;
                color: #f1f5f9;
                border: 1px solid #334155;
                selection-background-color: #0284c7;
            }
            QLineEdit, QSpinBox {
                padding: 0px 10px;
                border: 1px solid #334155;
                border-radius: 7px;
                background-color: #020617;
                color: #f1f5f9;
                font-size: 13px;
                selection-background-color: #0284c7;
            }
            QSpinBox::up-button, QSpinBox::down-button {
                background-color: #1e293b;
                border: none;
                border-radius: 4px;
                width: 18px;
                margin: 2px;
            }
            QSpinBox::up-button:hover, QSpinBox::down-button:hover {
                background-color: #334155;
            }
            QSpinBox::up-arrow {
                image: none;
                border-left: 4px solid transparent;
                border-right: 4px solid transparent;
                border-bottom: 5px solid #38bdf8;
                width: 0;
                height: 0;
            }
            QSpinBox::down-arrow {
                image: none;
                border-left: 4px solid transparent;
                border-right: 4px solid transparent;
                border-top: 5px solid #38bdf8;
                width: 0;
                height: 0;
            }
            QLineEdit:focus, QSpinBox:focus {
                border: 1px solid #38bdf8;
                background-color: #020617;
            }
            QCheckBox {
                color: #cbd5e1;
                font-size: 12px;
                spacing: 8px;
            }
            QCheckBox::indicator {
                width: 16px;
                height: 16px;
                border-radius: 4px;
                border: 1px solid #475569;
                background-color: #020617;
            }
            QCheckBox::indicator:checked {
                background-color: #0284c7;
                border: 1px solid #38bdf8;
            }
            QLabel {
                color: #cbd5e1;
                font-size: 13px;
                font-weight: 500;
            }
            QPushButton {
                border: none;
                border-radius: 8px;
                padding: 8px 14px;
                font-size: 13px;
                font-weight: 600;
                color: #ffffff;
            }
            QPushButton:disabled {
                background-color: #1e293b;
                border: 1px solid #334155;
                color: #64748b;
            }
            QPushButton#startButton {
                background-color: #059669;
            }
            QPushButton#startButton:hover {
                background-color: #047857;
            }
            QPushButton#startButton:pressed {
                background-color: #065f46;
            }
            QPushButton#stopButton {
                background-color: #e11d48;
            }
            QPushButton#stopButton:hover {
                background-color: #be123c;
            }
            QPushButton#stopButton:pressed {
                background-color: #9f1239;
            }
            QPushButton#fbUnlockButton {
                background-color: #ea580c;
            }
            QPushButton#fbUnlockButton:hover {
                background-color: #c2410c;
            }
            QPushButton#fbUnlockButton:pressed {
                background-color: #9a3412;
            }
            QPushButton#autoTokenButton {
                background-color: #0284c7;
            }
            QPushButton#autoTokenButton:hover {
                background-color: #0369a1;
            }
            QPushButton#autoTokenButton:pressed {
                background-color: #075985;
            }
            QPushButton#statusCheckButton {
                background-color: #2563eb;
            }
            QPushButton#statusCheckButton:hover {
                background-color: #1d4ed8;
            }
            QPushButton#statusCheckButton:pressed {
                background-color: #1e40af;
            }
            QPushButton#testButton {
                background-color: #d97706;
            }
            QPushButton#testButton:hover {
                background-color: #b45309;
            }
            QPushButton#testButton:pressed {
                background-color: #92400e;
            }
            QPushButton#advancedButton, QPushButton#optimizeButton, QPushButton#clearButton {
                background-color: #334155;
                border: 1px solid #475569;
                color: #f1f5f9;
            }
            QPushButton#advancedButton:hover, QPushButton#optimizeButton:hover, QPushButton#clearButton:hover {
                background-color: #475569;
            }
            QPushButton#advancedButton:pressed, QPushButton#optimizeButton:pressed, QPushButton#clearButton:pressed {
                background-color: #1e293b;
            }
            QTextEdit {
                border: 1px solid #334155;
                border-radius: 8px;
                background-color: #020617;
                color: #e2e8f0;
                font-family: 'Consolas', 'Courier New', monospace;
                font-size: 11.5px;
                padding: 10px;
                selection-background-color: #0284c7;
            }
            QScrollBar:vertical {
                background: #0f172a;
                width: 8px;
                border-radius: 4px;
                margin: 0px;
            }
            QScrollBar::handle:vertical {
                background: #334155;
                border-radius: 4px;
                min-height: 28px;
            }
            QScrollBar::handle:vertical:hover {
                background: #475569;
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                height: 0px;
            }
            QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
                background: none;
            }
            QProgressBar {
                border: 1px solid #334155;
                border-radius: 7px;
                text-align: center;
                background-color: #020617;
                height: 22px;
                font-weight: 600;
                font-size: 12px;
                color: #e2e8f0;
            }
            QProgressBar::chunk {
                background-color: #0ea5e9;
                border-radius: 5px;
                margin: 2px;
            }
            QStatusBar {
                background-color: #0f172a;
                color: #94a3b8;
                border-top: 1px solid #334155;
                font-size: 12px;
            }
            QMessageBox {
                background-color: #1e293b;
            }
            QMessageBox QLabel {
                color: #e2e8f0;
                font-size: 13px;
            }
            QMessageBox QPushButton {
                background-color: #2563eb;
                color: #ffffff;
                border: none;
                border-radius: 6px;
                padding: 7px 18px;
                font-size: 13px;
                font-weight: 600;
                min-width: 80px;
            }
            QMessageBox QPushButton:hover {
                background-color: #1d4ed8;
            }
        """

    def open_advanced_settings(self):
        """Gelişmiş ayarlar popup'ını aç."""
        dialog = AdvancedSettingsDialog(self, self.advanced_settings, lang=self.lang)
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
        self.optimize_button.setText(i18n_tr(self.lang, "btn_optimize"))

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
        self.status_check_button.setText(i18n_tr(self.lang, "btn_status_check"))

    def _play_sound(self, kind: str = "notify"):
        """Onay veya 5 dakikalık uyarıda bloklamadan sesli bildirim çal."""
        if not self.advanced_settings.get("sound_enabled", True):
            return

        if sys.platform == "win32":
            def _beep_worker():
                try:
                    import winsound

                    if kind == "success":
                        for freq, dur in ((880, 140), (1175, 160), (1568, 260)):
                            winsound.Beep(freq, dur)
                    else:
                        winsound.Beep(988, 220)
                except Exception:
                    pass

            threading.Thread(target=_beep_worker, daemon=True).start()
        else:
            QApplication.beep()

    def update_clocks(self):
        """Üst bardaki canlı Pekin, Türkiye ve Pekin 00:00 geri sayım saatlerini güncelle."""
        if self.ntp_beijing_base is not None and self.ntp_monotonic_base is not None:
            bj_now = current_beijing_time(self.ntp_beijing_base, self.ntp_monotonic_base)
            tr_now = current_turkey_time(self.ntp_beijing_base, self.ntp_monotonic_base)
        else:
            bj_now = datetime.now(BEIJING_TZ)
            tr_now = datetime.now(TURKEY_TZ)

        self.beijing_clock_label.setText(bj_now.strftime("%H:%M:%S"))
        self.turkey_clock_label.setText(tr_now.strftime("%H:%M:%S"))

        target_bj = next_beijing_midnight(bj_now)
        remaining_sec = max(0, int((target_bj - bj_now).total_seconds()))
        rem_h, rem_m_total = divmod(remaining_sec, 3600)
        rem_m, rem_s = divmod(rem_m_total, 60)
        self.countdown_label.setText(f"{rem_h:02d}:{rem_m:02d}:{rem_s:02d}")

        if 295 <= remaining_sec <= 300:
            target_day = target_bj.strftime("%Y-%m-%d")
            if self._last_5min_alert_date != target_day:
                self._last_5min_alert_date = target_day
                self._play_sound("notify")
                if hasattr(self, "tray_icon") and self.tray_icon.isVisible():
                    self.tray_icon.showMessage(
                        i18n_tr(self.lang, "tray_5min_title"),
                        i18n_tr(self.lang, "tray_5min_msg"),
                        QSystemTrayIcon.Information,
                        5000,
                    )
                self.add_log("⏰ Pekin 00:00 kotasına 5 dakika kaldı!", "warning")

        self._clock_tick_counter += 1
        if self._clock_tick_counter % 5 == 0:
            self._refresh_wait_banner()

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
            "info": "#38bdf8",
            "success": "#34d399",
            "warning": "#fbbf24",
            "error": "#fb7185",
        }
        color = color_map.get(log_type, "#e2e8f0")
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
        self.worker.analysis_signal.connect(self._on_attack_analysis)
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
        """İşlem tamamlandığında butonları sıfırla, ses/tray bildirimi ve sonucu göster."""
        self.start_button.setEnabled(True)
        self.stop_button.setEnabled(False)
        self.test_button.setEnabled(True)

        if success:
            self._play_sound("success")
            if hasattr(self, "tray_icon") and self.tray_icon.isVisible():
                self.tray_icon.showMessage(
                    i18n_tr(self.lang, "tray_approved_title"),
                    message,
                    QSystemTrayIcon.Information,
                    6000,
                )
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

    # ═══════════════════════════════════════════════════════════════════
    # SEKME 2: FASTBOOT KİLİT AÇMA YÖNTEMLERİ (MiUnlockTool Protokolü)
    # ═══════════════════════════════════════════════════════════════════

    def _set_fb_busy(self, busy: bool):
        self.fb_login_button.setEnabled(not busy)
        self.fb_setup_button.setEnabled(not busy)
        self.fb_scan_button.setEnabled(not busy)
        self.fb_diag_button.setEnabled(not busy)
        self.fb_unlock_button.setEnabled(not busy)
        self.fb_reboot_button.setEnabled(not busy)
        self.fb_cancel_button.setEnabled(busy)
        self.tools_download_pt_button.setEnabled(not busy)

    def fb_browser_login(self):
        if self.fb_login_thread and self.fb_login_thread.isRunning():
            return

        self._set_fb_busy(True)
        self.fb_session_label.setText("⏳ Giriş bekleniyor...")
        self.fb_session_label.setStyleSheet("color: #38bdf8; font-size: 12px; font-weight: 600;")

        self.fb_login_thread = FastbootLoginThread(self)
        self.fb_login_thread.log_signal.connect(self.add_log)
        self.fb_login_thread.success_signal.connect(self._on_fb_login_success)
        self.fb_login_thread.error_signal.connect(self._on_fb_login_error)
        self.fb_login_thread.finished.connect(lambda: self._set_fb_busy(False))
        self.fb_login_thread.start()

    def _on_fb_login_success(self, data: dict):
        self.fb_passtoken_input.setText(data.get("pass_token", ""))
        self.fb_userid_input.setText(data.get("user_id", ""))
        self.fb_device_id = data.get("device_id", "")
        self.fb_service_session = data.get("service")

        zone = data.get("zone", "Singapore")
        if zone in REGION_DOMAINS:
            self.fb_region_combo.setCurrentText(zone)

        self.fb_session_label.setText(f"✅ Bağlı ({zone})")
        self.fb_session_label.setStyleSheet("color: #34d399; font-size: 12px; font-weight: 600;")
        self._persist_settings()

        QMessageBox.information(
            self,
            "✅ Oturum Hazır",
            f"Mi Hesabı unlockApi oturumu kuruldu!\nUser ID: {data.get('user_id')}\nSunucu Bölgesi: {zone}",
        )

    def _on_fb_login_error(self, error_msg: str):
        self.fb_session_label.setText("❌ Oturum hatası")
        self.fb_session_label.setStyleSheet("color: #fb7185; font-size: 12px; font-weight: 600;")
        QMessageBox.warning(self, "Fastboot Giriş Hatası", error_msg)

    def fb_setup_tools(self):
        if self.fb_setup_thread and self.fb_setup_thread.isRunning():
            return

        self._set_fb_busy(True)
        self.fb_tool_status_label.setText("⏳ Fastboot kontrol ediliyor / indiriliyor...")
        self.fb_tool_status_label.setStyleSheet("color: #38bdf8; font-size: 12px;")

        self.fb_setup_thread = FastbootSetupThread(self)
        self.fb_setup_thread.log_signal.connect(self.add_log)
        self.fb_setup_thread.ready_signal.connect(self._on_fb_setup_ready)
        self.fb_setup_thread.error_signal.connect(self._on_fb_setup_error)
        self.fb_setup_thread.finished.connect(lambda: self._set_fb_busy(False))
        self.fb_setup_thread.start()

    def _on_fb_setup_ready(self, path: str):
        self.fb_tool_status_label.setText(f"✅ Fastboot hazır: {os.path.basename(path)}")
        self.fb_tool_status_label.setStyleSheet("color: #34d399; font-size: 12px;")
        self.fb_tool_status_label.setToolTip(path)
        self.tools_pt_status_label.setText(f"✅ ADB & Fastboot hazır: {os.path.dirname(path)}")
        self.tools_pt_status_label.setStyleSheet("color: #34d399; font-size: 12px;")
        self.tools_pt_status_label.setToolTip(path)
        QMessageBox.information(self, "✅ Araçlar Hazır", f"ADB ve Fastboot kullanıma hazır:\n{os.path.dirname(path)}")

    def _on_fb_setup_error(self, err: str):
        self.fb_tool_status_label.setText("❌ Fastboot kurulamadı")
        self.fb_tool_status_label.setStyleSheet("color: #fb7185; font-size: 12px;")
        QMessageBox.warning(self, "Fastboot Kurulum Hatası", err)

    def fb_scan_device(self):
        if self.fb_scan_thread and self.fb_scan_thread.isRunning():
            return

        self._set_fb_busy(True)
        self.fb_device_info_label.setText("⏳ Fastboot cihazı taranıyor...")

        self.fb_scan_thread = FastbootScanThread(self)
        self.fb_scan_thread.log_signal.connect(self.add_log)
        self.fb_scan_thread.result_signal.connect(self._on_fb_scan_result)
        self.fb_scan_thread.error_signal.connect(self._on_fb_scan_error)
        self.fb_scan_thread.finished.connect(lambda: self._set_fb_busy(False))
        self.fb_scan_thread.start()

    def _on_fb_scan_result(self, res: dict):
        if res.get("fastboot_cmd"):
            self.fb_tool_status_label.setText(f"✅ Fastboot hazır: {os.path.basename(res['fastboot_cmd'])}")
            self.fb_tool_status_label.setStyleSheet("color: #34d399; font-size: 12px;")
            self.tools_pt_status_label.setText(f"✅ ADB & Fastboot hazır: {os.path.dirname(res['fastboot_cmd'])}")
            self.tools_pt_status_label.setStyleSheet("color: #34d399; font-size: 12px;")
        tok_preview = res["token"][:18] + "..." if len(res["token"]) > 18 else res["token"]
        self.fb_device_info_label.setText(
            f"Seri: {res['serial']} | Kod Adı: {res['product']} | "
            f"Unlocked: {res['unlocked']} | Token: {tok_preview}"
        )

    def _on_fb_scan_error(self, err: str):
        self.fb_device_info_label.setText("❌ Cihaz bulunamadı veya okunamadı")
        QMessageBox.warning(self, "Fastboot Tarama", err)

    def fb_start_unlock(self):
        pass_token = self.fb_passtoken_input.text().strip()
        user_id = self.fb_userid_input.text().strip()
        if not pass_token or not user_id:
            QMessageBox.warning(
                self,
                "Eksik Bilgi",
                "Lütfen önce 'Mi Hesabı ile Giriş Yap' butonunu kullanın veya passToken & User ID girin.",
            )
            return

        if (self.fb_prepare_thread and self.fb_prepare_thread.isRunning()) or (
            self.fb_execute_thread and self.fb_execute_thread.isRunning()
        ):
            return

        self._persist_settings()
        zone = self.fb_region_combo.currentText()
        self._set_fb_busy(True)
        self.statusBar().showMessage("Fastboot kilit açma hazırlığı yapılıyor...")

        self.fb_prepare_thread = FastbootPrepareThread(
            pass_token=pass_token,
            user_id=user_id,
            device_id=self.fb_device_id,
            zone=zone,
            service_session=self.fb_service_session,
            parent=self,
        )
        self.fb_prepare_thread.log_signal.connect(self.add_log)
        self.fb_prepare_thread.prepared_signal.connect(self._on_fb_prepared)
        self.fb_prepare_thread.error_signal.connect(self._on_fb_prepare_error)
        self.fb_prepare_thread.start()

    def _on_fb_prepared(self, payload: dict):
        self.fb_service_session = payload["service"]
        device = payload["device"]
        clear_info = payload["clear_info"]

        self._on_fb_scan_result(device)

        wipe_warning = (
            "⚠️ DİKKAT: Bu cihazın kilidi açıldığında TÜM KULLANICI VERİLERİ SİLİNECEKTİR!"
            if clear_info.get("clean_or_not", 1) == 1
            else "ℹ️ Sunucu bilgisine göre bu cihazda veri silinmeyecek."
        )
        notice_text = clear_info.get("notice") or ""

        reply = QMessageBox.question(
            self,
            "⚠️ Bootloader Kilit Açma Onayı",
            f"Cihaz Kod Adı: {device['product']} (Seri: {device['serial']})\n"
            f"Sunucu Bölgesi: {payload['zone']}\n\n"
            f"{wipe_warning}\n"
            + (f"\nSunucu Notu: {notice_text}\n" if notice_text else "")
            + "\nBootloader kilidini açmaya devam etmek istiyor musunuz?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )

        if reply != QMessageBox.Yes:
            self._set_fb_busy(False)
            self.add_log("ℹ️ Bootloader kilit açma kullanıcı tarafından iptal edildi.", "warning")
            self.statusBar().showMessage("Fastboot kilit açma iptal edildi")
            return

        client_ver = str(self.advanced_settings.get("fastboot_client_version", CLIENT_VERSION))
        self.statusBar().showMessage("Bootloader kilidi açılıyor...")
        self.fb_execute_thread = FastbootExecuteThread(payload=payload, client_version=client_ver, parent=self)
        self.fb_execute_thread.log_signal.connect(self.add_log)
        self.fb_execute_thread.wait_required_signal.connect(self._on_fb_wait_required)
        self.fb_execute_thread.finished_signal.connect(self._on_fb_execute_finished)
        self.fb_execute_thread.start()

    def _on_fb_prepare_error(self, err: str):
        self._set_fb_busy(False)
        self.statusBar().showMessage("Fastboot hazırlığı başarısız")
        QMessageBox.warning(self, "Fastboot Kilit Açma Hatası", err)

    def _on_fb_execute_finished(self, success: bool, message: str):
        self._set_fb_busy(False)
        if success:
            self.advanced_settings["fastboot_wait_until_utc"] = ""
            self.advanced_settings["fastboot_wait_product"] = ""
            self._persist_settings()
            self._refresh_wait_banner()
            self._play_sound("success")
            if hasattr(self, "tray_icon") and self.tray_icon.isVisible():
                self.tray_icon.showMessage(
                    i18n_tr(self.lang, "tray_fb_unlocked_title"),
                    message,
                    QSystemTrayIcon.Information,
                    6000,
                )
            self.statusBar().showMessage("Bootloader kilidi başarıyla açıldı!")
            QMessageBox.information(self, "🎉 Başarılı", message)
        else:
            self.statusBar().showMessage("Bootloader kilidi açılamadı")
            QMessageBox.warning(self, "⚠️ Kilit Açma Sonucu", message)

    def fb_cancel_operation(self):
        self.add_log("⛔ Fastboot işlemi iptal ediliyor...", "warning")
        if self.fb_login_thread and self.fb_login_thread.isRunning():
            self.fb_login_thread.stop()
        if self.fb_scan_thread and self.fb_scan_thread.isRunning():
            self.fb_scan_thread.stop()
        if self.fb_diag_thread and self.fb_diag_thread.isRunning():
            self.fb_diag_thread.stop()
        if self.fb_prepare_thread and self.fb_prepare_thread.isRunning():
            self.fb_prepare_thread.stop()
        self.fb_cancel_button.setEnabled(False)

    def fb_reboot_device(self):
        if self.fb_reboot_thread and self.fb_reboot_thread.isRunning():
            return

        self._set_fb_busy(True)
        self.fb_cancel_button.setEnabled(False)
        self.fb_reboot_thread = FastbootRebootThread(mode="", parent=self)
        self.fb_reboot_thread.log_signal.connect(self.add_log)
        self.fb_reboot_thread.finished_signal.connect(self._on_fb_reboot_finished)
        self.fb_reboot_thread.finished.connect(lambda: self._set_fb_busy(False))
        self.fb_reboot_thread.start()

    def _on_fb_reboot_finished(self, success: bool, msg: str):
        if success:
            QMessageBox.information(self, "🔄 Fastboot Reboot", msg)
        else:
            QMessageBox.warning(self, "⚠️ Fastboot Reboot", msg)

    # ═══════════════════════════════════════════════════════════════════
    # SEKME 3: ADB MODU & USB SÜRÜCÜ YÖNETİMİ
    # ═══════════════════════════════════════════════════════════════════

    def _set_tools_adb_busy(self, busy: bool):
        self.tools_download_pt_button.setEnabled(not busy)
        self.tools_install_driver_button.setEnabled(not busy)
        self.tools_run_miusb_button.setEnabled(not busy)
        self.tools_diag_driver_button.setEnabled(not busy)
        self.adb_scan_button.setEnabled(not busy)
        self.adb_to_fastboot_button.setEnabled(not busy)
        self.adb_to_recovery_button.setEnabled(not busy)
        self.adb_reboot_button.setEnabled(not busy)
        self.adb_restart_server_button.setEnabled(not busy)

    def tools_install_driver(self, run_exe: bool = False):
        if self.driver_install_thread and self.driver_install_thread.isRunning():
            return

        self._set_tools_adb_busy(True)
        self.tools_driver_status_label.setText("⏳ Xiaomi USB Driver indiriliyor / kuruluyor...")
        self.tools_driver_status_label.setStyleSheet("color: #38bdf8; font-size: 12px;")

        self.driver_install_thread = DriverInstallThread(run_exe=run_exe, parent=self)
        self.driver_install_thread.log_signal.connect(self.add_log)
        self.driver_install_thread.finished_signal.connect(self._on_driver_install_finished)
        self.driver_install_thread.finished.connect(lambda: self._set_tools_adb_busy(False))
        self.driver_install_thread.start()

    def _on_driver_install_finished(self, success: bool, msg: str, inf_path: str):
        if inf_path and os.path.exists(inf_path):
            self.tools_driver_status_label.setText("✅ Xiaomi USB Driver hazır (tools/xiaomi_driver)")
            self.tools_driver_status_label.setStyleSheet("color: #34d399; font-size: 12px;")
            self.tools_driver_status_label.setToolTip(inf_path)

        if success:
            QMessageBox.information(self, "🔌 Xiaomi USB Sürücü Kurulumu", msg)
        else:
            QMessageBox.warning(self, "⚠️ Xiaomi USB Sürücü Kurulumu", msg)

    def tools_open_folder(self):
        tools_dir = get_tools_dir()
        tools_dir.mkdir(parents=True, exist_ok=True)
        if sys.platform == "win32":
            os.startfile(str(tools_dir))
        else:
            QMessageBox.information(self, "📁 Araç Dizini", str(tools_dir))

    def tools_open_devmgmt(self):
        if sys.platform == "win32":
            try:
                subprocess.Popen(["mmc.exe", "devmgmt.msc"])
            except Exception as e:
                QMessageBox.warning(self, "Hata", f"Aygıt Yöneticisi açılamadı: {e}")
        else:
            QMessageBox.information(self, "Bilgi", "Aygıt Yöneticisi sadece Windows üzerinde kullanılabilir.")

    def adb_run_action(self, action: str):
        if self.adb_action_thread and self.adb_action_thread.isRunning():
            return

        self._set_tools_adb_busy(True)
        if action == "scan":
            self.adb_device_info_label.setText("⏳ ADB cihazı taranıyor...")

        self.adb_action_thread = AdbActionThread(action=action, parent=self)
        self.adb_action_thread.log_signal.connect(self.add_log)
        self.adb_action_thread.scan_result_signal.connect(self._on_adb_scan_result)
        self.adb_action_thread.action_finished_signal.connect(self._on_adb_action_finished)
        self.adb_action_thread.finished.connect(lambda: self._set_tools_adb_busy(False))
        self.adb_action_thread.start()

    def _on_adb_scan_result(self, res: dict):
        if res.get("adb_cmd"):
            self.tools_pt_status_label.setText(f"✅ ADB & Fastboot hazır: {os.path.dirname(res['adb_cmd'])}")
            self.tools_pt_status_label.setStyleSheet("color: #34d399; font-size: 12px;")
        self.adb_device_info_label.setText(
            f"Model: {res['model']} | Kod Adı: {res['device']} | "
            f"Android {res['android']} ({res['os_version']}) | Kilit: {res['locked']}"
        )

    def _on_adb_action_finished(self, success: bool, msg: str):
        if not success:
            if "taranıyor" in self.adb_device_info_label.text():
                self.adb_device_info_label.setText("❌ ADB cihazı bulunamadı veya yetkisiz")
            QMessageBox.warning(self, "⚠️ ADB İşlemi", msg)
        elif "Komut gönderildi" in msg or "yeniden başlatıldı" in msg:
            QMessageBox.information(self, "✅ ADB İşlemi", msg)

    # ═══════════════════════════════════════════════════════════════════
    # YENİ ÖZELLİKLER (v2.2.0): PROFİL, SAPMA ANALİZİ, TEŞHİS, USB, LOG, DİL
    # ═══════════════════════════════════════════════════════════════════

    def _populate_profile_combo(self):
        """Kayıtlı hesap profillerini ComboBox'a yükle."""
        profiles = self.advanced_settings.get("profiles") or []
        active_name = str(self.advanced_settings.get("active_profile") or "").strip()

        self.profile_combo.blockSignals(True)
        self.profile_combo.clear()
        self.profile_combo.addItem(i18n_tr(self.lang, "profile_placeholder"), "")
        selected_idx = 0
        for item in profiles:
            if not isinstance(item, dict):
                continue
            name = str(item.get("name") or "").strip()
            if not name:
                continue
            self.profile_combo.addItem(f"👤 {name}", name)
            if active_name and name.lower() == active_name.lower():
                selected_idx = self.profile_combo.count() - 1
        self.profile_combo.setCurrentIndex(selected_idx)
        self.profile_combo.blockSignals(False)

    def _on_profile_selected(self, index: int):
        profile_name = str(self.profile_combo.itemData(index) or "").strip()
        self.advanced_settings["active_profile"] = profile_name
        if not profile_name:
            self._persist_settings()
            return

        profile = get_profile_by_name(self.advanced_settings.get("profiles") or [], profile_name)
        if not profile:
            return

        self.token_input.setText(profile.get("token", ""))
        self.userid_input.setText(profile.get("user_id", ""))
        if profile.get("fastboot_pass_token"):
            self.fb_passtoken_input.setText(profile["fastboot_pass_token"])
        if profile.get("fastboot_user_id"):
            self.fb_userid_input.setText(profile["fastboot_user_id"])
        if profile.get("fastboot_device_id"):
            self.fb_device_id = profile["fastboot_device_id"]
        region = profile.get("fastboot_region", "Singapore")
        if region in REGION_DOMAINS:
            self.fb_region_combo.setCurrentText(region)
        self.fb_service_session = None

        self._persist_settings()
        self.add_log(f"👤 Profil yüklendi: {profile_name}", "info")

    def save_current_profile(self):
        """Mevcut Token / User ID / Fastboot oturum alanlarını isimlendirilmiş profil olarak kaydet."""
        suggested = str(self.profile_combo.currentData() or "").strip()
        if not suggested and self.userid_input.text().strip():
            suggested = f"Xiaomi_{self.userid_input.text().strip()}"

        name, ok = QInputDialog.getText(
            self,
            "👤 Profil Kaydet" if self.lang == "tr" else "👤 Save Profile",
            "Profil adı girin:" if self.lang == "tr" else "Enter profile name:",
            QLineEdit.Normal,
            suggested,
        )
        if not ok or not str(name).strip():
            return

        clean_name = str(name).strip()
        profiles = upsert_profile(
            self.advanced_settings.get("profiles") or [],
            {
                "name": clean_name,
                "token": self.token_input.text().strip(),
                "user_id": self.userid_input.text().strip(),
                "fastboot_pass_token": self.fb_passtoken_input.text().strip(),
                "fastboot_user_id": self.fb_userid_input.text().strip(),
                "fastboot_device_id": self.fb_device_id,
                "fastboot_region": self.fb_region_combo.currentText(),
            },
        )
        self.advanced_settings["profiles"] = profiles
        self.advanced_settings["active_profile"] = clean_name
        self._persist_settings()
        self._populate_profile_combo()
        self.add_log(f"✅ Hesap profili kaydedildi: {clean_name}", "success")

    def delete_selected_profile(self):
        """Seçili hesap profilini sil."""
        profile_name = str(self.profile_combo.currentData() or "").strip()
        if not profile_name:
            QMessageBox.information(
                self,
                "👤 Profil",
                "Silmek için önce kayıtlı bir profil seçin." if self.lang == "tr" else "Select a saved profile first.",
            )
            return

        reply = QMessageBox.question(
            self,
            "🗑️ Profil Sil",
            f"'{profile_name}' profili silinsin mi?" if self.lang == "tr" else f"Delete profile '{profile_name}'?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return

        self.advanced_settings["profiles"] = delete_profile(
            self.advanced_settings.get("profiles") or [], profile_name
        )
        self.advanced_settings["active_profile"] = ""
        self._persist_settings()
        self._populate_profile_combo()
        self.add_log(f"🗑️ Profil silindi: {profile_name}", "warning")

    def _render_analysis_banner(self):
        if not self._last_analysis:
            self.analysis_frame.setVisible(False)
            return

        a = self._last_analysis
        verdict = a["verdict_en"] if self.lang == "en" else a["verdict_tr"]
        rec_ms = int(a["recommended_feedtime_ms"])
        self._recommended_feedtime_ms = rec_ms
        if self.lang == "en":
            summary = (
                f"📊 Drift Analysis: {verdict} | Median RTT: {a['median_rtt_ms']:.0f}ms | "
                f"Server Times: {a['first_server_time']}~{a['last_server_time']} | Suggested Feedtime: {rec_ms}ms"
            )
        else:
            summary = (
                f"📊 Sapma Analizi: {verdict} | Medyan RTT: {a['median_rtt_ms']:.0f}ms | "
                f"Sunucu Saatleri: {a['first_server_time']}~{a['last_server_time']} | Önerilen Feedtime: {rec_ms}ms"
            )
        self.analysis_label.setText(summary)
        self.apply_feedtime_button.setText(i18n_tr(self.lang, "btn_apply_feedtime", ms=rec_ms))
        self.analysis_frame.setVisible(True)

    def _on_attack_analysis(self, analysis: dict):
        self._last_analysis = analysis
        self._render_analysis_banner()

    def apply_recommended_feedtime(self):
        if self._recommended_feedtime_ms is None:
            return
        self.feedtime_spin.setValue(int(self._recommended_feedtime_ms))
        self._persist_settings()
        self.add_log(f"⚡ Önerilen Feedtime uygulandı: {self._recommended_feedtime_ms}ms", "success")

    def _on_fb_wait_required(self, hours: int, product: str, desc_en: str):
        """Xiaomi 20036 bekleme süresi döndürdüğünde hedef zamanı kaydet ve canlı sayacı başlat."""
        wait_until_iso = compute_wait_until_utc(hours)
        self.advanced_settings["fastboot_wait_until_utc"] = wait_until_iso
        self.advanced_settings["fastboot_wait_product"] = product
        self._persist_settings()
        self._refresh_wait_banner()
        self.add_log(
            f"⏳ Bekleme sayacı başlatıldı ({product}): {hours} saat ({desc_en})",
            "warning",
        )

    def _refresh_wait_banner(self):
        wait_iso = str(self.advanced_settings.get("fastboot_wait_until_utc") or "").strip()
        product = str(self.advanced_settings.get("fastboot_wait_product") or "Cihaz").strip() or "Cihaz"
        info = format_wait_remaining(wait_iso, lang=self.lang)
        if not info.get("active"):
            self.fb_wait_frame.setVisible(False)
            return

        if info.get("expired"):
            self.fb_wait_label.setText(i18n_tr(self.lang, "wait_expired", product=product))
            self.fb_wait_label.setStyleSheet("color: #34d399; font-size: 12px; font-weight: 600; background: transparent;")
        else:
            self.fb_wait_label.setText(
                i18n_tr(
                    self.lang,
                    "wait_banner_prefix",
                    product=product,
                    remaining=info["text"],
                    target=info["target_str"],
                )
            )
            self.fb_wait_label.setStyleSheet("color: #fde68a; font-size: 12px; font-weight: 600; background: transparent;")
        self.fb_wait_frame.setVisible(True)

    def clear_fb_wait_timer(self):
        self.advanced_settings["fastboot_wait_until_utc"] = ""
        self.advanced_settings["fastboot_wait_product"] = ""
        self._persist_settings()
        self.fb_wait_frame.setVisible(False)

    def _is_usb_busy(self) -> bool:
        threads = (
            self.fb_setup_thread,
            self.fb_scan_thread,
            self.fb_prepare_thread,
            self.fb_execute_thread,
            self.fb_reboot_thread,
            self.fb_diag_thread,
            self.driver_install_thread,
            self.driver_diag_thread,
            self.adb_action_thread,
        )
        return any(t is not None and t.isRunning() for t in threads)

    def _poll_usb_device(self):
        if self._is_usb_busy():
            return
        if self.usb_monitor_thread and self.usb_monitor_thread.isRunning():
            return
        self.usb_monitor_thread = UsbMonitorThread(self)
        self.usb_monitor_thread.result_signal.connect(self._on_usb_status_detected)
        self.usb_monitor_thread.start()

    def _on_usb_status_detected(self, res: dict):
        self._last_usb_state = res or {"mode": "none", "serial": "", "state": "", "count": 0}
        self._refresh_usb_badge()

    def _refresh_usb_badge(self):
        res = self._last_usb_state or {}
        mode = res.get("mode", "none")
        serial = str(res.get("serial") or "")
        short_serial = serial[:10] + ("…" if len(serial) > 10 else "")
        state = str(res.get("state") or "")

        if mode == "fastboot":
            self.usb_status_badge.setText(i18n_tr(self.lang, "usb_fastboot", serial=short_serial))
            self.usb_status_badge.setStyleSheet(
                "background-color: rgba(234, 88, 12, 38); color: #fb923c; border: 1px solid rgba(251, 146, 60, 110); "
                "border-radius: 10px; padding: 2px 9px; font-size: 11px; font-weight: 600;"
            )
            self.usb_status_badge.setToolTip(f"Fastboot: {serial}")
        elif mode == "adb":
            if state == "device":
                self.usb_status_badge.setText(i18n_tr(self.lang, "usb_adb", serial=short_serial))
                self.usb_status_badge.setStyleSheet(
                    "background-color: rgba(16, 185, 129, 36); color: #34d399; border: 1px solid rgba(52, 211, 153, 100); "
                    "border-radius: 10px; padding: 2px 9px; font-size: 11px; font-weight: 600;"
                )
            elif state == "unauthorized":
                self.usb_status_badge.setText(i18n_tr(self.lang, "usb_adb_unauth"))
                self.usb_status_badge.setStyleSheet(
                    "background-color: rgba(245, 158, 11, 36); color: #fbbf24; border: 1px solid rgba(251, 191, 36, 100); "
                    "border-radius: 10px; padding: 2px 9px; font-size: 11px; font-weight: 600;"
                )
            else:
                self.usb_status_badge.setText(i18n_tr(self.lang, "usb_adb_other", state=state))
                self.usb_status_badge.setStyleSheet(
                    "background-color: rgba(245, 158, 11, 36); color: #fbbf24; border: 1px solid rgba(251, 191, 36, 100); "
                    "border-radius: 10px; padding: 2px 9px; font-size: 11px; font-weight: 600;"
                )
            self.usb_status_badge.setToolTip(f"ADB ({state}): {serial}")
        elif mode == "no_tools":
            self.usb_status_badge.setText(i18n_tr(self.lang, "usb_no_tools"))
            self.usb_status_badge.setStyleSheet("")
            self.usb_status_badge.setToolTip("ADB/Fastboot henüz tools/ klasöründe yok")
        else:
            self.usb_status_badge.setText(i18n_tr(self.lang, "usb_none"))
            self.usb_status_badge.setStyleSheet("")
            self.usb_status_badge.setToolTip("")

    def fb_run_diagnostics(self):
        if self.fb_diag_thread and self.fb_diag_thread.isRunning():
            return

        self._set_fb_busy(True)
        self.fb_diag_thread = FastbootDiagThread(self)
        self.fb_diag_thread.log_signal.connect(self.add_log)
        self.fb_diag_thread.result_signal.connect(self._on_fb_diag_result)
        self.fb_diag_thread.error_signal.connect(self._on_fb_diag_error)
        self.fb_diag_thread.finished.connect(lambda: self._set_fb_busy(False))
        self.fb_diag_thread.start()

    def _on_fb_diag_result(self, res: dict):
        v = res.get("vars") or {}
        if res.get("fastboot_cmd"):
            self.fb_tool_status_label.setText(
                i18n_tr(self.lang, "fb_tool_ready", name=os.path.basename(res["fastboot_cmd"]))
            )
            self.fb_tool_status_label.setStyleSheet("color: #34d399; font-size: 12px; background: transparent;")
        self.fb_device_info_label.setText(
            f"Seri: {res['serial']} | Product: {v.get('product', '—')} | "
            f"Unlocked: {v.get('unlocked', '—')} | Slot: {v.get('current-slot', '—')} | ARB: {v.get('anti', '—')}"
        )
        msg = (
            f"Seri No: {res['serial']}\n"
            f"Product (Kod Adı): {v.get('product', '—')}\n"
            f"Unlocked (Kilit Açık): {v.get('unlocked', '—')}\n"
            f"Aktif Slot (current-slot): {v.get('current-slot', '—')} (Toplam: {v.get('slot-count', '—')})\n"
            f"Anti-Rollback (anti): {v.get('anti', '—')}\n"
            f"Secure Boot (secure): {v.get('secure', '—')}\n"
            f"Bootloader Sürümü: {v.get('version-bootloader', '—')}\n"
            f"SerialNo Var: {v.get('serialno', '—')}"
        )
        QMessageBox.information(self, "🔎 Fastboot Cihaz Teşhisi", msg)

    def _on_fb_diag_error(self, err: str):
        QMessageBox.warning(self, "⚠️ Fastboot Teşhis", err)

    def tools_diagnose_drivers(self):
        if self.driver_diag_thread and self.driver_diag_thread.isRunning():
            return

        self._set_tools_adb_busy(True)
        self.driver_diag_thread = DriverDiagThread(self)
        self.driver_diag_thread.log_signal.connect(self.add_log)
        self.driver_diag_thread.result_signal.connect(self._on_driver_diag_result)
        self.driver_diag_thread.error_signal.connect(self._on_driver_diag_error)
        self.driver_diag_thread.finished.connect(lambda: self._set_tools_adb_busy(False))
        self.driver_diag_thread.start()

    def _on_driver_diag_result(self, res: dict):
        healthy = res.get("healthy_devices") or []
        problems = res.get("problem_devices") or []
        inf_ok = res.get("driver_inf_exists", False)

        lines = [
            f"Yerel Xiaomi INF Paketi: {'✅ Hazır' if inf_ok else '⚠️ İndirilmemiş'}",
            f"Sağlıklı Android/Xiaomi USB Aygıtı: {len(healthy)}",
            f"Sorunlu / Sürücü Eksik Aygıt (Sarı Ünlem): {len(problems)}",
        ]
        if problems:
            lines.append("\n⚠️ Sorunlu Aygıtlar:")
            for d in problems[:6]:
                lines.append(f"• {d.get('FriendlyName') or 'Bilinmeyen Aygıt'} [{d.get('Status')}]")
            lines.append("\nÇözüm: 'Xiaomi USB Driver Kur' veya 'MiUsbDriver.exe' butonunu çalıştırın.")
            self.add_log(f"⚠️ Sürücü teşhisi: {len(problems)} sorunlu aygıt tespit edildi.", "warning")
            QMessageBox.warning(self, "🩺 Windows Sürücü Teşhisi", "\n".join(lines))
        else:
            if healthy:
                lines.append("\n✅ Algılanan Aygıtlar:")
                for d in healthy[:6]:
                    lines.append(f"• {d.get('FriendlyName') or d.get('InstanceId')}")
            else:
                lines.append("\nℹ️ Şu anda USB ile bağlı aktif Android/Xiaomi aygıtı görünmüyor.")
            self.add_log(
                f"✅ Sürücü teşhisi tamamlandı (Sağlıklı: {len(healthy)}, Sorunlu: {len(problems)}).",
                "success",
            )
            QMessageBox.information(self, "🩺 Windows Sürücü Teşhisi", "\n".join(lines))

    def _on_driver_diag_error(self, err: str):
        QMessageBox.warning(self, "⚠️ Sürücü Teşhisi", err)

    def copy_safe_log(self):
        """Token, passToken, serviceToken ve User ID bilgilerini maskeleyerek günlüğü panoya kopyala."""
        raw_text = self.log_text.toPlainText()
        if not raw_text.strip():
            return
        secrets = [
            self.token_input.text().strip(),
            self.userid_input.text().strip(),
            self.fb_passtoken_input.text().strip(),
            self.fb_userid_input.text().strip(),
        ]
        placeholder = "***HIDDEN***" if self.lang == "en" else "***GİZLENDİ***"
        safe_text = mask_sensitive_text(raw_text, secrets=secrets, placeholder=placeholder)
        QApplication.clipboard().setText(safe_text)
        msg = i18n_tr(self.lang, "copied_safe_log_status")
        self.statusBar().showMessage(msg, 4000)
        self.add_log(f"📋 {msg}", "success")

    def open_logs_folder(self):
        """logs/ klasörünü aç."""
        log_dir = os.path.join(get_app_dir(), "logs")
        os.makedirs(log_dir, exist_ok=True)
        if sys.platform == "win32":
            os.startfile(log_dir)
        else:
            QMessageBox.information(self, "📁 Log Klasörü", log_dir)

    def check_for_updates(self, silent: bool = False):
        """GitHub Releases API üzerinden güncelleme kontrolü başlat."""
        repo = str(self.advanced_settings.get("github_repo") or "").strip()
        if not repo:
            if not silent:
                entered, ok = QInputDialog.getText(
                    self,
                    "🔄 Güncelleme Kontrolü",
                    "GitHub depo adını girin (örn: kullanici/hyperosunlocker):"
                    if self.lang == "tr"
                    else "Enter GitHub repository (e.g. owner/hyperosunlocker):",
                )
                if not ok or not str(entered).strip():
                    return
                repo = str(entered).strip().strip("/")
                self.advanced_settings["github_repo"] = repo
                self._persist_settings()
            else:
                return

        if self.update_check_thread and self.update_check_thread.isRunning():
            return

        self._update_check_silent = silent
        self.update_check_button.setEnabled(False)
        self.update_check_thread = UpdateCheckThread(repo, self)
        self.update_check_thread.result_signal.connect(self._on_update_check_result)
        self.update_check_thread.finished.connect(lambda: self.update_check_button.setEnabled(True))
        self.update_check_thread.start()

    def _on_update_check_result(self, res: dict):
        silent = getattr(self, "_update_check_silent", False)
        if not res.get("ok"):
            err = res.get("error", "Güncelleme kontrolü başarısız.")
            if not silent:
                QMessageBox.warning(self, "🔄 Güncelleme Kontrolü", err)
            return

        if res.get("has_update"):
            latest = res.get("latest_version", "")
            url = res.get("html_url", "")
            self.add_log(f"🆕 Yeni sürüm mevcut: v{latest} (Mevcut: v{APP_VERSION}) -> {url}", "warning")
            reply = QMessageBox.question(
                self,
                "🆕 Yeni Güncelleme Mevcut!",
                f"Yeni sürüm yayınlandı: v{latest}\nMevcut sürümünüz: v{APP_VERSION}\n\n"
                f"İndirme sayfası tarayıcıda açılsın mı?\n{url}",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.Yes,
            )
            if reply == QMessageBox.Yes and url:
                webbrowser.open(url)
        else:
            self.add_log(f"✅ Güncelsiniz (v{APP_VERSION}).", "info")
            if not silent:
                QMessageBox.information(
                    self,
                    "🔄 Güncelleme Kontrolü",
                    f"En güncel sürümü kullanıyorsunuz: v{APP_VERSION}",
                )

    def toggle_language(self):
        """Arayüz dilini Türkçe (TR) ve İngilizce (EN) arasında değiştir."""
        self.lang = "en" if self.lang == "tr" else "tr"
        self.advanced_settings["language"] = self.lang
        self._persist_settings()
        self.apply_language()
        self.add_log(
            "🌐 Language switched to English (EN)" if self.lang == "en" else "🌐 Arayüz dili Türkçe (TR) yapıldı",
            "info",
        )

    def apply_language(self):
        """Seçili dile göre tüm statik ve yarı-dinamik UI metinlerini anında güncelle."""
        L = self.lang
        self.setWindowTitle(i18n_tr(L, "window_title", app_name=APP_NAME, version=APP_VERSION))
        self.title_label.setText(i18n_tr(L, "header_title"))
        self.countdown_caption.setText(i18n_tr(L, "clock_countdown"))
        self.bj_caption.setText(i18n_tr(L, "clock_bj"))
        self.tr_caption.setText(i18n_tr(L, "clock_tr"))
        self.ntp_refresh_button.setToolTip(i18n_tr(L, "ntp_tooltip"))
        self.lang_button.setText(i18n_tr(L, "lang_toggle_btn"))
        self.lang_button.setToolTip(i18n_tr(L, "lang_tooltip"))

        self.tabs.setTabText(0, i18n_tr(L, "tab_1"))
        self.tabs.setTabText(1, i18n_tr(L, "tab_2"))
        self.tabs.setTabText(2, i18n_tr(L, "tab_3"))

        self.s1_card_title.setText(i18n_tr(L, "card_s1_settings"))
        self.s1_ctrl_title.setText(i18n_tr(L, "card_s1_ctrl"))
        self.fb_auth_title.setText(i18n_tr(L, "card_fb_auth"))
        self.fb_dev_title.setText(i18n_tr(L, "card_fb_dev"))
        self.tools_card_title.setText(i18n_tr(L, "card_tools"))
        self.adb_card_title.setText(i18n_tr(L, "card_adb"))
        self.log_title.setText(i18n_tr(L, "card_log"))

        self.profile_label.setText(i18n_tr(L, "profile_label"))
        if self.profile_combo.count() > 0:
            self.profile_combo.setItemText(0, i18n_tr(L, "profile_placeholder"))
        self.profile_save_btn.setText(i18n_tr(L, "btn_profile_save"))
        self.profile_delete_btn.setText(i18n_tr(L, "btn_profile_delete"))

        self.auto_token_button.setText(i18n_tr(L, "btn_auto_token"))
        self.status_check_button.setText(i18n_tr(L, "btn_status_check"))
        self.status_check_button.setToolTip(i18n_tr(L, "status_check_tooltip"))
        self.token_label.setText(i18n_tr(L, "lbl_token"))
        self.token_input.setPlaceholderText(i18n_tr(L, "ph_token"))
        self.userid_label.setText(i18n_tr(L, "lbl_userid"))
        self.userid_input.setPlaceholderText(i18n_tr(L, "ph_userid"))
        self.save_creds_checkbox.setText(i18n_tr(L, "chk_save_creds"))
        self.thread_label.setText(i18n_tr(L, "lbl_thread"))
        self.feedtime_label.setText(i18n_tr(L, "lbl_feedtime"))
        self.optimize_button.setText(i18n_tr(L, "btn_optimize"))
        self.optimize_button.setToolTip(i18n_tr(L, "optimize_tooltip"))
        self.advanced_button.setText(i18n_tr(L, "btn_advanced"))
        self.start_button.setText(i18n_tr(L, "btn_start"))
        self.stop_button.setText(i18n_tr(L, "btn_stop"))
        self.test_button.setText(i18n_tr(L, "btn_test"))
        self.clear_button.setText(i18n_tr(L, "btn_clear"))

        self.fb_login_button.setText(i18n_tr(L, "btn_fb_login"))
        self.fb_pt_label.setText(i18n_tr(L, "lbl_fb_passtoken"))
        self.fb_passtoken_input.setPlaceholderText(i18n_tr(L, "ph_fb_passtoken"))
        self.fb_uid_label.setText(i18n_tr(L, "lbl_fb_userid"))
        self.fb_userid_input.setPlaceholderText(i18n_tr(L, "ph_fb_userid"))
        self.fb_region_label.setText(i18n_tr(L, "lbl_fb_region"))
        self.fb_save_session_checkbox.setText(i18n_tr(L, "chk_fb_save"))
        self.fb_setup_button.setText(i18n_tr(L, "btn_fb_setup"))
        self.fb_scan_button.setText(i18n_tr(L, "btn_fb_scan"))
        self.fb_diag_button.setText(i18n_tr(L, "btn_fb_diag"))
        self.fb_unlock_button.setText(i18n_tr(L, "btn_fb_unlock"))
        self.fb_cancel_button.setText(i18n_tr(L, "btn_fb_cancel"))
        self.fb_reboot_button.setText(i18n_tr(L, "btn_fb_reboot"))
        self.fb_reboot_button.setToolTip(i18n_tr(L, "fb_reboot_tooltip"))

        self.tools_dir_label.setText(i18n_tr(L, "tools_dir_prefix", path=get_tools_dir()))
        existing_fb = find_fastboot()
        existing_adb = find_adb()
        existing_inf = find_usb_driver_inf()
        self.fb_tool_status_label.setText(
            i18n_tr(L, "fb_tool_ready", name=os.path.basename(existing_fb))
            if existing_fb
            else i18n_tr(L, "fb_tool_missing")
        )
        self.tools_pt_status_label.setText(
            i18n_tr(L, "tools_pt_ready", path=os.path.dirname(existing_adb))
            if existing_adb
            else i18n_tr(L, "tools_pt_missing")
        )
        self.tools_driver_status_label.setText(
            i18n_tr(L, "tools_drv_ready") if existing_inf else i18n_tr(L, "tools_drv_missing")
        )

        self.tools_download_pt_button.setText(i18n_tr(L, "btn_dl_pt"))
        self.tools_install_driver_button.setText(i18n_tr(L, "btn_install_driver"))
        self.tools_run_miusb_button.setText(i18n_tr(L, "btn_run_miusb"))
        self.tools_run_miusb_button.setToolTip(i18n_tr(L, "miusb_tooltip"))
        self.tools_open_folder_button.setText(i18n_tr(L, "btn_open_tools"))
        self.tools_diag_driver_button.setText(i18n_tr(L, "btn_diag_driver"))
        self.tools_devmgmt_button.setText(i18n_tr(L, "btn_devmgmt"))

        self.adb_scan_button.setText(i18n_tr(L, "btn_adb_scan"))
        self.adb_to_fastboot_button.setText(i18n_tr(L, "btn_adb_fastboot"))
        self.adb_to_recovery_button.setText(i18n_tr(L, "btn_adb_recovery"))
        self.adb_reboot_button.setText(i18n_tr(L, "btn_adb_reboot"))
        self.adb_restart_server_button.setText(i18n_tr(L, "btn_adb_restart"))
        self.adb_clear_button.setText(i18n_tr(L, "btn_adb_clear"))

        self.copy_safe_log_button.setText(i18n_tr(L, "btn_copy_safe_log"))
        self.copy_safe_log_button.setToolTip(i18n_tr(L, "copy_safe_log_tooltip"))
        self.open_logs_button.setText(i18n_tr(L, "btn_open_logs"))
        self.update_check_button.setText(i18n_tr(L, "btn_check_update"))

        self.tray_show_action.setText(i18n_tr(L, "tray_show"))
        self.tray_hide_action.setText(i18n_tr(L, "tray_hide"))
        self.tray_quit_action.setText(i18n_tr(L, "tray_quit"))

        self._refresh_usb_badge()
        self._refresh_wait_banner()
        self._render_analysis_banner()
        self.statusBar().showMessage(i18n_tr(L, "status_ready", version=APP_VERSION))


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
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("hyperosunlocker.app.2.2")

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
                background-color: #0f172a;
                border: 2px solid #38bdf8;
                border-radius: 12px;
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
