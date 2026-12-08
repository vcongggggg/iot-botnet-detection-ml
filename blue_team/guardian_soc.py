# -*- coding: utf-8 -*-
"""
BLUE TEAM — TRẠM GÁC AI NIDS / ADMIN SOC GUARDIAN (MÁY 1 - LOOPBACK ISOLATED)
Khởi chạy dịch vụ AI NIDS Guardian mặc định chỉ lắng nghe trên 127.0.0.1:5000 để
máy Red Team bên ngoài mạng LAN không thể truy cập API phân tích hay dashboard quản trị.
"""

import argparse
import ipaddress
import os
import sys
import threading
from http.server import ThreadingHTTPServer


def _parse_port(val) -> int:
    """Validate a port number 0..65535 (ponytail round-2 #6). Port 0 is
    allowed (ephemeral / test use)."""
    if isinstance(val, bool):
        raise ValueError("Invalid port: must be an integer")
    try:
        port = int(val)
    except (TypeError, ValueError):
        raise ValueError(f"Invalid port: {val!r} (must be an integer)") from None
    if not (0 <= port <= 65535):
        raise ValueError(f"Port out of range (0..65535): {port}")
    return port


class _BoundedThreadingHTTPServer(ThreadingHTTPServer):
    """ThreadingHTTPServer with a hard cap on concurrent request threads
    (ponytail round-2 #5). When the cap (64) is hit, the connection is
    closed immediately instead of spawning another thread, so a flood of
    slow connections cannot exhaust threads/memory."""
    _request_semaphore = threading.BoundedSemaphore(64)

    def process_request(self, request, client_address):
        if not self._request_semaphore.acquire(blocking=False):
            try:
                request.close()
            except Exception:
                pass
            return
        try:
            super().process_request(request, client_address)
        except Exception:
            self._request_semaphore.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self._request_semaphore.release()

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Blue Team AI NIDS / Admin SOC Guardian (Loopback Isolated)"
    )
    parser.add_argument(
        "--host",
        type=str,
        default="127.0.0.1",
        help="Địa chỉ lắng nghe SOC (mặc định 127.0.0.1 để cô lập khỏi mạng LAN Red Team)",
    )
    parser.add_argument(
        "--port",
        type=_parse_port,
        default=_parse_port(os.environ.get("GUARDIAN_PORT", 5000)),
        help="Cổng Admin SOC Dashboard (mặc định: 5000)",
    )
    parser.add_argument(
        "--allow-lan",
        action="store_true",
        help="Cho phép bind địa chỉ ngoài loopback (mặc định: từ chối; chỉ dùng khi cố ý mở LAN)",
    )
    args = parser.parse_args()

    # Refuse non-loopback bind unless --allow-lan is given (ponytail round-2 #15):
    # /api/inspect_flow and /api/stats have no auth, so a LAN bind would
    # expose the SOC API to the whole network.
    try:
        is_loopback = ipaddress.ip_address(args.host).is_loopback
    except ValueError:
        is_loopback = args.host in ("localhost",)
    if not is_loopback and not args.allow_lan:
        raise SystemExit(
            f"Refusing non-loopback bind {args.host!r}: the SOC API has no auth "
            "on /api/inspect_flow and /api/stats. Use --allow-lan to override."
        )

    if not os.environ.get("SOC_ADMIN_TOKEN", "").strip():
        raise RuntimeError(
            "SOC_ADMIN_TOKEN environment variable is required and must not be unset or empty."
        )

    from live_demo import ai_nids_guardian_server as guardian

    print("=" * 72)
    print(" BLUE TEAM — TRẠM GÁC AI IoT-NIDS (ADMIN SOC GUARDIAN)")
    print(f" - Dashboard & Internal API : http://{args.host}:{args.port}")
    if is_loopback:
        print(" - Chế độ cô lập mạng       : STRICT LOOPBACK ONLY (LAN không thể truy cập :5000)")
    else:
        print(" - Cảnh báo cô lập          : Đang bind địa chỉ ngoài loopback (--allow-lan); đảm bảo firewall chặn Red Team!")
    print("=" * 72)

    server = _BoundedThreadingHTTPServer((args.host, args.port), guardian.GuardianSOCHandler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[*] Đang tắt Blue Team SOC Guardian...")
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    main()
