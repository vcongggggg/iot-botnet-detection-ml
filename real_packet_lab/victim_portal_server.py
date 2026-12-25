# -*- coding: utf-8 -*-
"""
Unified IoT Victim Container Server for real_packet_lab:
  - Serves the exact light-mode SmartCam IoT Portal (:8088) using render_iot_portal_html()
  - Runs all 11 other real protocol listeners from victim_services.py
    (HTTP 80, HTTPS 443, Telnet 23/2323, SSH 22, MQTT 1883, DNS 53, NTP 123, C&C 4444/6667/8443)
"""

import json
import os
import sys
import threading
import time
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, "/lab")
import victim_services as vs  # noqa: E402
from victim_iot_server import render_iot_portal_html  # noqa: E402

PORT = 8088
ALLOWED_ACTIONS = {"sync_ntp", "send_mqtt", "toggle_lock"}
state_lock = threading.Lock()
device_state = {
    "device_name": "DUT-SmartCam-Pro-X1",
    "firmware": "v2.4.1-lab",
    "camera_mode": "1080p IR-Auto",
    "temperature": 26.8,
    "humidity": 61,
    "door_lock": "LOCKED",
    "telemetry_sent": 0,
    "last_update": datetime.now().strftime("%H:%M:%S"),
}


class PortalHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        return

    def _send_json(self, code: int, obj: dict):
        raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/api/status":
            with state_lock:
                snap = dict(device_state)
            return self._send_json(200, snap)
        with state_lock:
            snap = dict(device_state)
        html = render_iot_portal_html(
            snap,
            http_port=PORT,
            telnet_port=2323,
            badge_text="● REAL-PACKET LAB (ZEEK 9.0.2 + IPTABLES)",
            telemetry_note="Dịch vụ thật: HTTP / HTTPS / DNS / NTP / MQTT / SSH / Telnet",
        ).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(html)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(html)

    def do_POST(self):
        parsed = urlparse(self.path)
        if parsed.path != "/api/user_action":
            return self._send_json(404, {"error": "Not found"})
        act = (parse_qs(parsed.query).get("act", [""])[0] or "").strip()
        if act not in ALLOWED_ACTIONS:
            return self._send_json(400, {"error": f"Unknown action: {act}"})
        with state_lock:
            device_state["telemetry_sent"] += 1
            device_state["last_update"] = datetime.now().strftime("%H:%M:%S")
            if act == "toggle_lock":
                device_state["door_lock"] = "UNLOCKED" if device_state["door_lock"] == "LOCKED" else "LOCKED"
                msg = f"Đã đổi trạng thái khóa cửa -> {device_state['door_lock']}"
            elif act == "sync_ntp":
                msg = "Đã đồng bộ thời gian NTP (mô phỏng thiết bị)."
            else:
                msg = "Đã phát bản tin MQTT (mô phỏng thiết bị)."
        self._send_json(200, {"status": "ok", "action": act, "message": msg})


def main():
    threads = [
        threading.Thread(target=vs.run_http, args=(80, False), daemon=True),
        threading.Thread(target=vs.run_http, args=(443, True), daemon=True),
        threading.Thread(target=vs.run_tcp_listener, args=(23, b"DUT-IoT login: ", "telnet"), daemon=True),
        threading.Thread(target=vs.run_tcp_listener, args=(2323, b"DUT-SmartCam-Pro-X1 Login: ", "telnet"), daemon=True),
        threading.Thread(target=vs.run_tcp_listener, args=(22, b"SSH-2.0-OpenSSH_9.2p1\r\n", "banner"), daemon=True),
        threading.Thread(target=vs.run_tcp_listener, args=(1883, b"", "mqtt"), daemon=True),
        threading.Thread(target=vs.run_tcp_listener, args=(4444, b"", "cnc"), daemon=True),
        threading.Thread(target=vs.run_tcp_listener, args=(6667, b":lab.irc NOTICE * :ready\r\n", "cnc"), daemon=True),
        threading.Thread(target=vs.run_tcp_listener, args=(8443, b"", "cnc"), daemon=True),
        threading.Thread(target=vs.run_dns_udp, args=(53,), daemon=True),
        threading.Thread(target=vs.run_ntp_udp, args=(123,), daemon=True),
    ]
    for t in threads:
        t.start()
    print("[victim-portal] SmartCam UI on :8088 + 11 real services listening on 0.0.0.0", flush=True)
    srv = ThreadingHTTPServer(("0.0.0.0", PORT), PortalHandler)
    srv.daemon_threads = True
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        vs.STOP.set()


if __name__ == "__main__":
    main()
