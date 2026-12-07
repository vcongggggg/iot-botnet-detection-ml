# -*- coding: utf-8 -*-
"""
BLUE TEAM — TRẠM GÁC AI NIDS / ADMIN SOC GUARDIAN (MÁY 1 - LOOPBACK ISOLATED)
Khởi chạy dịch vụ AI NIDS Guardian mặc định chỉ lắng nghe trên 127.0.0.1:5000 để
máy Red Team bên ngoài mạng LAN không thể truy cập API phân tích hay dashboard quản trị.
"""

import argparse
import os
import sys
from http.server import ThreadingHTTPServer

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
        type=int,
        default=int(os.environ.get("GUARDIAN_PORT", 5000)),
        help="Cổng Admin SOC Dashboard (mặc định: 5000)",
    )
    args = parser.parse_args()

    if not os.environ.get("SOC_ADMIN_TOKEN", "").strip():
        raise RuntimeError(
            "SOC_ADMIN_TOKEN environment variable is required and must not be unset or empty."
        )

    from live_demo import ai_nids_guardian_server as guardian

    print("=" * 72)
    print(" BLUE TEAM — TRẠM GÁC AI IoT-NIDS (ADMIN SOC GUARDIAN)")
    print(f" - Dashboard & Internal API : http://{args.host}:{args.port}")
    if args.host in ("127.0.0.1", "::1", "localhost"):
        print(" - Chế độ cô lập mạng       : STRICT LOOPBACK ONLY (LAN không thể truy cập :5000)")
    else:
        print(" - Cảnh báo cô lập          : Đang bind địa chỉ ngoài loopback; đảm bảo firewall chặn Red Team!")
    print("=" * 72)

    server = ThreadingHTTPServer((args.host, args.port), guardian.GuardianSOCHandler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[*] Đang tắt Blue Team SOC Guardian...")
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    main()
