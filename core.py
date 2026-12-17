"""
HyperOS Bootloader Unlocker - Shared Core Module
Copyright © 2026 SerdarOnline
https://forum.miuiturkiye.net/uyeler/serdaronline.99036/
MiuiTürkiye Forum: https://forum.miuiturkiye.net/
"""

import base64
from concurrent.futures import ThreadPoolExecutor, as_completed
import ctypes
import hashlib
import json
import os
import random
import re
import socket
import statistics
import sys
import threading
import time
from datetime import datetime, timedelta, timezone

import ntplib
import urllib3

# ═══════════════════════════════════════════════════════════════════
# SABİTLER VE YAPILANDIRMA
# ═══════════════════════════════════════════════════════════════════

APP_NAME = "HyperOS Bootloader Unlocker"
APP_VERSION = "2.0.0"
APP_VERSION_TUPLE = (2, 0, 0, 0)
COPYRIGHT = "Copyright © 2026 SerdarOnline"

UNLOCK_URL = "https://sgp-api.buy.mi.com/bbs/api/global/apply/bl-auth"
CHECK_URL = "https://sgp-api.buy.mi.com/bbs/api/global/user/bl-switch/state"
PREWARM_URL = "https://sgp-api.buy.mi.com/generate_204"
API_HOST = "sgp-api.buy.mi.com"

DEFAULT_VERSION_CODE = "500411"
DEFAULT_VERSION_NAME = "5.4.11"

# Pekin Saati (UTC+8, yıl boyunca sabit) ve Türkiye Saati (UTC+3, yıl boyunca sabit)
BEIJING_TZ = timezone(timedelta(hours=8))
TURKEY_TZ = timezone(timedelta(hours=3))

NTP_SERVERS = [
    "time.cloudflare.com",
    "time.google.com",
    "pool.ntp.org",
    "ntp.aliyun.com",
    "time.windows.com",
]

DEFAULT_SETTINGS = {
    "token": "",
    "user_id": "",
    "save_credentials": False,
    "thread_count": 10,
    "feedtime_ms": 450,
    "retry_attempts": 2,
    "staggered_delay_ms": 5,
    "request_timeout": 2.0,
    "dns_prefetch": True,
    "check_status_before": True,
    "check_status_after": True,
    "version_code": DEFAULT_VERSION_CODE,
    "version_name": DEFAULT_VERSION_NAME,
}

# ═══════════════════════════════════════════════════════════════════
# 🔒 LİSANS KORUMA SİSTEMİ - By SerdarOnline
# Bu kod SerdarOnline tarafından geliştirilmiştir.
# Telif hakkı koruması aktiftir. Yetkisiz değişiklik yasaktır.
# ═══════════════════════════════════════════════════════════════════

_LICENSE_SIGNATURE = "Q0hBUkFDVEVSaXplZEJ5U2VyZGFyT25saW5l"  # Base64: "CHARACTERizedBySerdarOnline"
_AUTHOR_HASH = "db4d3b2745ec26c7dde4fc0896a35a22"  # MD5 of "By SerdarOnline"
_INTEGRITY_KEY = "U2VyZGFyT25saW5l"  # Base64: "SerdarOnline"


def verify_license() -> bool:
    """Lisans doğrulama - Bu fonksiyon silinirse program çalışmaz."""
    try:
        decoded = base64.b64decode(_LICENSE_SIGNATURE).decode("utf-8")
        if "SerdarOnline" not in decoded:
            return False

        author_text = "By SerdarOnline"
        calculated_hash = hashlib.md5(author_text.encode("utf-8")).hexdigest()
        if calculated_hash != _AUTHOR_HASH:
            return False

        integrity = base64.b64decode(_INTEGRITY_KEY).decode("utf-8")
        if integrity != "SerdarOnline":
            return False

        return True
    except Exception:
        return False


def check_author_integrity(gui_mode: bool = False) -> None:
    """Yazar bilgisi kontrolü - By SerdarOnline."""
    if not verify_license():
        msg = (
            "⚠️ LİSANS DOĞRULAMA HATASI\n\n"
            "Bu yazılım SerdarOnline tarafından geliştirilmiştir.\n"
            "Telif hakkı koruması ihlal edilmiştir.\n\n"
            "Yetkisiz değişiklik tespit edildi.\n"
            "Program sonlandırılıyor.\n\n"
            "© 2026 SerdarOnline - Tüm hakları saklıdır."
        )
        if gui_mode and sys.platform == "win32":
            ctypes.windll.user32.MessageBoxW(0, msg, "Lisans Hatası - By SerdarOnline", 0x10)
        else:
            print(f"\n{msg}")
        sys.exit(1)


# ═══════════════════════════════════════════════════════════════════
# DOSYA YOLLARI VE KALICI AYARLAR
# ═══════════════════════════════════════════════════════════════════

def get_app_dir() -> str:
    """Uygulama çalışma dizinini döndür (EXE veya script)."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def get_resource_path(filename: str) -> str:
    """PyInstaller --onefile uyumlu kaynak dosya yolu döndür."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return os.path.join(sys._MEIPASS, filename)
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), filename)


def get_settings_path() -> str:
    """Ayarlar JSON dosya yolunu döndür."""
    return os.path.join(get_app_dir(), "settings.json")


def load_settings() -> dict:
    """settings.json dosyasından ayarları yükle; yoksa varsayılanları döndür."""
    settings = dict(DEFAULT_SETTINGS)
    path = get_settings_path()
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            if isinstance(loaded, dict):
                for key, default_val in DEFAULT_SETTINGS.items():
                    if key in loaded:
                        settings[key] = loaded[key]
        except Exception:
            pass
    return settings


def save_settings(settings: dict) -> bool:
    """Ayarları settings.json dosyasına kaydet."""
    data = dict(DEFAULT_SETTINGS)
    if isinstance(settings, dict):
        for key in DEFAULT_SETTINGS:
            if key in settings:
                data[key] = settings[key]

    if not data.get("save_credentials", False):
        data["token"] = ""
        data["user_id"] = ""

    try:
        with open(get_settings_path(), "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        return True
    except Exception:
        return False


# ═══════════════════════════════════════════════════════════════════
# THREAD-SAFE OTURUM LOGLAYICI
# ═══════════════════════════════════════════════════════════════════

class SessionLogger:
    """Thread-safe kalıcı log dosyası yöneticisi."""

    def __init__(self, prefix: str = "hyperosunlocker"):
        self._lock = threading.Lock()
        self._closed = False
        log_dir = os.path.join(get_app_dir(), "logs")
        os.makedirs(log_dir, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.file_path = os.path.join(log_dir, f"{prefix}_{timestamp}.log")

        try:
            with open(self.file_path, "w", encoding="utf-8") as f:
                f.write("=" * 60 + "\n")
                f.write(f"{APP_NAME} v{APP_VERSION} - Log Dosyası\n")
                f.write(f"Başlangıç: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                f.write(f"{COPYRIGHT}\n")
                f.write("=" * 60 + "\n\n")
        except Exception:
            pass

    @staticmethod
    def _clean_text(message: str) -> str:
        clean = re.sub(r"\033\[[0-9;]+m", "", str(message))
        clean = re.sub(r"<[^>]+>", "", clean)
        return clean

    def write(self, message: str, level: str = "INFO") -> None:
        """Log satırını güvenli şekilde dosyaya ekle."""
        clean_message = self._clean_text(message)
        timestamp_now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self._lock:
            if self._closed:
                return
            try:
                with open(self.file_path, "a", encoding="utf-8") as f:
                    f.write(f"[{timestamp_now}] [{level.upper()}] {clean_message}\n")
            except Exception:
                pass

    def write_separator(self, title: str = "LOG TEMİZLENDİ - Yeni Oturum Başladı") -> None:
        """Log dosyasına ayırıcı başlık ekle."""
        with self._lock:
            if self._closed:
                return
            try:
                with open(self.file_path, "a", encoding="utf-8") as f:
                    f.write("\n" + "-" * 60 + "\n")
                    f.write(f"{title}\n")
                    f.write("-" * 60 + "\n\n")
            except Exception:
                pass

    def close(self, reason: str = "Program Kapandı") -> None:
        """Oturum kapanış bilgisini log dosyasına yaz."""
        with self._lock:
            if self._closed:
                return
            self._closed = True
            try:
                with open(self.file_path, "a", encoding="utf-8") as f:
                    f.write("\n" + "=" * 60 + "\n")
                    f.write(f"{reason}: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                    f.write("=" * 60 + "\n")
            except Exception:
                pass


# ═══════════════════════════════════════════════════════════════════
# HTTP / HEADER / DEVICE ID YARDIMCILARI
# ═══════════════════════════════════════════════════════════════════

def generate_device_id() -> str:
    """Rastgele SHA-1 tabanlı deviceId üret."""
    return hashlib.sha1(f"{random.random()}{time.time()}".encode()).hexdigest().upper()


def get_user_agents(version_name: str = DEFAULT_VERSION_NAME) -> list:
    """İstek rotasyonu için güncel Xiaomi Community / OkHttp User-Agent listesi."""
    ver = (version_name or DEFAULT_VERSION_NAME).strip()
    return [
        f"Mozilla/5.0 (Linux; Android 15; Xiaomi 15 Pro) XiaomiCommunity/{ver}",
        f"Mozilla/5.0 (Linux; Android 14; Xiaomi 14 Pro) XiaomiCommunity/{ver}",
        f"Mozilla/5.0 (Linux; Android 14; Redmi Note 13 Pro) XiaomiCommunity/{ver}",
        f"Mozilla/5.0 (Linux; Android 14; Poco X6 Pro) XiaomiCommunity/{ver}",
        "okhttp/4.12.0",
        "okhttp/4.11.0",
    ]


def build_headers(
    token: str,
    user_id: str,
    device_id: str,
    user_agent: str,
    version_code: str = DEFAULT_VERSION_CODE,
    version_name: str = DEFAULT_VERSION_NAME,
) -> dict:
    """Xiaomi Community API istek başlıklarını oluştur."""
    v_code = (version_code or DEFAULT_VERSION_CODE).strip()
    v_name = (version_name or DEFAULT_VERSION_NAME).strip()
    return {
        "Cookie": (
            f"new_bbs_serviceToken={token};"
            f"userId={user_id};"
            f"versionCode={v_code};"
            f"versionName={v_name};"
            f"deviceId={device_id};"
        ),
        "User-Agent": user_agent,
        "Content-Type": "application/json; charset=utf-8",
        "Connection": "keep-alive",
    }


def create_http_pool(
    maxsize: int,
    connect_timeout: float = 2.0,
    read_timeout: float = 5.0,
) -> urllib3.PoolManager:
    """Yeniden denemesiz hızlı HTTP bağlantı havuzu oluştur."""
    return urllib3.PoolManager(
        maxsize=max(4, int(maxsize)),
        timeout=urllib3.Timeout(connect=connect_timeout, read=read_timeout),
        retries=False,
    )


# ═══════════════════════════════════════════════════════════════════
# ZAMAN SENKRONİZASYONU VE SAPMASIZ SAAT
# ═══════════════════════════════════════════════════════════════════

def _query_single_ntp(server: str, timeout: float = 3.0) -> dict:
    """Tek bir NTP sunucusunu sorgula ve RTT + zaman bilgisi döndür."""
    client = ntplib.NTPClient()
    perf_before = time.perf_counter()
    response = client.request(server, version=3, timeout=timeout)
    perf_after = time.perf_counter()
    rtt_ms = float(response.delay) * 1000.0
    if rtt_ms <= 0:
        rtt_ms = (perf_after - perf_before) * 1000.0
    accurate_utc = time.time() + float(response.offset)
    return {
        "server": server,
        "rtt_ms": rtt_ms,
        "beijing": datetime.fromtimestamp(accurate_utc, tz=BEIJING_TZ),
        "monotonic": time.monotonic(),
    }


def sync_beijing_time(servers=None, timeout: float = 3.0, on_result=None):
    """
    Tüm NTP sunucularını paralel sorgulayarak en düşük gecikmeli (en hızlı)
    sunucu üzerinden Pekin saatini senkronize et.
    Dönüş: (start_beijing, start_monotonic, server, rtt_ms)
    """
    server_list = list(servers or NTP_SERVERS)
    successes = []
    errors = []

    with ThreadPoolExecutor(max_workers=max(1, len(server_list))) as executor:
        future_map = {
            executor.submit(_query_single_ntp, server, timeout): server
            for server in server_list
        }
        for future in as_completed(future_map):
            server = future_map[future]
            try:
                res = future.result()
                successes.append(res)
                if callable(on_result):
                    try:
                        on_result(server, res["rtt_ms"], None)
                    except Exception:
                        pass
            except Exception as err:
                errors.append(f"{server}: {err}")
                if callable(on_result):
                    try:
                        on_result(server, None, str(err))
                    except Exception:
                        pass

    if not successes:
        raise RuntimeError("Hiçbir NTP sunucusuna ulaşılamadı (" + "; ".join(errors) + ")")

    best = min(successes, key=lambda x: x["rtt_ms"])
    return best["beijing"], best["monotonic"], best["server"], best["rtt_ms"]


def current_beijing_time(start_beijing: datetime, start_monotonic: float) -> datetime:
    """Monotonic saat üzerinden sistem saati sıçramalarından etkilenmeyen Pekin saati."""
    elapsed = time.monotonic() - start_monotonic
    return start_beijing + timedelta(seconds=elapsed)


def current_turkey_time(start_beijing: datetime, start_monotonic: float) -> datetime:
    """Monotonic saat üzerinden sistem saati sıçramalarından etkilenmeyen Türkiye saati (UTC+3)."""
    return current_beijing_time(start_beijing, start_monotonic).astimezone(TURKEY_TZ)


def next_beijing_midnight(now_beijing: datetime) -> datetime:
    """Bir sonraki Pekin 00:00:00 hedef zamanını hesapla."""
    return (now_beijing + timedelta(days=1)).replace(
        hour=0, minute=0, second=0, microsecond=0
    )


# ═══════════════════════════════════════════════════════════════════
# DNS ÖN BELLEKLEME VE ÇOKLU PİNG ÖLÇÜMÜ
# ═══════════════════════════════════════════════════════════════════

def prefetch_dns(http: urllib3.PoolManager, timeout: float = 1.5) -> bool:
    """API sunucusu için DNS çözümlemesi ve ilk TLS bağlantısını hazırla."""
    resolved = False
    try:
        socket.getaddrinfo(API_HOST, 443)
        resolved = True
    except Exception:
        resolved = False

    try:
        http.request("HEAD", PREWARM_URL, retries=False, timeout=timeout)
        resolved = True
    except Exception:
        pass

    return resolved


def measure_ping_samples(
    http: urllib3.PoolManager,
    url: str = PREWARM_URL,
    samples: int = 5,
    timeout: float = 3.0,
    warmup: bool = True,
):
    """
    Isınma isteği sonrası çoklu ping ölçümü yap ve istatistik döndür.
    Başarısız olursa None döner.
    """
    if warmup:
        try:
            http.request("HEAD", url, retries=False, timeout=timeout)
        except Exception:
            pass

    times = []
    for _ in range(max(1, samples)):
        try:
            start = time.perf_counter()
            http.request("HEAD", url, retries=False, timeout=timeout)
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            times.append(elapsed_ms)
        except Exception:
            pass

    if not times:
        return None

    return {
        "samples_ms": times,
        "min_ms": min(times),
        "median_ms": statistics.median(times),
        "max_ms": max(times),
        "avg_ms": sum(times) / len(times),
    }


def recommend_timing(ping_ms: float):
    """Ölçülen ping değerine göre optimal Feedtime (ms) ve Thread Aralığı (ms) öner."""
    if ping_ms < 50:
        return 300, 3, "🚀 Mükemmel"
    if ping_ms < 100:
        return 400, 5, "✅ Çok İyi"
    if ping_ms < 150:
        return 500, 7, "🟡 İyi"
    if ping_ms < 250:
        return 600, 10, "🟠 Orta"
    return 750, 15, "🔴 Yavaş"


# ═══════════════════════════════════════════════════════════════════
# XİAOMİ APİ YANIT ÇÖZÜMLEME VE DURUM SORGULAMA
# ═══════════════════════════════════════════════════════════════════

def check_unlock_status(
    http: urllib3.PoolManager,
    token: str,
    user_id: str,
    device_id: str,
    timeout: float = 5.0,
    version_code: str = DEFAULT_VERSION_CODE,
    version_name: str = DEFAULT_VERSION_NAME,
) -> dict:
    """bl-switch/state üzerinden hesap ve token durumunu sorgula."""
    user_agent = get_user_agents(version_name)[0]
    headers = build_headers(
        token=token,
        user_id=user_id,
        device_id=device_id,
        user_agent=user_agent,
        version_code=version_code,
        version_name=version_name,
    )

    try:
        resp = http.request("GET", CHECK_URL, headers=headers, timeout=timeout)
    except Exception as e:
        return {
            "ok": False,
            "http_status": None,
            "code": None,
            "is_pass": None,
            "button_state": None,
            "deadline_format": "",
            "status": "error",
            "message": f"Durum sorgusu bağlantı hatası: {e}",
            "raw": None,
        }

    http_status = resp.status
    try:
        data = json.loads(resp.data.decode("utf-8"))
    except Exception as e:
        return {
            "ok": False,
            "http_status": http_status,
            "code": None,
            "is_pass": None,
            "button_state": None,
            "deadline_format": "",
            "status": "auth_error" if http_status in (401, 403) else "error",
            "message": (
                f"Yetkilendirme hatası (HTTP {http_status})"
                if http_status in (401, 403)
                else f"Sunucu yanıtı JSON olarak çözümlenemedi (HTTP {http_status}): {e}"
            ),
            "raw": resp.data.decode("utf-8", errors="replace")[:300],
        }

    code = data.get("code")
    payload = data.get("data") if isinstance(data.get("data"), dict) else {}
    is_pass = payload.get("is_pass")
    button_state = payload.get("button_state")
    deadline_format = payload.get("deadline_format") or ""

    if http_status in (401, 403) or code in (100001, 100003):
        return {
            "ok": False,
            "http_status": http_status,
            "code": code,
            "is_pass": is_pass,
            "button_state": button_state,
            "deadline_format": deadline_format,
            "status": "auth_error",
            "message": f"Token geçersiz veya oturum süresi dolmuş (Kod: {code}, HTTP: {http_status}).",
            "raw": data,
        }

    if code == 0:
        if is_pass == 1:
            status = "approved"
            message = "Hesabınızda aktif bootloader kilit açma izni zaten onaylı!"
        elif is_pass == 4 and button_state == 1:
            status = "eligible"
            message = "Hesap başvuruya uygun ve token geçerli (button_state=1)."
        elif button_state == 2:
            status = "cooldown_or_quota"
            extra = f" Bitiş/Bekleme: {deadline_format}" if deadline_format else ""
            message = f"Günlük kota dolu veya bekleme süresinde (button_state=2).{extra}"
        elif button_state == 3:
            status = "ineligible"
            message = "Hesap şu anda başvuru kriterlerini karşılamıyor (button_state=3, ör. 30 günlük hesap şartı)."
        else:
            status = "unknown"
            message = (
                f"Hesap durumu belirsiz (is_pass={is_pass}, button_state={button_state}"
                + (f", deadline={deadline_format}" if deadline_format else "")
                + ")."
            )
        return {
            "ok": True,
            "http_status": http_status,
            "code": code,
            "is_pass": is_pass,
            "button_state": button_state,
            "deadline_format": deadline_format,
            "status": status,
            "message": message,
            "raw": data,
        }

    return {
        "ok": False,
        "http_status": http_status,
        "code": code,
        "is_pass": is_pass,
        "button_state": button_state,
        "deadline_format": deadline_format,
        "status": "unknown",
        "message": f"Beklenmeyen durum yanıtı (Kod: {code}): {data}",
        "raw": data,
    }


def parse_apply_response(http_status: int, raw_body: bytes) -> dict:
    """bl-auth POST yanıtını standart sonuç yapısına dönüştür."""
    try:
        data = json.loads(raw_body.decode("utf-8"))
    except Exception:
        text_preview = raw_body.decode("utf-8", errors="replace")[:200]
        if http_status in (401, 403):
            return {
                "outcome": "auth_error",
                "code": None,
                "apply_result": None,
                "deadline_format": "",
                "message": f"Yetkilendirme hatası (HTTP {http_status})",
                "raw": text_preview,
            }
        if http_status in (429, 500, 502, 503, 504):
            return {
                "outcome": "retryable",
                "code": None,
                "apply_result": None,
                "deadline_format": "",
                "message": f"Sunucu hatası (HTTP {http_status})",
                "raw": text_preview,
            }
        return {
            "outcome": "other",
            "code": None,
            "apply_result": None,
            "deadline_format": "",
            "message": f"Geçersiz JSON yanıtı (HTTP {http_status}): {text_preview}",
            "raw": text_preview,
        }

    code = data.get("code")
    payload = data.get("data") if isinstance(data.get("data"), dict) else {}
    apply_result = payload.get("apply_result")
    deadline_format = payload.get("deadline_format") or ""

    if http_status in (401, 403) or code in (100001, 100003):
        return {
            "outcome": "auth_error",
            "code": code,
            "apply_result": apply_result,
            "deadline_format": deadline_format,
            "message": f"Token geçersiz veya süresi dolmuş (Kod: {code})",
            "raw": data,
        }

    if code == 0:
        if apply_result == 1:
            return {
                "outcome": "approved",
                "code": code,
                "apply_result": apply_result,
                "deadline_format": deadline_format,
                "message": "BAŞARILI! Kilit açma izni alındı!",
                "raw": data,
            }
        if apply_result == 3:
            extra = f" (Sonraki hak: {deadline_format})" if deadline_format else ""
            return {
                "outcome": "quota_reached",
                "code": code,
                "apply_result": apply_result,
                "deadline_format": deadline_format,
                "message": f"Kota dolmuş (apply_result=3){extra}",
                "raw": data,
            }
        if apply_result == 4:
            extra = f" (Bitiş: {deadline_format})" if deadline_format else ""
            return {
                "outcome": "blocked",
                "code": code,
                "apply_result": apply_result,
                "deadline_format": deadline_format,
                "message": f"Hesap geçici engel/bekleme durumunda (apply_result=4){extra}",
                "raw": data,
            }
        return {
            "outcome": "other",
            "code": code,
            "apply_result": apply_result,
            "deadline_format": deadline_format,
            "message": f"Sunucu yanıtı (apply_result={apply_result}): {data}",
            "raw": data,
        }

    if code == 100004:
        return {
            "outcome": "quota_reached",
            "code": code,
            "apply_result": apply_result,
            "deadline_format": deadline_format,
            "message": "Kota bitti (Kod: 100004)",
            "raw": data,
        }

    if code in (429, 500, 502, 503, 504) or http_status in (429, 500, 502, 503, 504):
        return {
            "outcome": "retryable",
            "code": code,
            "apply_result": apply_result,
            "deadline_format": deadline_format,
            "message": f"Sunucu yoğun veya geçici hata (Kod: {code}, HTTP: {http_status})",
            "raw": data,
        }

    return {
        "outcome": "other",
        "code": code,
        "apply_result": apply_result,
        "deadline_format": deadline_format,
        "message": f"Sunucu yanıtı (Kod: {code}): {data}",
        "raw": data,
    }

