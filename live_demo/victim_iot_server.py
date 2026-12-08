"""Shared SmartCam IoT Portal HTML renderer (live_demo victim helper).

Ponytail audit round 2, finding #1 (2026-12-08): the old Victim IoT server
(HTTP :8088 + Telnet :2323 + auto-telemetry) was DELETED from this module.
It leaked the AI verdict (prediction + confidence) in /api/user_action
responses, logged Telnet passwords in clear text, and its Telnet handler
never called inspect_flow. The Blue Team inline sensor
(blue_team/iot_network_sensor.py, IoTSensorNode) is now the only victim
implementation; it serves the same portal without leaking verdicts.

This module now only keeps render_iot_portal_html(), imported by the
Blue Team sensor. Do not re-add server code here.
"""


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


if __name__ == '__main__':
    raise SystemExit(
        'live_demo/victim_iot_server.py no longer runs a server '
        '(ponytail round-2 #1). Use blue_team/iot_network_sensor.py '
        '(IoTSensorNode) instead.'
    )
