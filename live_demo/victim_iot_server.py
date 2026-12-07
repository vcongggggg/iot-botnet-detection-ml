"""
BÊN 3 (NẠN NHÂN - VICTIM): HỆ THỐNG GIẢ LẬP THIẾT BỊ NHÀ THÔNG MINH IoT (SMART CAMERA & SENSOR GATEWAY)
Phục vụ Chương 3: Chức năng của người sử dụng (User) & Thiết bị IoT trong mô hình 3 bên.
- Cung cấp Giao diện Web cho người dùng cuối (User) xem trạng thái Camera/Cảm biến tại cổng 8088.
- Mở cổng dịch vụ mô phỏng Telnet IoT (2323) để nhận các kết nối quản trị từ xa.
- Tự động phát sinh lưu lượng cảm biến hợp lệ (Benign Telemetry) gửi qua Trạm gác AI NIDS (cổng 5000).
"""

import os
import sys
import time
import json
import random
import socket
import argparse
import threading
import urllib.request
from urllib.parse import urlparse, parse_qs
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from datetime import datetime

try:
    from live_demo.ssrf_guard import safe_urlopen, validate_target_url
except ImportError:
    from ssrf_guard import safe_urlopen, validate_target_url

MAX_BODY_BYTES = 1_048_576
ALLOWED_USER_ACTIONS = {"sync_ntp", "send_mqtt", "toggle_lock"}
TELNET_CONN_SEM = threading.Semaphore(64)

GUARDIAN_URL = os.environ.get("GUARDIAN_URL", "http://127.0.0.1:5000")
VICTIM_HTTP_PORT = int(os.environ.get("VICTIM_HTTP_PORT", 8088))
VICTIM_TELNET_PORT = int(os.environ.get("VICTIM_TELNET_PORT", 2323))
VICTIM_HOST = os.environ.get("VICTIM_HOST", "127.0.0.1")

device_state_lock = threading.Lock()

# Trạng thái thiết bị IoT cho người dùng sử dụng
device_state = {
    "device_name": "DUT-SmartCam-Pro-X1",
    "firmware": "v2.4.8-arm64 (Linux Embedded)",
    "status": "ONLINE (Bình thường)",
    "camera_mode": "Đang ghi hình HD 1080p",
    "ir_night_vision": "Tự động (Auto)",
    "door_lock": "ĐÃ KHÓA (Locked)",
    "temperature": 26.5,
    "humidity": 62.0,
    "telemetry_sent": 0,
    "last_update": datetime.now().strftime("%H:%M:%S"),
}


def forward_flow_to_guardian(flow_data):
    """Gửi thông tin luồng mạng sang Bên 2 (Trạm Gác AI NIDS) để phân tích và kiểm tra."""
    try:
        base_url = validate_target_url(GUARDIAN_URL, default_url=GUARDIAN_URL)
        req = urllib.request.Request(
            f"{base_url}/api/inspect_flow",
            data=json.dumps(flow_data).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST"
        )
        with safe_urlopen(req, timeout=2, default_url=GUARDIAN_URL) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception as e:
        # Fail-closed / Degraded Alert khi mất kết nối tới AI NIDS (không trả fake ALLOW)
        return {
            "action": "GUARDIAN_UNREACHABLE",
            "prediction": "DEGRADED_ALERT",
            "confidence": "0.0%",
            "note": f"Guardian unreachable: {str(e)}"
        }


def render_iot_portal_html(
    ds: dict,
    http_port: int,
    telnet_port: int,
    title: str = "Smart Home IoT Portal - Giao Diện Người Sử Dụng",
    heading_suffix: str = "Giao diện Người Sử Dụng",
    badge_text: str = "● ĐANG HOẠT ĐỘNG (PROTECTED BY AI NIDS)",
    telemetry_note: str = "Giao thức: MQTT / HTTP / NTP (Benign)",
) -> str:
    """Render shared SmartCam IoT Portal HTML shared by live_demo Victim and Blue Team Sensor."""
    return f"""<!DOCTYPE html>
<html lang="vi">
<head>
    <meta charset="UTF-8">
    <title>{title}</title>
    <style>
        body {{ font-family: 'Segoe UI', Arial, sans-serif; background: #0f172a; color: #f8fafc; margin: 0; padding: 24px; }}
        .container {{ max-width: 960px; margin: 0 auto; }}
        .header {{ background: #1e293b; padding: 20px 24px; border-radius: 12px; display: flex; justify-content: space-between; align-items: center; border: 1px solid #334155; }}
        .badge {{ background: #10b981; color: #052e16; padding: 6px 14px; border-radius: 20px; font-weight: 700; font-size: 13px; }}
        .grid {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 16px; margin-top: 20px; }}
        .card {{ background: #1e293b; padding: 20px; border-radius: 12px; border: 1px solid #334155; }}
        .card h3 {{ margin-top: 0; color: #94a3b8; font-size: 14px; text-transform: uppercase; }}
        .val {{ font-size: 26px; font-weight: 700; color: #38bdf8; margin: 8px 0; }}
        .btn {{ background: #2563eb; color: white; border: none; padding: 10px 18px; border-radius: 8px; cursor: pointer; font-weight: 600; margin-right: 10px; }}
        .btn:hover {{ background: #1d4ed8; }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <div>
                <h2 style="margin:0;">📹 Thiết Bị IoT: {ds['device_name']} ({heading_suffix})</h2>
                <p style="margin:4px 0 0 0; color:#94a3b8; font-size:14px;">Firmware: {ds['firmware']} | Cổng HTTP: {http_port} | Cổng Telnet: {telnet_port}</p>
            </div>
            <span class="badge">{badge_text}</span>
        </div>
        <div class="grid">
            <div class="card">
                <h3>Nhiệt độ & Độ ẩm cảm biến</h3>
                <div class="val" id="temp">{ds['temperature']} °C / {ds['humidity']}%</div>
                <p style="color:#64748b; font-size:13px;">Cập nhật lúc: <span id="time">{ds['last_update']}</span></p>
            </div>
            <div class="card">
                <h3>Trạng thái Camera & Cửa</h3>
                <div class="val" style="color:#4ade80; font-size:20px;" id="lock">{ds['door_lock']}</div>
                <p style="color:#94a3b8; font-size:13px;">Chế độ: {ds['camera_mode']}</p>
            </div>
            <div class="card">
                <h3>Gói tin cảm biến đã gửi</h3>
                <div class="val" id="cnt">{ds['telemetry_sent']}</div>
                <p style="color:#64748b; font-size:13px;">{telemetry_note}</p>
            </div>
        </div>
        <div class="card" style="margin-top:20px;">
            <h3>Điều khiển thiết bị của Người sử dụng (Tạo luồng mạng Benign thực tế)</h3>
            <button class="btn" onclick="sendNormalAction('sync_ntp')">🔄 Đồng bộ thời gian NTP (Port 123)</button>
            <button class="btn" onclick="sendNormalAction('send_mqtt')">📡 Gửi gói tin cảm biến MQTT (Port 1883)</button>
            <button class="btn" onclick="sendNormalAction('toggle_lock')">🔒 Đổi trạng thái Khóa cửa thông minh</button>
            <span id="msg" style="margin-left:12px; color:#4ade80; font-weight:600;"></span>
        </div>
    </div>
    <script>
        async function sendNormalAction(act) {{
            const res = await fetch('/api/user_action?act=' + encodeURIComponent(act), {{method: 'POST'}});
            const data = await res.json();
            document.getElementById('msg').innerText = data.message || data.error || ('HTTP ' + res.status);
            refreshStatus();
        }}
        async function refreshStatus() {{
            const res = await fetch('/api/status');
            const d = await res.json();
            document.getElementById('temp').innerText = d.temperature + ' °C / ' + d.humidity + '%';
            document.getElementById('lock').innerText = d.door_lock;
            document.getElementById('cnt').innerText = d.telemetry_sent;
            document.getElementById('time').innerText = d.last_update;
        }}
        setInterval(refreshStatus, 2000);
    </script>
</body>
</html>"""


class IoTDeviceHTTPHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def do_GET(self):
        client_ip = self.client_address[0]
        if self.path == "/api/status":
            with device_state_lock:
                snap = dict(device_state)
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.end_headers()
            self.wfile.write(json.dumps(snap, ensure_ascii=False).encode("utf-8"))
            return

        # Gửi luồng truy cập Web của người sử dụng sang AI NIDS để kiểm tra
        flow = {
            "src_ip": client_ip,
            "src_port": random.randint(45000, 62000),
            "dst_ip": "192.168.1.50",
            "id.resp_p": VICTIM_HTTP_PORT,
            "proto": "tcp",
            "duration": round(random.uniform(0.05, 1.85), 3),
            "orig_bytes": random.randint(180, 520),
            "resp_bytes": random.randint(1200, 4500),
            "orig_pkts": random.randint(4, 10),
            "orig_ip_bytes": random.randint(380, 920),
            "resp_pkts": random.randint(5, 12),
            "resp_ip_bytes": random.randint(1500, 5100),
            "conn_state": "SF",
            "history": "ShADadFf"
        }
        verdict = forward_flow_to_guardian(flow)
        if verdict.get("action") == "BLOCK":
            self.send_response(403)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(b"<h1>403 FORBIDDEN - IP BLOCKED BY AI NIDS FIREWALL</h1>")
            return
        elif verdict.get("action") == "GUARDIAN_UNREACHABLE":
            self.send_response(503)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(b"<h1>503 SERVICE UNAVAILABLE - AI NIDS GUARDIAN UNREACHABLE (DEGRADED_ALERT)</h1><p>Fail-closed protection active. Security inspection is currently degraded or unavailable.</p>")
            return

        # Phục vụ giao diện Người sử dụng (User Dashboard của thiết bị IoT)
        with device_state_lock:
            ds = dict(device_state)
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        html = render_iot_portal_html(ds, VICTIM_HTTP_PORT, VICTIM_TELNET_PORT)
        self.wfile.write(html.encode("utf-8"))

    def _send_json_err(self, status: int, error_msg: str):
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.end_headers()
        self.wfile.write(json.dumps({"error": error_msg}).encode("utf-8"))

    def do_POST(self):
        client_ip = self.client_address[0]
        parsed = urlparse(self.path)

        # Luôn đọc + bỏ body theo Content-Length cho mọi nhánh (kể cả 404/400), chặn header lỗi hoặc body > 1 MB
        try:
            raw_len = self.headers.get("Content-Length", "0")
            length = int(raw_len)
        except (ValueError, TypeError):
            self._send_json_err(400, "Invalid Content-Length")
            return
        if length < 0:
            self._send_json_err(400, "Negative Content-Length")
            return
        if length > MAX_BODY_BYTES:
            self._send_json_err(413, "Payload Too Large")
            return
        if length > 0:
            _ = self.rfile.read(length)

        if parsed.path == "/api/user_action":
            qs = parse_qs(parsed.query, keep_blank_values=True)
            act_vals = qs.get("act", [])
            act = act_vals[0] if len(act_vals) == 1 else ""
        elif parsed.path.startswith("/api/user_action/"):
            act = parsed.path[len("/api/user_action/"):]
        else:
            self._send_json_err(404, "Not found")
            return

        if act not in ALLOWED_USER_ACTIONS:
            self._send_json_err(400, f"Invalid action; allowed: {sorted(ALLOWED_USER_ACTIONS)}")
            return

        # Kiểm tra luồng qua AI NIDS TRƯỚC khi thay đổi trạng thái thiết bị (Fail-Closed)
        flow = {
            "src_ip": client_ip,
            "src_port": random.randint(40000, 60000),
            "dst_ip": "192.168.1.50",
            "id.resp_p": 123 if act == "sync_ntp" else (1883 if act == "send_mqtt" else 8088),
            "proto": "udp" if act == "sync_ntp" else "tcp",
            "duration": round(random.uniform(0.12, 2.40), 3),
            "orig_bytes": random.randint(90, 260),
            "resp_bytes": random.randint(120, 480),
            "orig_pkts": random.randint(2, 6),
            "orig_ip_bytes": random.randint(150, 420),
            "resp_pkts": random.randint(2, 6),
            "resp_ip_bytes": random.randint(180, 600),
            "conn_state": "SF",
            "history": "Dd" if act == "sync_ntp" else "ShADadFf"
        }
        verdict = forward_flow_to_guardian(flow)
        if verdict.get("action") == "BLOCK":
            self.send_response(403)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.end_headers()
            self.wfile.write(json.dumps({
                "status": "blocked",
                "message": "403 FORBIDDEN - IP BLOCKED BY AI NIDS FIREWALL"
            }, ensure_ascii=False).encode("utf-8"))
            return
        if verdict.get("action") == "GUARDIAN_UNREACHABLE":
            self.send_response(503)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.end_headers()
            self.wfile.write(json.dumps({
                "status": "degraded",
                "message": "503 SERVICE UNAVAILABLE - AI NIDS GUARDIAN UNREACHABLE (DEGRADED_ALERT)"
            }, ensure_ascii=False).encode("utf-8"))
            return

        with device_state_lock:
            device_state["telemetry_sent"] += 1
            device_state["temperature"] = round(random.uniform(24.5, 28.5), 1)
            device_state["humidity"] = round(random.uniform(55.0, 68.0), 1)
            device_state["last_update"] = datetime.now().strftime("%H:%M:%S")
            if act == "toggle_lock":
                device_state["door_lock"] = "ĐANG MỞ (Unlocked)" if "KHÓA" in device_state["door_lock"] else "ĐÃ KHÓA (Locked)"

        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.end_headers()
        self.wfile.write(json.dumps({
            "status": "ok",
            "message": f"Đã thực thi lệnh! AI NIDS đánh giá: {verdict.get('prediction')} ({verdict.get('confidence')})"
        }, ensure_ascii=False).encode("utf-8"))


def _recv_telnet_line(conn: socket.socket, max_bytes: int = 256) -> str:
    buf = bytearray()
    while len(buf) < max_bytes:
        chunk = conn.recv(1)
        if not chunk or chunk == b"\n":
            break
        if chunk != b"\r":
            buf.extend(chunk)
    return buf.decode("utf-8", errors="replace").strip()


def _handle_telnet_client(conn: socket.socket, addr):
    try:
        conn.settimeout(2.0)
        conn.sendall(b"DUT-SmartCam-Pro-X1 Login: ")
        username = _recv_telnet_line(conn)
        conn.sendall(b"Password: ")
        password = _recv_telnet_line(conn)
        print(f"[HONEYPOT] Telnet auth attempt from {addr[0]}:{addr[1]} user={username!r} pass={password!r}")
    except Exception:
        pass
    finally:
        try:
            conn.close()
        except Exception:
            pass


def run_telnet_honeypot():
    """Giả lập cổng Telnet 2323 đa luồng (giới hạn 64 kết nối đồng thời) trên thiết bị IoT."""
    def _run_bounded_telnet(c: socket.socket, a):
        try:
            _handle_telnet_client(c, a)
        finally:
            TELNET_CONN_SEM.release()

    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        srv.bind((VICTIM_HOST, VICTIM_TELNET_PORT))
        srv.listen(20)
        print(f"[+] [VICTIM IoT] Dịch vụ Telnet IoT đang mở tại {VICTIM_HOST}:{VICTIM_TELNET_PORT}")
        while True:
            conn, addr = srv.accept()
            if not TELNET_CONN_SEM.acquire(blocking=False):
                try:
                    conn.close()
                except Exception:
                    pass
                continue
            try:
                t = threading.Thread(target=_run_bounded_telnet, args=(conn, addr), daemon=True)
                t.start()
            except Exception:
                TELNET_CONN_SEM.release()
                try:
                    conn.close()
                except Exception:
                    pass
    except Exception as e:
        print(f"[!] Lỗi cổng Telnet giả lập: {e}")


def auto_telemetry_loop():
    """Tự động gửi các bản tin cảm biến sạch (Benign) định kỳ mỗi 4 giây."""
    while True:
        time.sleep(4.0)
        with device_state_lock:
            device_state["telemetry_sent"] += 1
            device_state["temperature"] = round(random.uniform(25.0, 27.8), 1)
            device_state["last_update"] = datetime.now().strftime("%H:%M:%S")
        chosen_port = random.choice([443, 123, 53, 8088])
        is_udp = chosen_port in [53, 123]
        proto = "udp" if is_udp else "tcp"
        flow = {
            "src_ip": "192.168.1.50 (IoT-Cam)",
            "src_port": random.randint(35000, 58000),
            "dst_ip": "8.8.8.8 (Cloud-Server)",
            "id.resp_p": chosen_port,
            "proto": proto,
            "duration": round(random.uniform(0.08, 3.20), 3),
            "orig_bytes": random.randint(64, 320),
            "resp_bytes": random.randint(128, 640),
            "orig_pkts": random.randint(2, 8),
            "orig_ip_bytes": random.randint(120, 520),
            "resp_pkts": random.randint(2, 8),
            "resp_ip_bytes": random.randint(180, 820),
            "conn_state": "SF",
            "history": "Dd" if proto == "udp" else "ShADadFf"
        }
        forward_flow_to_guardian(flow)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Thiết bị IoT Nạn nhân (DUT-SmartCam-Pro-X1)")
    parser.add_argument("--host", type=str, default=VICTIM_HOST, help="Địa chỉ host lắng nghe (mặc định: 127.0.0.1)")
    parser.add_argument("--port", "--http-port", dest="http_port", type=int, default=VICTIM_HTTP_PORT, help="Cổng Web UI (mặc định: 8088)")
    parser.add_argument("--telnet-port", type=int, default=VICTIM_TELNET_PORT, help="Cổng Telnet Daemon (mặc định: 2323)")
    parser.add_argument("--guardian-url", type=str, default=GUARDIAN_URL, help="URL Trạm gác AI NIDS (mặc định: http://127.0.0.1:5000)")
    args = parser.parse_args()

    VICTIM_HOST = args.host
    VICTIM_HTTP_PORT = args.http_port
    VICTIM_TELNET_PORT = args.telnet_port
    GUARDIAN_URL = args.guardian_url.rstrip("/")

    print("=" * 70)
    print(" KHỞI ĐỘNG BÊN 3: THIẾT BỊ IoT NẠN NHÂN (SMART CAMERA & SENSOR)")
    print(f" - Giao diện Người sử dụng (Web): http://{VICTIM_HOST}:{VICTIM_HTTP_PORT}")
    print(f" - Cổng dịch vụ Telnet IoT      : Port {VICTIM_TELNET_PORT}")
    print(f" - Kết nối Trạm gác AI NIDS     : {GUARDIAN_URL}")
    print("=" * 70)
    threading.Thread(target=run_telnet_honeypot, daemon=True).start()
    threading.Thread(target=auto_telemetry_loop, daemon=True).start()
    server = ThreadingHTTPServer((VICTIM_HOST, VICTIM_HTTP_PORT), IoTDeviceHTTPHandler)
    server.serve_forever()

