"""
HyperOS Bootloader Unlocker - Stage-2 Fastboot Unlock Module
Copyright © 2026 SerdarOnline

Fastboot encryptData & Xiaomi unlockApi protocol based on MiForge/MiUnlockTool
by offici5l (Apache License 2.0): https://github.com/MiForge/MiUnlockTool
"""

from base64 import b64decode, b64encode
import binascii
import ctypes
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import json
import os
from pathlib import Path
import platform
import random
import re
import shutil
import stat
import subprocess
import tempfile
import threading
import time
import urllib.parse
import urllib.request
import zipfile

import pyaes
import requests

from core import get_app_dir

CLIENT_VERSION = "7.6.727.43"
XIAOMI_DRIVER_ARCHIVE_URL = (
    "https://miuirom.xiaomi.com/rom/u1106245679/7.6.727.43/miflash_unlock_en_7.6.727.43.zip"
)

REGION_DOMAINS = {
    "Singapore": "https://unlock.update.intl.miui.com",
    "Europe": "https://eu-unlock.update.intl.miui.com",
    "Russia": "https://ru-unlock.update.intl.miui.com",
    "India": "https://in-unlock.update.intl.miui.com",
    "China": "https://unlock.update.miui.com",
}

EU_COUNTRIES = {
    "AT", "BE", "BG", "HR", "CY", "CZ", "DK", "EE", "FI", "FR", "DE",
    "EL", "HU", "IS", "IE", "IT", "LV", "LI", "LT", "LU", "MT", "NL",
    "NO", "PL", "PT", "RO", "SK", "SI", "ES", "SE", "UK",
}

MI_UNLOCK_CODES = {
    10000: "İstek parametresi hatası: Cihaz token'ı veya ürün kodu geçersiz. Cihazı Fastboot'ta yeniden tarayıp deneyin.",
    10005: "Geçersiz nonce parametresi: Güvenlik anahtarı süresi doldu, tekrar deneyin.",
    10013: "Cihaz etkinleştirilmemiş veya 7 günlük aktivasyon süresi henüz dolmamış. Mobil veri ile Mi Hesabında 'Cihazı Bul' ve SIM aktivasyonunu kontrol edin.",
    10023: "Bu hesapla yıllık kilit açma limiti doldu (2025 itibarıyla hesap başına yılda 1 cihaz sınırı vardır).",
    20030: "Bu hesap ile bu ay zaten bir cihazın kilidi açıldı. Gelecek ayın 1'ine kadar bekleyin.",
    20031: "Hesap cihaza bağlanmamış! Telefonda Geliştirici Seçenekleri -> Mi Kilit Açma Durumu -> Hesap ve cihaz ekle yapın.",
    20033: "Hesap Xiaomi sunucuları tarafından kısıtlanmış. 'Cihazı Bul'u açmayı deneyin veya başka hesap kullanın.",
    20035: "İstemci sürümü (clientVersion) eski! Gelişmiş ayarlardan veya fastboot istemci sürümünü güncelleyin.",
    20036: "Zorunlu bekleme süresi devam ediyor! Telefonda tekrar 'Hesap ve cihaz ekle' yapmayın (süre sıfırlanır), belirtilen saat kadar bekleyin.",
    20038: "Cihaz başka bir Mi Hesabının 'Cihazı Bul' kilidi altında. i.mi.com üzerinden o hesaptan cihaz kilidini kapatın.",
    20039: "Cihaz token verisi eksik/doğrulanamadı, bu cihaz şu an açılamıyor.",
    20041: "Mi Hesabınıza telefon numarası bağlı değil! account.xiaomi.com üzerinden telefon numarası ekleyin.",
    20045: "Hesap bölgesi ile cihaz bölgesi / seçili sunucu bölgesi uyuşmuyor (ör. Çin cihazı için Çin hesabı gerekir). Bölge seçiciden doğru sunucuyu deneyin.",
    30002: "Cihaz hesaba bağlanmamış veya Mi Community kilit açma izni yok! Önce 1. sekmeden izin alın ve telefonda Mi Kilit Açma Durumu'ndan hesabı bağlayın.",
}

_HMAC_SIGN_KEY = b"2tBeoEyJTunmWUGq7bQH2Abn0k2NhhurOaqBfyxCuLVgn4AVj7swcawe53uDUno"
_AES_IV = b"0102030405060708"


def explain_unlock_code(code, desc_en: str = "") -> str:
    """Xiaomi kilit açma hata kodunu Türkçe açıklamaya ve orijinal detaya çevir."""
    try:
        code_int = int(code)
    except Exception:
        code_int = None

    tr_msg = MI_UNLOCK_CODES.get(code_int, f"Sunucu hatası (Kod: {code})")
    if desc_en:
        return f"{tr_msg}\nSunucu mesajı: {desc_en}"
    return tr_msg


# ═══════════════════════════════════════════════════════════════════
# AES-CBC VE İMZALI XİAOMİ UNLOCK APİ İSTEMCİSİ
# ═══════════════════════════════════════════════════════════════════

def aes_cbc_encrypt(plaintext: bytes, key: bytes, iv: bytes) -> bytes:
    """AES-CBC blok şifreleme (16 bayt hizalı veri için)."""
    mode = pyaes.AESModeOfOperationCBC(key, iv=iv)
    return b"".join(mode.encrypt(plaintext[i : i + 16]) for i in range(0, len(plaintext), 16))


def aes_cbc_decrypt(ciphertext: bytes, key: bytes, iv: bytes) -> bytes:
    """AES-CBC blok çözme."""
    mode = pyaes.AESModeOfOperationCBC(key, iv=iv)
    return b"".join(mode.decrypt(ciphertext[i : i + 16]) for i in range(0, len(ciphertext), 16))


def send_unlock_api(
    path: str,
    params_raw: dict,
    domain: str,
    ssecurity: str,
    cookies: dict,
    timeout: float = 15.0,
) -> dict:
    """MiUnlockTool protokolü ile şifreli ve imzalı API isteği gönder."""
    headers = {"User-Agent": "XiaomiPCSuite"}
    try:
        ssecurity_key = b64decode(ssecurity)
    except Exception as e:
        return {"error": f"ssecurity anahtarı çözümlenemedi: {e}"}

    params = dict(params_raw)
    params["sid"] = "miui_unlocktool_client"

    if "data" in params:
        params["data"] = b64encode(json.dumps(params["data"]).encode("utf-8")).decode("utf-8")

    param_order = sorted(params.keys())
    sign_params = "&".join(f"{k}={params[k]}" for k in param_order)
    sign_str = f"POST\n{path}\n{sign_params}"

    sign_hash_hex = binascii.hexlify(
        hmac.new(_HMAC_SIGN_KEY, sign_str.encode("utf-8"), hashlib.sha1).digest()
    )
    pad_len = 16 - len(sign_hash_hex) % 16
    padded_sign = sign_hash_hex + bytes([pad_len]) * pad_len
    current_sign = b64encode(aes_cbc_encrypt(padded_sign, ssecurity_key, _AES_IV)).decode("utf-8")

    encoded_params = []
    post_params = {}
    for k in param_order:
        raw_val = str(params[k]).encode("utf-8")
        p_len = 16 - len(raw_val) % 16
        padded_val = raw_val + bytes([p_len]) * p_len
        encrypted = b64encode(aes_cbc_encrypt(padded_val, ssecurity_key, _AES_IV)).decode("utf-8")
        encoded_params.append(f"{k}={encrypted}")
        post_params[k] = encrypted

    encoded_params.extend([f"sign={current_sign}", ssecurity])
    sha1_input = f"POST&{path}&{'&'.join(encoded_params)}"
    signature = b64encode(hashlib.sha1(sha1_input.encode("utf-8")).digest()).decode("utf-8")
    post_params.update({"sign": current_sign, "signature": signature})

    try:
        response = requests.post(
            f"{domain}{path}",
            params=post_params,
            cookies=cookies,
            headers=headers,
            timeout=timeout,
        )
        response.raise_for_status()
    except requests.exceptions.RequestException as e:
        return {"error": f"Ağ isteği başarısız: {e}"}

    if not response.text:
        return {"error": "Sunucudan boş yanıt döndü"}
    if len(response.text) % 4 != 0:
        return {"error": "Geçersiz Base64 yanıt uzunluğu"}

    try:
        encrypted_data = b64decode(response.text)
        decrypted = aes_cbc_decrypt(encrypted_data, ssecurity_key, _AES_IV)
    except Exception as e:
        return {"error": f"Yanıt şifresi çözülemedi: {e}"}

    if not decrypted or len(decrypted) % 16 != 0:
        return {"error": "Çözülen yanıt blok hizalaması geçersiz"}

    resp_pad_len = decrypted[-1]
    if resp_pad_len < 1 or resp_pad_len > 16:
        return {"error": "Geçersiz PKCS7 dolgu uzunluğu"}
    if decrypted[-resp_pad_len:] != bytes([resp_pad_len]) * resp_pad_len:
        return {"error": "Geçersiz PKCS7 dolgu verisi"}

    clean_data = decrypted[:-resp_pad_len]
    try:
        inner_b64 = b64decode(clean_data)
        clean_response = json.loads(inner_b64.decode("utf-8"))
        if "code" in clean_response:
            return clean_response
        return {"error": clean_response}
    except Exception as e:
        return {"error": f"Yanıt JSON olarak ayrıştırılamadı: {e}"}


# ═══════════════════════════════════════════════════════════════════
# XİAOMİ UNLOCKAPİ OTURUM DEĞİŞİMİ VE BÖLGE ALGILAMA
# ═══════════════════════════════════════════════════════════════════

def _strip_xiaomi_prefix(text: str) -> str:
    prefix = "&&&START&&&"
    cleaned = text.strip()
    if cleaned.startswith(prefix):
        return cleaned[len(prefix) :]
    return cleaned


def map_region_to_zone(region_code: str) -> str:
    """Ülke kodunu Xiaomi Unlock dataCenterZone adına dönüştür."""
    code = (region_code or "").strip().upper()
    if code == "CN":
        return "China"
    if code == "IN":
        return "India"
    if code == "RU":
        return "Russia"
    if code in EU_COUNTRIES:
        return "Europe"
    return "Singapore"


def detect_account_region(pass_token: str, user_id: str, device_id: str = "", timeout: float = 10.0) -> tuple:
    """Xiaomi hesabının kayıtlı bölge kodunu ve unlock sunucu bölgesini döndür."""
    cookies = {"passToken": pass_token, "userId": str(user_id)}
    if device_id:
        cookies["deviceId"] = device_id
    try:
        resp = requests.get(
            "https://account.xiaomi.com/pass/user/login/region",
            cookies=cookies,
            headers={"User-Agent": "XiaomiPCSuite"},
            timeout=timeout,
        )
        data = json.loads(_strip_xiaomi_prefix(resp.text))
        region_code = (data.get("data") or {}).get("region")
        if region_code:
            return region_code, map_region_to_zone(region_code)
    except Exception:
        pass
    return None, "Singapore"


def exchange_passtoken_for_unlock_service(
    pass_token: str,
    user_id: str,
    device_id: str = "",
    timeout: float = 15.0,
) -> dict:
    """
    passToken + userId kullanarak sid=unlockApi için ssecurity ve serviceToken al.
    """
    if not pass_token or not user_id:
        return {"ok": False, "error": "passToken ve userId zorunludur."}

    dev_id = (device_id or "").strip() or f"wb_{os.urandom(8).hex()}"
    session = requests.Session()
    session.headers.update({"User-Agent": "XiaomiPCSuite"})

    login_cookies = {
        "passToken": pass_token.strip(),
        "userId": str(user_id).strip(),
        "deviceId": dev_id,
    }

    try:
        resp = session.get(
            "https://account.xiaomi.com/pass/serviceLogin?sid=unlockApi&_json=true&passive=true&hidden=true",
            cookies=login_cookies,
            timeout=timeout,
        )
        data = json.loads(_strip_xiaomi_prefix(resp.text))
    except Exception as e:
        return {"ok": False, "error": f"unlockApi oturum isteği başarısız: {e}"}

    ssecurity = data.get("ssecurity")
    nonce = data.get("nonce")
    location = data.get("location")

    if not ssecurity or nonce is None or not location:
        desc = data.get("desc") or data.get("description") or "passToken süresi dolmuş veya ek doğrulama gerekiyor."
        return {
            "ok": False,
            "error": f"unlockApi servis bileti alınamadı ({desc}). Lütfen tarayıcıdan yeniden giriş yapın.",
        }

    client_sign = b64encode(
        hashlib.sha1(f"nonce={nonce}&{ssecurity}".encode("utf-8")).digest()
    ).decode("utf-8")
    separator = "&" if "?" in location else "?"
    final_url = f"{location}{separator}clientSign={urllib.parse.quote(client_sign)}"

    try:
        session.get(final_url, timeout=timeout)
    except Exception as e:
        return {"ok": False, "error": f"serviceToken doğrulama yönlendirmesi başarısız: {e}"}

    cookies = requests.utils.dict_from_cookiejar(session.cookies)
    resolved_uid = str(data.get("userId") or user_id).strip()
    cookies["userId"] = resolved_uid

    if "serviceToken" not in cookies:
        return {
            "ok": False,
            "error": "serviceToken çerezi alınamadı. passToken geçersiz olabilir, tekrar giriş yapın.",
        }

    return {
        "ok": True,
        "ssecurity": ssecurity,
        "deviceId": dev_id,
        "userId": resolved_uid,
        "cookies": cookies,
    }


# ═══════════════════════════════════════════════════════════════════
# YÜKSEK SEVİYE UNLOCK APİ ÇAĞRILARI
# ═══════════════════════════════════════════════════════════════════

def fetch_nonce(domain: str, ssecurity: str, cookies: dict, timeout: float = 15.0) -> tuple:
    """Xiaomi sunucusundan tek kullanımlık nonce al."""
    r = "".join(random.choices("abcdefghijklmnopqrstuvwxyz", k=16))
    resp = send_unlock_api("/api/v2/nonce", {"r": r}, domain, ssecurity, cookies, timeout=timeout)
    if "error" in resp:
        return None, str(resp["error"])
    if resp.get("code") != 0 or not resp.get("nonce"):
        return None, f"Nonce alınamadı: {resp}"
    return resp["nonce"], None


def check_device_clear(domain: str, ssecurity: str, cookies: dict, product: str, timeout: float = 15.0) -> dict:
    """Kilit açma sonrası cihaz verilerinin silinip silinmeyeceğini sorgula."""
    nonce, err = fetch_nonce(domain, ssecurity, cookies, timeout=timeout)
    if err:
        return {"ok": False, "code": None, "error": err}

    resp = send_unlock_api(
        "/api/v2/unlock/device/clear",
        {"appId": "1", "data": {"product": product}, "nonce": nonce},
        domain,
        ssecurity,
        cookies,
        timeout=timeout,
    )
    if "error" in resp:
        return {"ok": False, "code": None, "error": str(resp["error"])}
    if resp.get("code") != 0:
        code = resp.get("code")
        desc = resp.get("descEN") or resp.get("description") or ""
        return {"ok": False, "code": code, "error": explain_unlock_code(code, desc)}

    return {
        "ok": True,
        "clean_or_not": resp.get("cleanOrNot", 1),
        "notice": resp.get("notice", ""),
    }


def request_unlock_encrypt_data(
    domain: str,
    ssecurity: str,
    cookies: dict,
    device_id: str,
    user_id: str,
    product: str,
    device_token: str,
    client_version: str = CLIENT_VERSION,
    timeout: float = 20.0,
) -> dict:
    """
    Cihaz token'ını Xiaomi'ye gönderip imzalı encryptData al (/api/v3/ahaUnlock).
    Her zaman taze nonce ister (10005 Invalid nonce param hatasını önler).
    """
    nonce, err = fetch_nonce(domain, ssecurity, cookies, timeout=timeout)
    if err:
        return {"ok": False, "code": None, "desc_en": "", "message": err, "raw": None}

    data = {
        "clientId": "2",
        "clientVersion": (client_version or CLIENT_VERSION).strip(),
        "deviceInfo": {
            "boardVersion": "",
            "deviceName": "",
            "product": product,
            "socId": "",
        },
        "deviceToken": device_token,
        "language": "en",
        "operate": "unlock",
        "pcId": hashlib.md5(device_id.encode("utf-8")).hexdigest(),
        "region": "",
        "uid": str(user_id),
    }

    resp = send_unlock_api(
        "/api/v3/ahaUnlock",
        {"appId": "1", "data": data, "nonce": nonce},
        domain,
        ssecurity,
        cookies,
        timeout=timeout,
    )
    if "error" in resp:
        return {"ok": False, "code": None, "desc_en": "", "message": str(resp["error"]), "raw": resp}

    code = resp.get("code")
    if code != 0 or not resp.get("encryptData"):
        desc_en = resp.get("descEN") or resp.get("description") or ""
        return {
            "ok": False,
            "code": code,
            "desc_en": desc_en,
            "message": explain_unlock_code(code, desc_en),
            "raw": resp,
        }

    return {
        "ok": True,
        "encrypt_data": resp["encryptData"],
        "uid": resp.get("uid", user_id),
    }


# ═══════════════════════════════════════════════════════════════════
# FASTBOOT BULMA, İNDİRME VE CİHAZ İŞLEMLERİ
# ═══════════════════════════════════════════════════════════════════

def _subprocess_kwargs() -> dict:
    if platform.system() == "Windows" and hasattr(subprocess, "CREATE_NO_WINDOW"):
        return {"creationflags": subprocess.CREATE_NO_WINDOW}
    return {}


def get_tools_dir() -> Path:
    """EXE veya script yanında portable 'tools' klasörü yolunu döndür."""
    return Path(get_app_dir()) / "tools"


def find_tool(tool_name: str) -> str | None:
    """Portable tools/, uygulama dizini, PATH veya kullanıcı klasöründe araç ara."""
    exe_name = f"{tool_name}.exe" if platform.system() == "Windows" else tool_name
    tools_dir = get_tools_dir()

    candidates = [
        tools_dir / "platform-tools" / exe_name,
        tools_dir / exe_name,
        Path(get_app_dir()) / "platform-tools" / exe_name,
    ]
    for candidate in candidates:
        if candidate.exists():
            return str(candidate)

    cmd = shutil.which(tool_name)
    if cmd and os.path.exists(cmd):
        return cmd

    home_candidate = Path.home() / "platform-tools" / exe_name
    if home_candidate.exists():
        return str(home_candidate)
    return None


def find_fastboot() -> str | None:
    """Fastboot yürütülebilir dosyasını bul."""
    return find_tool("fastboot")


def find_adb() -> str | None:
    """ADB yürütülebilir dosyasını bul."""
    return find_tool("adb")


def download_platform_tools(on_log=None) -> str:
    """Google resmi deposundan Android platform-tools (adb + fastboot) indirip tools/ altına kur."""
    system_map = {"Windows": "windows", "Linux": "linux", "Darwin": "darwin"}
    os_name = system_map.get(platform.system())
    if not os_name:
        raise RuntimeError(f"Platform Tools şu işletim sistemini desteklemiyor: {platform.system()}")

    tools_dir = get_tools_dir()
    platform_tools_dir = tools_dir / "platform-tools"
    zip_path = tools_dir / "platform-tools.zip"
    url = f"https://dl.google.com/android/repository/platform-tools-latest-{os_name}.zip"

    if callable(on_log):
        on_log(f"📥 Android Platform Tools (ADB + Fastboot) indiriliyor -> {tools_dir}", "info")

    tools_dir.mkdir(parents=True, exist_ok=True)
    urllib.request.urlretrieve(url, str(zip_path))

    try:
        with zipfile.ZipFile(zip_path, "r") as zf:
            zf.extractall(str(tools_dir))
    finally:
        if zip_path.exists():
            zip_path.unlink()

    fb_exe = "fastboot.exe" if platform.system() == "Windows" else "fastboot"
    adb_exe = "adb.exe" if platform.system() == "Windows" else "adb"
    fastboot_path = platform_tools_dir / fb_exe
    adb_path = platform_tools_dir / adb_exe

    if not fastboot_path.exists():
        raise RuntimeError("platform-tools indirildi ancak fastboot yürütülebilir dosyası bulunamadı.")

    if platform.system() != "Windows":
        for binary_path in (fastboot_path, adb_path):
            if binary_path.exists():
                st = os.stat(binary_path)
                os.chmod(binary_path, st.st_mode | stat.S_IXUSR)

    if callable(on_log):
        on_log(f"✅ Platform Tools hazır: {platform_tools_dir}", "success")

    return str(fastboot_path)


def ensure_fastboot(on_log=None) -> str:
    """Fastboot mevcutsa yolunu döndür, değilse tools/ klasörüne indir."""
    existing = find_fastboot()
    if existing:
        return existing
    return download_platform_tools(on_log=on_log)


def ensure_adb(on_log=None) -> str:
    """ADB mevcutsa yolunu döndür, değilse tools/ klasörüne platform-tools indir."""
    existing = find_adb()
    if existing:
        return existing
    download_platform_tools(on_log=on_log)
    adb_path = find_adb()
    if not adb_path:
        raise RuntimeError("platform-tools indirildi ancak adb yürütülebilir dosyası bulunamadı.")
    return adb_path


# ═══════════════════════════════════════════════════════════════════
# XİAOMİ RESMİ USB SÜRÜCÜ İNDİRME VE KURULUM (WINDOWS)
# ═══════════════════════════════════════════════════════════════════

class _RemoteSeekableFile:
    """HTTP Range istekleri üzerinden ZIP içinden sadece sürücü dosyalarını okumak için seekable akış."""

    def __init__(self, url: str, timeout: float = 20.0, chunk_size: int = 131072):
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": "Mozilla/5.0"})
        self.timeout = timeout
        self.chunk_size = chunk_size
        self._pos = 0
        self._cache_start = 0
        self._cache = b""

        head = self.session.head(url, allow_redirects=True, timeout=timeout)
        head.raise_for_status()
        self.url = head.url
        content_len = head.headers.get("Content-Length")
        if not content_len:
            raise RuntimeError("Xiaomi sunucusu dosya boyutunu (Content-Length) döndürmedi.")
        self.size = int(content_len)

    def seekable(self) -> bool:
        return True

    def readable(self) -> bool:
        return True

    def tell(self) -> int:
        return self._pos

    def seek(self, offset: int, whence: int = os.SEEK_SET) -> int:
        if whence == os.SEEK_SET:
            new_pos = offset
        elif whence == os.SEEK_CUR:
            new_pos = self._pos + offset
        elif whence == os.SEEK_END:
            new_pos = self.size + offset
        else:
            raise ValueError(f"Desteklenmeyen seek whence değeri: {whence}")
        self._pos = max(0, min(self.size, new_pos))
        return self._pos

    def read(self, size: int = -1) -> bytes:
        if self._pos >= self.size:
            return b""
        if size is None or size < 0:
            target_end = self.size
        elif size == 0:
            return b""
        else:
            target_end = min(self.size, self._pos + size)

        chunks = []
        while self._pos < target_end:
            cache_end = self._cache_start + len(self._cache)
            if self._cache_start <= self._pos < cache_end:
                start_idx = self._pos - self._cache_start
                take = min(target_end - self._pos, len(self._cache) - start_idx)
                chunks.append(self._cache[start_idx : start_idx + take])
                self._pos += take
                continue

            fetch_end = min(self.size - 1, max(self._pos + self.chunk_size - 1, target_end - 1))
            resp = self.session.get(
                self.url,
                headers={"Range": f"bytes={self._pos}-{fetch_end}"},
                timeout=self.timeout,
            )
            if resp.status_code not in (200, 206):
                raise RuntimeError(f"HTTP Range hatası ({resp.status_code})")

            data = resp.content
            if not data:
                break

            if resp.status_code == 200:
                self._cache_start = 0
                self._cache = data
            else:
                self._cache_start = self._pos
                self._cache = data

        return b"".join(chunks)

    def close(self) -> None:
        try:
            self.session.close()
        except Exception:
            pass

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()


def find_usb_driver_inf() -> str | None:
    """tools/xiaomi_driver/ (veya tools/) altında android_winusb.inf dosyasını ara."""
    tools_dir = get_tools_dir()
    preferred = tools_dir / "xiaomi_driver" / "driver" / "win10" / "android_winusb.inf"
    if preferred.exists():
        return str(preferred)

    xiaomi_dir = tools_dir / "xiaomi_driver"
    if xiaomi_dir.exists():
        for inf in xiaomi_dir.rglob("android_winusb.inf"):
            return str(inf)

    if tools_dir.exists():
        for inf in tools_dir.rglob("android_winusb.inf"):
            return str(inf)
    return None


def find_mi_usb_driver_exe() -> str | None:
    """tools/xiaomi_driver/ altında MiUsbDriver.exe dosyasını ara."""
    tools_dir = get_tools_dir()
    preferred = tools_dir / "xiaomi_driver" / "MiUsbDriver.exe"
    if preferred.exists():
        return str(preferred)

    if tools_dir.exists():
        for exe in tools_dir.rglob("MiUsbDriver.exe"):
            return str(exe)
    return None


def download_usb_driver(on_log=None) -> str:
    """
    Xiaomi resmi Mi Unlock paketinden yalnızca imzalı Windows sürücü dosyalarını
    (driver/win10/ + MiUsbDriver.exe) HTTP Range ile tools/xiaomi_driver/ içine indir.
    """
    target_dir = (get_tools_dir() / "xiaomi_driver").resolve()
    target_dir.mkdir(parents=True, exist_ok=True)

    if callable(on_log):
        on_log(f"📥 Xiaomi resmi USB Driver paketi indiriliyor (sadece sürücü dosyaları) -> {target_dir}", "info")

    file_count = 0
    total_bytes = 0
    root_prefix = str(target_dir) + os.sep

    with _RemoteSeekableFile(XIAOMI_DRIVER_ARCHIVE_URL) as remote_fp:
        with zipfile.ZipFile(remote_fp, "r") as zf:
            for info in zf.infolist():
                if info.is_dir():
                    continue
                name = info.filename
                is_driver_file = name.startswith("driver/win10/") or name in (
                    "MiUsbDriver.exe",
                    "driver_install_64.exe",
                    "driver_install.exe",
                )
                if not is_driver_file:
                    continue

                dest_path = (target_dir / name).resolve()
                if not str(dest_path).startswith(root_prefix):
                    continue

                dest_path.parent.mkdir(parents=True, exist_ok=True)
                data = zf.read(name)
                with open(dest_path, "wb") as f:
                    f.write(data)
                file_count += 1
                total_bytes += len(data)

    inf_path = find_usb_driver_inf()
    if not inf_path:
        raise RuntimeError("Xiaomi USB Driver indirildi ancak android_winusb.inf bulunamadı.")

    if callable(on_log):
        size_mb = total_bytes / (1024 * 1024)
        on_log(f"✅ Xiaomi USB Driver indirildi ({file_count} dosya, {size_mb:.2f} MB): {inf_path}", "success")
    return inf_path


def run_mi_usb_driver_exe(exe_path: str) -> dict:
    """Xiaomi resmi MiUsbDriver.exe kurucusunu yönetici izniyle (UAC) başlat."""
    if platform.system() != "Windows":
        return {"ok": False, "error": "MiUsbDriver.exe sadece Windows üzerinde çalıştırılabilir."}
    if not exe_path or not os.path.exists(exe_path):
        return {"ok": False, "error": f"MiUsbDriver.exe bulunamadı: {exe_path}"}

    try:
        ret = ctypes.windll.shell32.ShellExecuteW(
            None,
            "runas",
            exe_path,
            "",
            os.path.dirname(exe_path),
            1,
        )
        if ret > 32:
            return {"ok": True, "output": "Xiaomi resmi MiUsbDriver.exe başlatıldı."}
        return {"ok": False, "error": "MiUsbDriver.exe yönetici izni (UAC) reddedildi veya başlatılamadı."}
    except Exception as e:
        return {"ok": False, "error": f"MiUsbDriver.exe başlatılamadı: {e}"}


def is_windows_admin() -> bool:
    """Mevcut sürecin Windows yönetici yetkisi olup olmadığını kontrol et."""
    if platform.system() != "Windows":
        return False
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def install_usb_driver(inf_path: str, on_log=None) -> dict:
    """android_winusb.inf dosyasını Windows pnputil.exe ile kur (gerekirse UAC ister)."""
    if platform.system() != "Windows":
        return {"ok": False, "error": "Otomatik INF sürücü kurulumu sadece Windows'ta desteklenir."}

    if not inf_path or not os.path.exists(inf_path):
        return {"ok": False, "error": f"Sürücü INF dosyası bulunamadı: {inf_path}"}

    if is_windows_admin():
        if callable(on_log):
            on_log("🔧 Sürücü Windows sürücü deposuna kuruluyor (pnputil)...", "info")
        try:
            proc = subprocess.run(
                ["pnputil.exe", "/add-driver", inf_path, "/install"],
                capture_output=True,
                text=True,
                timeout=60.0,
                **_subprocess_kwargs(),
            )
            combined = f"{proc.stdout or ''}\n{proc.stderr or ''}".strip()
            # 0: başarılı, 259: daha yeni/aynı sürücü zaten mevcut (ERROR_NO_MORE_ITEMS), 3010: reboot gerekir
            if proc.returncode in (0, 259, 3010):
                return {"ok": True, "elevated": False, "output": combined or "Sürücü kuruldu."}
            return {"ok": False, "error": f"pnputil hatası (Kod {proc.returncode}): {combined}"}
        except Exception as e:
            return {"ok": False, "error": f"Sürücü kurulumu başarısız: {e}"}

    if callable(on_log):
        on_log("🛡️ Yönetici izni (UAC) istenerek sürücü kurulumu başlatılıyor...", "info")
    try:
        ret = ctypes.windll.shell32.ShellExecuteW(
            None,
            "runas",
            "pnputil.exe",
            f'/add-driver "{inf_path}" /install',
            None,
            1,
        )
        if ret > 32:
            return {
                "ok": True,
                "elevated": True,
                "output": "Yönetici izni (UAC) ile pnputil sürücü kurulumu başlatıldı.",
            }
        return {"ok": False, "error": "Yönetici izni (UAC) reddedildi veya başlatılamadı."}
    except Exception as e:
        return {"ok": False, "error": f"UAC yükseltme hatası: {e}"}


def list_fastboot_devices(fastboot_cmd: str, timeout: float = 5.0) -> list:
    """Bağlı Fastboot cihaz seri numaralarını listele."""
    proc = subprocess.run(
        [fastboot_cmd, "devices"],
        capture_output=True,
        text=True,
        timeout=timeout,
        **_subprocess_kwargs(),
    )
    devices = []
    for line in (proc.stdout or "").splitlines():
        parts = line.strip().split()
        if len(parts) >= 2 and "fastboot" in parts[1].lower():
            devices.append(parts[0])
    return devices


def query_fastboot_var(
    fastboot_cmd: str,
    var_name: str,
    args: tuple,
    stop_event: threading.Event | None = None,
    timeout: float = 10.0,
) -> dict:
    """Fastboot değişkenini oku (MTK çok satırlı token'ları otomatik birleştirir)."""
    try:
        process = subprocess.Popen(
            [fastboot_cmd] + list(args),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1,
            **_subprocess_kwargs(),
        )
    except FileNotFoundError:
        return {"ok": False, "error": f"Fastboot komutu bulunamadı: {fastboot_cmd}"}
    except PermissionError:
        return {"ok": False, "error": "İzin hatası! Programı Yönetici olarak çalıştırın."}
    except Exception as e:
        return {"ok": False, "error": f"Fastboot başlatılamadı: {e}"}

    stdout_lines = []
    stderr_lines = []
    waiting_detected = [False]

    def _reader(stream, target):
        try:
            for line in iter(stream.readline, ""):
                cleaned = line.strip()
                target.append(cleaned)
                if "< waiting for any device >" in cleaned or "No permission" in cleaned:
                    waiting_detected[0] = True
                    try:
                        process.terminate()
                    except Exception:
                        pass
                    return
        finally:
            try:
                stream.close()
            except Exception:
                pass

    t_out = threading.Thread(target=_reader, args=(process.stdout, stdout_lines), daemon=True)
    t_err = threading.Thread(target=_reader, args=(process.stderr, stderr_lines), daemon=True)
    t_out.start()
    t_err.start()

    deadline = time.monotonic() + timeout
    while process.poll() is None:
        if stop_event is not None and stop_event.is_set():
            try:
                process.terminate()
            except Exception:
                pass
            return {"ok": False, "error": "İşlem kullanıcı tarafından iptal edildi."}
        if time.monotonic() > deadline:
            try:
                process.terminate()
            except Exception:
                pass
            return {"ok": False, "error": f"Fastboot '{var_name}' yanıt süresi doldu."}
        time.sleep(0.05)

    t_out.join(timeout=1.0)
    t_err.join(timeout=1.0)

    if waiting_detected[0]:
        return {"ok": False, "error": "Fastboot cihazı bekleniyor veya USB sürücü/izin hatası var."}

    prefix = f"{var_name}:"
    values = [
        line.split(prefix, 1)[1].strip()
        for line in (stderr_lines + stdout_lines)
        if prefix in line
    ]
    if not values:
        combined = " | ".join(stderr_lines + stdout_lines)
        return {"ok": False, "error": f"'{var_name}' okunamadı ({combined[:160]})"}

    return {"ok": True, "value": "".join(values)}


def scan_fastboot_device(fastboot_cmd: str, stop_event: threading.Event | None = None) -> dict:
    """Bağlı Fastboot cihazından seri no, product, kilit durumu ve token bilgisini oku."""
    try:
        devices = list_fastboot_devices(fastboot_cmd)
    except Exception as e:
        return {"ok": False, "error": f"Fastboot cihaz taraması başarısız: {e}"}

    if not devices:
        return {
            "ok": False,
            "error": "Fastboot modunda bağlı cihaz bulunamadı! Telefonu Fastboot moduna alıp USB ile bağlayın.",
        }

    serial = devices[0]

    prod_res = query_fastboot_var(fastboot_cmd, "product", ("getvar", "product"), stop_event=stop_event)
    if not prod_res["ok"]:
        return prod_res
    product = prod_res["value"]

    unlocked_res = query_fastboot_var(fastboot_cmd, "unlocked", ("getvar", "unlocked"), stop_event=stop_event)
    unlocked = unlocked_res["value"] if unlocked_res["ok"] else "bilinmiyor"

    tok_res = query_fastboot_var(fastboot_cmd, "token", ("oem", "get_token"), stop_event=stop_event)
    if not tok_res["ok"] or not tok_res["value"]:
        tok_res = query_fastboot_var(fastboot_cmd, "token", ("getvar", "token"), stop_event=stop_event)
    if not tok_res["ok"] or not tok_res["value"]:
        return {"ok": False, "error": f"Cihaz token'ı okunamadı: {tok_res.get('error', '')}"}

    return {
        "ok": True,
        "serial": serial,
        "product": product,
        "unlocked": unlocked,
        "token": tok_res["value"],
    }


def execute_fastboot_unlock(fastboot_cmd: str, encrypt_data_hex: str, on_log=None) -> dict:
    """İmzalı encryptData verisini geçici dosyaya yaz, fastboot stage ve oem unlock çalıştır."""
    try:
        raw_bytes = bytes.fromhex(encrypt_data_hex.strip())
    except Exception as e:
        return {"ok": False, "error": f"encryptData hex verisi geçersiz: {e}"}

    fd, tmp_path = tempfile.mkstemp(prefix="mi_encryptData_", suffix=".bin")
    os.close(fd)

    try:
        with open(tmp_path, "wb") as f:
            f.write(raw_bytes)

        if callable(on_log):
            on_log("📤 İmzalı encryptData cihaza yükleniyor (fastboot stage)...", "info")

        stage_proc = subprocess.run(
            [fastboot_cmd, "stage", tmp_path],
            capture_output=True,
            text=True,
            timeout=30.0,
            **_subprocess_kwargs(),
        )
        if stage_proc.returncode != 0:
            err_msg = (stage_proc.stderr or stage_proc.stdout or "").strip()
            return {"ok": False, "error": f"fastboot stage hatası: {err_msg}"}

        if callable(on_log):
            on_log("🔓 Kilit açma komutu gönderiliyor (fastboot oem unlock)...", "info")

        unlock_proc = subprocess.run(
            [fastboot_cmd, "oem", "unlock"],
            capture_output=True,
            text=True,
            timeout=30.0,
            **_subprocess_kwargs(),
        )
        combined = f"{unlock_proc.stdout or ''}\n{unlock_proc.stderr or ''}".strip()
        if unlock_proc.returncode != 0:
            return {"ok": False, "error": f"fastboot oem unlock hatası: {combined}"}

        return {"ok": True, "output": combined or "OKAY"}
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": "Fastboot komutu zaman aşımına uğradı."}
    except Exception as e:
        return {"ok": False, "error": f"Fastboot yürütme hatası: {e}"}
    finally:
        try:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)
        except Exception:
            pass


def fastboot_reboot(fastboot_cmd: str, mode: str = "", timeout: float = 15.0) -> dict:
    """Fastboot modundaki cihazı yeniden başlat (normal veya bootloader/recovery)."""
    cmd = [fastboot_cmd, "reboot"]
    if mode:
        cmd.append(mode)
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            **_subprocess_kwargs(),
        )
        combined = f"{proc.stdout or ''}\n{proc.stderr or ''}".strip()
        if proc.returncode != 0:
            return {"ok": False, "error": f"Fastboot reboot hatası: {combined}"}
        return {"ok": True, "output": combined or "OKAY"}
    except Exception as e:
        return {"ok": False, "error": f"Fastboot reboot hatası: {e}"}


# ═══════════════════════════════════════════════════════════════════
# ADB MODU İŞLEMLERİ
# ═══════════════════════════════════════════════════════════════════

def list_adb_devices(adb_cmd: str, timeout: float = 10.0) -> list:
    """Bağlı ADB cihazlarını durumlarıyla birlikte listele."""
    proc = subprocess.run(
        [adb_cmd, "devices", "-l"],
        capture_output=True,
        text=True,
        timeout=timeout,
        **_subprocess_kwargs(),
    )
    devices = []
    for line in (proc.stdout or "").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("List of devices") or stripped.startswith("*"):
            continue
        parts = stripped.split()
        if len(parts) >= 2:
            devices.append({"serial": parts[0], "state": parts[1], "raw": stripped})
    return devices


def adb_getprop(adb_cmd: str, prop: str, serial: str | None = None, timeout: float = 5.0) -> str:
    """ADB üzerinden cihaz özelliğini (getprop) oku."""
    cmd = [adb_cmd]
    if serial:
        cmd.extend(["-s", serial])
    cmd.extend(["shell", "getprop", prop])
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            **_subprocess_kwargs(),
        )
        return (proc.stdout or "").strip()
    except Exception:
        return ""


def scan_adb_device(adb_cmd: str, timeout: float = 10.0) -> dict:
    """Bağlı ADB cihazından model, kod adı, Android/HyperOS sürümü ve kilit bilgisini oku."""
    try:
        devices = list_adb_devices(adb_cmd, timeout=timeout)
    except Exception as e:
        return {"ok": False, "error": f"ADB taraması başarısız: {e}"}

    if not devices:
        return {
            "ok": False,
            "error": "ADB modunda bağlı cihaz bulunamadı! Telefonda USB Hata Ayıklama açık ve kablo bağlı olmalıdır.",
        }

    dev = devices[0]
    serial = dev["serial"]
    state = dev["state"]

    if state == "unauthorized":
        return {
            "ok": False,
            "error": "Cihaz yetkisiz (unauthorized)! Telefon ekranındaki 'USB hata ayıklamaya izin ver' uyarısını onaylayın.",
        }

    if state != "device":
        return {
            "ok": True,
            "adb_cmd": adb_cmd,
            "serial": serial,
            "state": state,
            "model": "—",
            "device": "—",
            "android": "—",
            "os_version": "—",
            "locked": "—",
        }

    model = adb_getprop(adb_cmd, "ro.product.model", serial) or "Bilinmiyor"
    codename = adb_getprop(adb_cmd, "ro.product.device", serial) or "Bilinmiyor"
    android_ver = adb_getprop(adb_cmd, "ro.build.version.release", serial) or "?"
    os_ver = (
        adb_getprop(adb_cmd, "ro.mi.os.version.name", serial)
        or adb_getprop(adb_cmd, "ro.build.version.incremental", serial)
        or "—"
    )
    flash_locked = adb_getprop(adb_cmd, "ro.boot.flash.locked", serial)
    if flash_locked == "1":
        locked_str = "Kilitli"
    elif flash_locked == "0":
        locked_str = "Açık"
    else:
        locked_str = flash_locked or "Bilinmiyor"

    return {
        "ok": True,
        "adb_cmd": adb_cmd,
        "serial": serial,
        "state": state,
        "model": model,
        "device": codename,
        "android": android_ver,
        "os_version": os_ver,
        "locked": locked_str,
    }


def adb_reboot(adb_cmd: str, mode: str = "", serial: str | None = None, timeout: float = 10.0) -> dict:
    """ADB ile cihazı normal, bootloader (fastboot) veya recovery modunda yeniden başlat."""
    cmd = [adb_cmd]
    if serial:
        cmd.extend(["-s", serial])
    cmd.append("reboot")
    if mode:
        cmd.append(mode)
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            **_subprocess_kwargs(),
        )
        if proc.returncode != 0:
            err = (proc.stderr or proc.stdout or "").strip()
            return {"ok": False, "error": f"ADB reboot hatası: {err}"}
        return {"ok": True, "output": (proc.stdout or "OK").strip()}
    except Exception as e:
        return {"ok": False, "error": f"ADB reboot hatası: {e}"}


def adb_restart_server(adb_cmd: str, timeout: float = 15.0) -> dict:
    """ADB sunucusunu durdurup yeniden başlat."""
    try:
        subprocess.run(
            [adb_cmd, "kill-server"],
            capture_output=True,
            text=True,
            timeout=timeout,
            **_subprocess_kwargs(),
        )
        proc = subprocess.run(
            [adb_cmd, "start-server"],
            capture_output=True,
            text=True,
            timeout=timeout,
            **_subprocess_kwargs(),
        )
        if proc.returncode != 0:
            err = (proc.stderr or proc.stdout or "").strip()
            return {"ok": False, "error": f"ADB sunucu başlatılamadı: {err}"}
        return {"ok": True, "output": "ADB sunucusu yeniden başlatıldı."}
    except Exception as e:
        return {"ok": False, "error": f"ADB sunucu hatası: {e}"}


# ═══════════════════════════════════════════════════════════════════
# 72/168 SAAT BEKLEME TAKİBİ (KOD 20036)
# ═══════════════════════════════════════════════════════════════════

def parse_wait_hours(desc_en: str):
    """Xiaomi descEN mesajından (ör. 'Please unlock 72 hours later') saat değerini ayıkla."""
    match = re.search(r"(\d+)\s*(?:hours?|hrs?|h\b)", str(desc_en or ""), re.IGNORECASE)
    if not match:
        return None
    hours = int(match.group(1))
    return hours if hours > 0 else None


def compute_wait_until_utc(hours: int) -> str:
    """Belirtilen saat kadar sonrası için UTC ISO zaman damgası üret."""
    target = datetime.now(timezone.utc) + timedelta(hours=max(1, int(hours)))
    return target.isoformat()


def format_wait_remaining(wait_until_iso: str, lang: str = "tr") -> dict:
    """Kayıtlı bekleme zamanından kalan gün/saat/dakika bilgisini hesapla."""
    raw = str(wait_until_iso or "").strip()
    if not raw:
        return {"active": False, "expired": False, "remaining_seconds": 0, "text": "", "target_str": ""}

    try:
        target_utc = datetime.fromisoformat(raw)
        if target_utc.tzinfo is None:
            target_utc = target_utc.replace(tzinfo=timezone.utc)
    except Exception:
        return {"active": False, "expired": False, "remaining_seconds": 0, "text": "", "target_str": ""}

    now_utc = datetime.now(timezone.utc)
    diff_sec = int((target_utc - now_utc).total_seconds())
    target_local_str = target_utc.astimezone().strftime("%d.%m.%Y %H:%M")

    if diff_sec <= 0:
        return {
            "active": True,
            "expired": True,
            "remaining_seconds": 0,
            "text": "0s 0d" if lang == "tr" else "0h 0m",
            "target_str": target_local_str,
        }

    days, rem = divmod(diff_sec, 86400)
    hours, rem = divmod(rem, 3600)
    mins, secs = divmod(rem, 60)

    if lang == "en":
        parts = []
        if days:
            parts.append(f"{days}d")
        parts.append(f"{hours}h {mins:02d}m {secs:02d}s")
        text = " ".join(parts)
    else:
        parts = []
        if days:
            parts.append(f"{days} gün")
        parts.append(f"{hours} sa {mins:02d} dk {secs:02d} sn")
        text = " ".join(parts)

    return {
        "active": True,
        "expired": False,
        "remaining_seconds": diff_sec,
        "text": text,
        "target_str": target_local_str,
    }


# ═══════════════════════════════════════════════════════════════════
# OTOMATİK USB ALGILAMA VE TEK TIKLA CİHAZ / SÜRÜCÜ TEŞHİSİ
# ═══════════════════════════════════════════════════════════════════

def detect_connected_device_quick(timeout: float = 2.0) -> dict:
    """
    Sadece yerelde mevcut fastboot/adb ile bağlı USB cihazını hızlıca yokla.
    Arka planda asla otomatik indirme tetiklemez.
    """
    fb_cmd = find_fastboot()
    adb_cmd = find_adb()

    if not fb_cmd and not adb_cmd:
        return {"mode": "no_tools", "serial": "", "state": "", "count": 0}

    if fb_cmd:
        try:
            fb_devs = list_fastboot_devices(fb_cmd, timeout=timeout)
            if fb_devs:
                return {
                    "mode": "fastboot",
                    "serial": fb_devs[0],
                    "state": "fastboot",
                    "count": len(fb_devs),
                }
        except Exception:
            pass

    if adb_cmd:
        try:
            adb_devs = list_adb_devices(adb_cmd, timeout=timeout)
            if adb_devs:
                first = adb_devs[0]
                return {
                    "mode": "adb",
                    "serial": first["serial"],
                    "state": first["state"],
                    "count": len(adb_devs),
                }
        except Exception:
            pass

    return {"mode": "none", "serial": "", "state": "", "count": 0}


def get_fastboot_diagnostics(fastboot_cmd: str, stop_event: threading.Event | None = None) -> dict:
    """Bağlı Fastboot cihazından ayrıntılı getvar teşhis bilgilerini oku."""
    try:
        devices = list_fastboot_devices(fastboot_cmd, timeout=4.0)
    except Exception as e:
        return {"ok": False, "error": f"Fastboot cihaz taraması başarısız: {e}"}

    if not devices:
        return {
            "ok": False,
            "error": "Fastboot modunda bağlı cihaz bulunamadı! Telefonu Fastboot moduna alıp USB ile bağlayın.",
        }

    serial = devices[0]
    var_keys = (
        "product",
        "unlocked",
        "current-slot",
        "slot-count",
        "anti",
        "secure",
        "version-bootloader",
        "serialno",
    )
    vars_out = {}
    for key in var_keys:
        if stop_event is not None and stop_event.is_set():
            return {"ok": False, "error": "Teşhis kullanıcı tarafından iptal edildi."}
        res = query_fastboot_var(
            fastboot_cmd,
            key,
            ("getvar", key),
            stop_event=stop_event,
            timeout=4.0,
        )
        if res.get("ok") and res.get("value"):
            vars_out[key] = res["value"]
        else:
            vars_out[key] = "—"

    return {
        "ok": True,
        "fastboot_cmd": fastboot_cmd,
        "serial": serial,
        "vars": vars_out,
    }


def check_windows_usb_drivers(timeout: float = 12.0) -> dict:
    """Windows PnP üzerinden Android / Xiaomi / Fastboot / ADB USB sürücü durumunu denetle."""
    if platform.system() != "Windows":
        return {"ok": False, "error": "Windows PnP sürücü teşhisi yalnızca Windows üzerinde kullanılabilir."}

    ps_script = (
        "$devs = Get-PnpDevice | Where-Object { "
        "$_.FriendlyName -match 'Android|Xiaomi|Fastboot|ADB|Bootloader|Kedacom|LeMobile|Qualcomm' -or "
        "$_.InstanceId -match 'VID_2717|VID_18D1|VID_05C6' "
        "} | Select-Object FriendlyName, InstanceId, Status, Class, Problem; "
        "if ($null -eq $devs) { '[]' } else { $devs | ConvertTo-Json -Compress }"
    )
    try:
        proc = subprocess.run(
            ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_script],
            capture_output=True,
            text=True,
            timeout=timeout,
            **_subprocess_kwargs(),
        )
        raw_out = (proc.stdout or "").strip()
        if proc.returncode != 0 and not raw_out:
            err = (proc.stderr or "").strip() or f"PowerShell çıkış kodu {proc.returncode}"
            return {"ok": False, "error": f"Sürücü teşhisi çalıştırılamadı: {err}"}

        parsed = json.loads(raw_out) if raw_out else []
        if isinstance(parsed, dict):
            devices = [parsed]
        elif isinstance(parsed, list):
            devices = [d for d in parsed if isinstance(d, dict)]
        else:
            devices = []

        healthy = []
        problems = []
        for dev in devices:
            status = str(dev.get("Status") or "").strip().upper()
            problem = dev.get("Problem")
            has_problem = status != "OK" or (problem not in (None, 0, "", "CM_PROB_NONE"))
            if has_problem:
                problems.append(dev)
            else:
                healthy.append(dev)

        return {
            "ok": True,
            "devices": devices,
            "healthy_devices": healthy,
            "problem_devices": problems,
            "driver_inf_exists": bool(find_usb_driver_inf()),
        }
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": "Windows sürücü teşhisi zaman aşımına uğradı."}
    except Exception as e:
        return {"ok": False, "error": f"Sürücü teşhisi hatası: {e}"}

