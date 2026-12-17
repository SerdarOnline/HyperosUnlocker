"""
HyperOS Bootloader Unlocker - CLI Version
Copyright © 2026 SerdarOnline
https://forum.miuiturkiye.net/uyeler/serdaronline.99036/
MiuiTürkiye Forum: https://forum.miuiturkiye.net/

Bu yazılım SerdarOnline tarafından geliştirilmiştir.
Telif hakkı koruması aktiftir. Yetkisiz değişiklik yasaktır.
"""

import json
import os
import sys
import threading
import time
from datetime import datetime, timedelta

from core import (
    APP_NAME,
    APP_VERSION,
    BEIJING_TZ,
    COPYRIGHT,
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
    generate_device_id,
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

# Lisans kontrolü yap
check_author_integrity(gui_mode=False)

# --- VARSAYILAN AYARLAR (İsterseniz doğrudan burada doldurabilirsiniz) ---
TOKEN = "BURAYA_TOKEN_GELECEK"
USER_ID = "BURAYA_USER_ID_GELECEK"
THREAD_COUNT = 10
FEEDTIME_MS = 450
STAGGERED_DELAY_MS = 5
RETRY_ATTEMPTS = 2
REQUEST_TIMEOUT = 2.0
VERSION_CODE = DEFAULT_VERSION_CODE
VERSION_NAME = DEFAULT_VERSION_NAME

logger = SessionLogger("hyperosunlocker_cli")


class Colors:
    HEADER = "\033[95m"
    BLUE = "\033[94m"
    CYAN = "\033[96m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    RED = "\033[91m"
    ENDC = "\033[0m"
    BOLD = "\033[1m"


_PRINT_LOCK = threading.Lock()


def log_print(message: str, color: str = "", level: str = "INFO", end: str = "\n") -> None:
    """Hem terminale hem log dosyasına thread-safe yazdır."""
    with _PRINT_LOCK:
        print(color + message + Colors.ENDC, end=end)
    logger.write(message, level=level)


def resolve_credentials(settings: dict):
    """Token ve User ID'yi kod sabiti, env var, settings.json veya kullanıcı girişiyle al."""
    token = "" if TOKEN == "BURAYA_TOKEN_GELECEK" else TOKEN.strip()
    user_id = "" if USER_ID == "BURAYA_USER_ID_GELECEK" else USER_ID.strip()

    if not token:
        token = os.environ.get("HYPEROS_TOKEN", "").strip()
    if not user_id:
        user_id = os.environ.get("HYPEROS_USER_ID", "").strip()

    if not token and settings.get("save_credentials"):
        token = str(settings.get("token", "")).strip()
    if not user_id and settings.get("save_credentials"):
        user_id = str(settings.get("user_id", "")).strip()

    if token and user_id:
        return token, user_id

    log_print("⚠️ Token veya User ID ayarlanmamış!", Colors.YELLOW, level="WARNING")
    log_print("📝 Lütfen bilgileri girin (çıkmak için boş bırakabilirsiniz):", Colors.CYAN)
    if not token:
        token = input("  Token (new_bbs_serviceToken): ").strip()
    if not user_id and token:
        user_id = input("  User ID (userId): ").strip()

    if not token or not user_id:
        log_print("❌ TOKEN ve User ID boş bırakılamaz!", Colors.RED, level="ERROR")
        return None, None

    save_choice = input("  Bu bilgiler settings.json'a kaydedilsin mi? (e/h) [h]: ").strip().lower()
    if save_choice == "e":
        settings["save_credentials"] = True
        settings["token"] = token
        settings["user_id"] = user_id
        save_settings(settings)
        log_print("💾 Token ve User ID settings.json dosyasına kaydedildi.", Colors.GREEN, level="SUCCESS")

    return token, user_id


def send_request(
    http,
    thread_id: int,
    token: str,
    user_id: str,
    device_id: str,
    user_agents: list,
    version_code: str,
    version_name: str,
    request_timeout: float,
    retry_attempts: int,
    success_event: threading.Event,
    auth_failed_event: threading.Event,
    result_lock: threading.Lock,
    attempt: int = 0,
) -> None:
    """Başvuru isteği gönder ve sonucu işle."""
    if success_event.is_set() or auth_failed_event.is_set() or attempt > retry_attempts:
        return

    user_agent = user_agents[thread_id % len(user_agents)]
    headers = build_headers(
        token=token,
        user_id=user_id,
        device_id=device_id,
        user_agent=user_agent,
        version_code=version_code,
        version_name=version_name,
    )
    body = json.dumps({"is_retry": True}).encode("utf-8")

    now_bj = datetime.now(BEIJING_TZ)
    log_print(
        f"[Thread-{thread_id}] Başvuru gönderiliyor... Pekin: {now_bj.strftime('%H:%M:%S.%f')[:-3]}",
        Colors.CYAN,
    )

    try:
        resp = http.request("POST", UNLOCK_URL, headers=headers, body=body, timeout=request_timeout)
        server_date = resp.headers.get("Date", "Bilinmiyor")
        parsed = parse_apply_response(resp.status, resp.data)
        outcome = parsed["outcome"]

        if outcome == "approved":
            with result_lock:
                first_win = not success_event.is_set()
                success_event.set()
            if first_win:
                log_print(f"[Thread-{thread_id}] Server Date: {server_date}", Colors.BLUE)
                log_print("🎉 !!! BAŞARILI !!! Kilit açma izni alındı!", Colors.GREEN + Colors.BOLD, level="SUCCESS")
            return

        if outcome == "quota_reached":
            log_print(
                f"[Thread-{thread_id}] ⚠️ {parsed['message']} | Server Date: {server_date}",
                Colors.YELLOW,
                level="WARNING",
            )
            return

        if outcome == "blocked":
            log_print(
                f"[Thread-{thread_id}] ⛔ {parsed['message']} | Server Date: {server_date}",
                Colors.RED,
                level="ERROR",
            )
            return

        if outcome == "auth_error":
            with result_lock:
                first_err = not auth_failed_event.is_set()
                auth_failed_event.set()
            if first_err:
                log_print(f"[Thread-{thread_id}] ❌ {parsed['message']}", Colors.RED, level="ERROR")
            return

        if outcome == "retryable":
            if attempt < retry_attempts and not success_event.is_set():
                log_print(
                    f"[Thread-{thread_id}] 🔄 {parsed['message']}, yeniden deniyor ({attempt + 1}/{retry_attempts})...",
                    Colors.YELLOW,
                    level="WARNING",
                )
                time.sleep(0.05)
                send_request(
                    http,
                    thread_id,
                    token,
                    user_id,
                    device_id,
                    user_agents,
                    version_code,
                    version_name,
                    request_timeout,
                    retry_attempts,
                    success_event,
                    auth_failed_event,
                    result_lock,
                    attempt + 1,
                )
            else:
                log_print(f"[Thread-{thread_id}] ❌ Maksimum deneme sayısına ulaşıldı.", Colors.RED, level="ERROR")
            return

        log_print(
            f"[Thread-{thread_id}] ℹ️ {parsed['message']} | Server Date: {server_date}",
            Colors.YELLOW,
            level="WARNING",
        )

    except Exception as e:
        if attempt < retry_attempts and not success_event.is_set():
            log_print(
                f"[Thread-{thread_id}] 📡 Hata: {e}, yeniden deniyor ({attempt + 1}/{retry_attempts})...",
                Colors.YELLOW,
                level="WARNING",
            )
            time.sleep(0.05)
            send_request(
                http,
                thread_id,
                token,
                user_id,
                device_id,
                user_agents,
                version_code,
                version_name,
                request_timeout,
                retry_attempts,
                success_event,
                auth_failed_event,
                result_lock,
                attempt + 1,
            )
        else:
            log_print(f"[Thread-{thread_id}] ❌ Hata: {e}", Colors.RED, level="ERROR")


def attack_sequence(
    http,
    token: str,
    user_id: str,
    device_id: str,
    thread_count: int,
    staggered_delay_ms: int,
    retry_attempts: int,
    request_timeout: float,
    version_code: str,
    version_name: str,
):
    """Thread'leri kademeli olarak ateşle ve sonuç durumunu döndür."""
    user_agents = get_user_agents(version_name)
    success_event = threading.Event()
    auth_failed_event = threading.Event()
    result_lock = threading.Lock()
    threads = []

    stagger_sec = max(0.0, staggered_delay_ms / 1000.0)
    for i in range(thread_count):
        if success_event.is_set() or auth_failed_event.is_set():
            break
        t = threading.Thread(
            target=send_request,
            args=(
                http,
                i,
                token,
                user_id,
                device_id,
                user_agents,
                version_code,
                version_name,
                request_timeout,
                retry_attempts,
                success_event,
                auth_failed_event,
                result_lock,
            ),
            daemon=True,
        )
        threads.append(t)
        t.start()
        if stagger_sec > 0:
            time.sleep(stagger_sec)

    for t in threads:
        t.join()

    return success_event.is_set(), auth_failed_event.is_set()


def run_status_check(http, token: str, user_id: str, device_id: str, version_code: str, version_name: str):
    """bl-switch/state sorgusu yap ve sonucu yazdır."""
    log_print("\n🔍 Hesap ve token durumu sorgulanıyor...", Colors.CYAN)
    res = check_unlock_status(
        http=http,
        token=token,
        user_id=user_id,
        device_id=device_id,
        timeout=5.0,
        version_code=version_code,
        version_name=version_name,
    )
    status = res.get("status")
    msg = res.get("message", "")
    if status in ("approved", "eligible"):
        log_print(f"✅ {msg}", Colors.GREEN, level="SUCCESS")
    elif status in ("cooldown_or_quota", "ineligible", "unknown"):
        log_print(f"⚠️ {msg}", Colors.YELLOW, level="WARNING")
    else:
        log_print(f"❌ {msg}", Colors.RED, level="ERROR")
    return res


def run_ping_optimize(settings: dict):
    """5 örnekle ping ölç ve settings.json'ı güncelle."""
    http = create_http_pool(maxsize=4, connect_timeout=3.0, read_timeout=3.0)
    try:
        log_print("\n📡 Ping testi yapılıyor (ısınma + 5 örnek)...", Colors.CYAN)
        stats = measure_ping_samples(http, url=PREWARM_URL, samples=5, timeout=3.0, warmup=True)
        if not stats:
            log_print("❌ Ping testi başarısız oldu.", Colors.RED, level="ERROR")
            return

        samples_str = ", ".join(f"{x:.0f}ms" for x in stats["samples_ms"])
        feedtime_ms, stagger_ms, quality = recommend_timing(stats["median_ms"])

        log_print(f"📍 Örnekler: [{samples_str}]", Colors.BLUE)
        log_print(
            f"📊 Min: {stats['min_ms']:.0f}ms | Medyan: {stats['median_ms']:.0f}ms | Maks: {stats['max_ms']:.0f}ms",
            Colors.GREEN,
        )
        log_print(f"✨ Bağlantı Kalitesi: {quality}", Colors.GREEN, level="SUCCESS")
        log_print(f"⚙️ Önerilen Feed Time: {feedtime_ms}ms | Thread Aralığı: {stagger_ms}ms", Colors.CYAN)

        apply_choice = input("\nBu ayarlar settings.json'a kaydedilsin mi? (e/h) [e]: ").strip().lower()
        if apply_choice in ("", "e"):
            settings["feedtime_ms"] = feedtime_ms
            settings["staggered_delay_ms"] = stagger_ms
            save_settings(settings)
            log_print("💾 Ayarlar güncellendi ve kaydedildi.", Colors.GREEN, level="SUCCESS")
    finally:
        http.clear()


def run_attack_flow(settings: dict, test_mode: bool = False):
    """Zamanlanmış başvuru veya test modu akışını çalıştır."""
    token, user_id = resolve_credentials(settings)
    if not token or not user_id:
        return

    thread_count = int(settings.get("thread_count", THREAD_COUNT))
    feedtime_ms = int(settings.get("feedtime_ms", FEEDTIME_MS))
    staggered_delay_ms = int(settings.get("staggered_delay_ms", STAGGERED_DELAY_MS))
    retry_attempts = int(settings.get("retry_attempts", RETRY_ATTEMPTS))
    request_timeout = float(settings.get("request_timeout", REQUEST_TIMEOUT))
    version_code = str(settings.get("version_code", VERSION_CODE))
    version_name = str(settings.get("version_name", VERSION_NAME))
    device_id = generate_device_id()

    http = create_http_pool(
        maxsize=thread_count + 5,
        connect_timeout=request_timeout,
        read_timeout=request_timeout + 3.0,
    )

    try:
        if test_mode:
            log_print("\n🧪 TEST MODU - Beklemeden istek gönderiliyor...", Colors.YELLOW, level="WARNING")
            success, auth_failed = attack_sequence(
                http,
                token,
                user_id,
                device_id,
                thread_count,
                staggered_delay_ms,
                retry_attempts,
                request_timeout,
                version_code,
                version_name,
            )
            if success:
                log_print("\n✅ Test başarılı! Kilit açma izni alındı!", Colors.GREEN + Colors.BOLD, level="SUCCESS")
            elif auth_failed:
                log_print("\n❌ Token geçersiz veya süresi dolmuş!", Colors.RED, level="ERROR")
            else:
                if settings.get("check_status_after", True):
                    time.sleep(1.5)
                    post = run_status_check(http, token, user_id, device_id, version_code, version_name)
                    if post.get("status") == "approved":
                        log_print("\n🎉 Sessiz onay doğrulandı!", Colors.GREEN + Colors.BOLD, level="SUCCESS")
                        return
                log_print("\n⚠️ Test tamamlandı.", Colors.YELLOW, level="WARNING")
            return

        # 0. DNS Prefetch
        if settings.get("dns_prefetch", True):
            log_print("\n🌐 DNS ön belleğe alınıyor...", Colors.CYAN)
            prefetch_dns(http, timeout=1.5)
            log_print("✅ DNS önbelleği hazır.", Colors.GREEN)

        # 1. İşlem öncesi durum kontrolü
        if settings.get("check_status_before", True):
            pre = run_status_check(http, token, user_id, device_id, version_code, version_name)
            if pre.get("status") == "auth_error":
                log_print("❌ Geçersiz token nedeniyle işlem iptal edildi.", Colors.RED, level="ERROR")
                return
            if pre.get("status") == "approved":
                log_print("🎉 Hesabınız zaten onaylı!", Colors.GREEN + Colors.BOLD, level="SUCCESS")
                return

        # 2. Çoklu NTP Senkronizasyonu (Paralel hız ölçümü)
        log_print("\n⏰ NTP sunucuları ölçülüyor ve Pekin saati senkronize ediliyor...", Colors.YELLOW)

        def _log_ntp(server, rtt_ms, err):
            if err is None and rtt_ms is not None:
                log_print(f"[NTP] {server} {rtt_ms:.2f}ms", Colors.CYAN)
            else:
                log_print(f"[NTP] {server} başarısız ({err})", Colors.YELLOW, level="WARNING")

        try:
            start_beijing, start_monotonic, ntp_server, rtt_ms = sync_beijing_time(on_result=_log_ntp)
            tr_time = start_beijing.astimezone(TURKEY_TZ)
            log_print(
                f"✅ En hızlı NTP: {ntp_server} ({rtt_ms:.2f}ms) | "
                f"Pekin: {start_beijing.strftime('%Y-%m-%d %H:%M:%S')} | "
                f"Türkiye: {tr_time.strftime('%H:%M:%S')}",
                Colors.GREEN,
                level="SUCCESS",
            )
        except Exception as e:
            log_print(f"❌ NTP Hatası: {e}", Colors.RED, level="ERROR")
            return

        # 3. Ping testi
        stats = measure_ping_samples(http, url=PREWARM_URL, samples=3, timeout=2.0, warmup=True)
        if stats:
            log_print(f"📡 SGP API Medyan Ping: {stats['median_ms']:.0f}ms", Colors.GREEN)
            if stats["median_ms"] > 200 and feedtime_ms < 600:
                log_print(
                    f"⚠️ Yüksek ping! Feedtime değerini artırmayı düşünün (şu an: {feedtime_ms}ms)",
                    Colors.YELLOW,
                    level="WARNING",
                )

        # 4. Bekleme Modu
        target_time = next_beijing_midnight(start_beijing)
        trigger_time = target_time - timedelta(milliseconds=feedtime_ms)

        log_print(f"\n🎯 Hedef Saat (Pekin): {target_time.strftime('%Y-%m-%d %H:%M:%S')}", Colors.BLUE)
        log_print(f"⚡ Tetiklenme: {trigger_time.strftime('%H:%M:%S.%f')[:-3]} (Feedtime: {feedtime_ms}ms)", Colors.BLUE)
        log_print("\n⏳ Bekleniyor, lütfen scripti kapatmayın...\n", Colors.YELLOW)

        warmed = False
        success = False
        auth_failed = False
        while True:
            now_bj = current_beijing_time(start_beijing, start_monotonic)
            remaining = (trigger_time - now_bj).total_seconds()

            if 1.5 < remaining < 2.0 and not warmed:
                log_print("🔥 Bağlantı ısıtılıyor...", Colors.CYAN)
                try:
                    http.request("HEAD", PREWARM_URL, retries=False, timeout=2.0)
                except Exception:
                    pass
                warmed = True

            if now_bj >= trigger_time:
                log_print("\n━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━", Colors.BOLD + Colors.RED)
                log_print("        🚀 SALDIRI BAŞLADI 🚀", Colors.BOLD + Colors.RED)
                log_print("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n", Colors.BOLD + Colors.RED)
                success, auth_failed = attack_sequence(
                    http,
                    token,
                    user_id,
                    device_id,
                    thread_count,
                    staggered_delay_ms,
                    retry_attempts,
                    request_timeout,
                    version_code,
                    version_name,
                )
                break

            time.sleep(0.05 if remaining > 2.5 else 0.001)

        if success:
            log_print("\n✅ İşlem başarıyla tamamlandı! Kilit açma izni alındı!", Colors.GREEN + Colors.BOLD, level="SUCCESS")
        elif auth_failed:
            log_print("\n❌ Token geçersiz veya süresi dolmuş!", Colors.RED, level="ERROR")
        else:
            if settings.get("check_status_after", True):
                time.sleep(1.5)
                post = run_status_check(http, token, user_id, device_id, version_code, version_name)
                if post.get("status") == "approved":
                    log_print("\n🎉 Sessiz onay doğrulandı! İzininiz tanımlanmış!", Colors.GREEN + Colors.BOLD, level="SUCCESS")
                    return
            log_print("\n⚠️ Tüm denemeler tamamlandı, izin henüz alınamadı.", Colors.YELLOW, level="WARNING")
    finally:
        http.clear()


def main():
    check_author_integrity(gui_mode=False)

    log_print(
        Colors.CYAN
        + Colors.BOLD
        + f"""
╔══════════════════════════════════════════════════════════════╗
║   {APP_NAME} v{APP_VERSION} - CLI Version               ║
║   {COPYRIGHT}                             ║
║   MiuiTürkiye Forum                                          ║
╚══════════════════════════════════════════════════════════════╝
"""
        + Colors.ENDC
    )
    log_print(f"📁 Loglar kaydediliyor: {os.path.basename(logger.file_path)}", Colors.CYAN)

    settings = load_settings()

    while True:
        print(Colors.BOLD + "\nMenü:" + Colors.ENDC)
        print("  1. 🚀 Zamanlanmış Başvuru Başlat (Pekin 00:00)")
        print("  2. 🔍 Hesap / Token Durumunu Kontrol Et")
        print("  3. ⚡ Ping Testi ve Otomatik Optimizasyon")
        print("  4. 🧪 Test Modu (Beklemeden İstek Gönder)")
        print("  5. 🚪 Çıkış")

        choice = input(Colors.BOLD + "\nSeçiminiz (1-5): " + Colors.ENDC).strip()

        if choice == "1":
            run_attack_flow(settings, test_mode=False)
        elif choice == "2":
            token, user_id = resolve_credentials(settings)
            if token and user_id:
                http = create_http_pool(maxsize=2, connect_timeout=5.0, read_timeout=5.0)
                try:
                    run_status_check(
                        http,
                        token,
                        user_id,
                        generate_device_id(),
                        str(settings.get("version_code", VERSION_CODE)),
                        str(settings.get("version_name", VERSION_NAME)),
                    )
                finally:
                    http.clear()
        elif choice == "3":
            run_ping_optimize(settings)
        elif choice == "4":
            run_attack_flow(settings, test_mode=True)
        elif choice == "5":
            log_print("\nProgram sonlandırıldı - By SerdarOnline", Colors.CYAN)
            break
        else:
            log_print("⚠️ Geçersiz seçim, lütfen 1-5 arası bir değer girin.", Colors.YELLOW, level="WARNING")

    logger.close("Program Sonlandırıldı")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        log_print("\n\n⚠️ Kullanıcı tarafından durduruldu.", Colors.YELLOW, level="WARNING")
        logger.close("Program Durduruldu (Ctrl+C)")
        sys.exit(0)
    except Exception as e:
        log_print(f"\n❌ Beklenmeyen hata: {e}", Colors.RED, level="ERROR")
        logger.close(f"Program Hata ile Sonlandırıldı ({e})")
        sys.exit(1)
