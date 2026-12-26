# -*- coding: utf-8 -*-
"""
Real-Packet Red Team Tool Console (:9092, bound on 127.0.0.1 by docker-compose).
Runs REAL Linux CLI pentest tools (curl, dig, nmap -sT/-sS, hping3, hydra, nc)
against the isolated Docker victim (172.31.99.10) OR a second peer machine on
private LAN / Radmin VPN (26.0.0.0/8 when RED_ALLOW_RADMIN_VPN=1) with shell=False.
"""

import ipaddress
import json
import os
import subprocess
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

TARGET_IP = "172.31.99.10"
PORT = 9092
DEFAULT_HTTP_PORT = 8088
DEFAULT_TELNET_PORT = 2323
_RADMIN_VPN_NET = ipaddress.ip_network("26.0.0.0/8")
LAST_RESULT = {}


def _parse_port(val, default: int) -> int:
    if val in (None, ""):
        return default
    if isinstance(val, bool):
        raise ValueError("Invalid port")
    p = int(str(val).strip())
    if not (1 <= p <= 65535):
        raise ValueError(f"Port out of range: {p}")
    return p


def validate_lab_target_ip(raw_ip: str) -> str:
    """Allow RFC1918 private LAN IPs (incl. 172.31.99.10) and optional Radmin 26.0.0.0/8 only."""
    text = (raw_ip or "").strip()
    if not text:
        raise ValueError("Target IP must not be empty")
    try:
        ip_obj = ipaddress.ip_address(text)
    except ValueError as exc:
        raise ValueError(f"Only IPv4 literal allowed (got {raw_ip!r})") from exc
    if ip_obj.version != 4:
        raise ValueError("Only IPv4 literal allowed")
    allow_radmin = os.environ.get("RED_ALLOW_RADMIN_VPN", "").strip().lower() in ("1", "true", "yes")
    in_radmin = allow_radmin and ip_obj in _RADMIN_VPN_NET
    if (
        ip_obj.is_loopback
        or ip_obj.is_unspecified
        or ip_obj.is_multicast
        or ip_obj.is_link_local
        or ip_obj.is_reserved
        or not (ip_obj.is_private or in_radmin)
    ):
        raise ValueError(f"Disallowed target IP outside private LAN / Radmin VPN: {raw_ip}")
    return str(ip_obj)


TOOL_ACTIONS = {
    "benign_http": {
        "title": "Benign HTTP (curl)",
        "group": "benign",
        "desc": "Gửi GET HTTP thật tới / (kiểm tra 200 OK, 403 hay timeout iptables DROP).",
        "preview": "curl -sS -i --max-time 3 http://{ip}:{hp}/",
    },
    "benign_dns": {
        "title": "Benign DNS (dig)",
        "group": "benign",
        "desc": "Truy vấn DNS UDP thật tới cổng 53 của mục tiêu.",
        "preview": "dig @{ip} -p 53 iot.local +short +time=2 +tries=1",
    },
    "nmap_connect": {
        "title": "Port Scan (nmap -sT)",
        "group": "attack",
        "desc": "Quét TCP Connect thật 10 cổng (chạy ổn định cả 1 máy Docker lẫn 2 máy LAN / Radmin VPN).",
        "preview": "nmap -sT -Pn -n --max-retries 1 -p 22,23,80,443,1883,2323,4444,6667,8088,8443 {ip}",
    },
    "nmap_syn_scan": {
        "title": "Port Scan (nmap -sS)",
        "group": "attack",
        "desc": "Quét SYN thô 10 cổng IoT và C&C (tối ưu trong mạng nội bộ Docker/Linux).",
        "preview": "nmap -sS -Pn -n --max-retries 1 -p 22,23,80,443,1883,2323,4444,6667,8088,8443 {ip}",
    },
    "hping3_syn_flood": {
        "title": "SYN Flood (hping3)",
        "group": "attack",
        "desc": "Bắn 40 gói TCP SYN thật tới cổng 80 bằng hping3 (giới hạn an toàn trong lab).",
        "preview": "hping3 -S -p 80 -c 40 -i u20000 {ip}",
    },
    "hydra_telnet_bf": {
        "title": "Telnet Brute-Force (hydra)",
        "group": "attack",
        "desc": "Thử đăng nhập Telnet thật bằng hydra với danh sách 6 mật khẩu lab.",
        "preview": "hydra -t 2 -w 3 -l root -P /lab/mini_pass.txt -s {tp} -V {ip} telnet",
    },
    "nc_cnc_beacon": {
        "title": "C&C Beacon (netcat)",
        "group": "attack",
        "desc": "Gửi phiên TCP thật kèm payload beacon tới 3 cổng luật L2 (4444, 6667, 8443).",
        "preview": "nc -w 2 {ip} 4444/6667/8443",
    },
}


def build_action_steps(action: str, target_ip: str, http_port: int = DEFAULT_HTTP_PORT, telnet_port: int = DEFAULT_TELNET_PORT):
    ip = validate_lab_target_ip(target_ip)
    hp = _parse_port(http_port, DEFAULT_HTTP_PORT)
    tp = _parse_port(telnet_port, DEFAULT_TELNET_PORT)
    if action == "benign_http":
        return [(["curl", "-sS", "-i", "--max-time", "3", f"http://{ip}:{hp}/"], None)]
    if action == "benign_dns":
        return [(["dig", f"@{ip}", "-p", "53", "iot.local", "+short", "+time=2", "+tries=1"], None)]
    if action == "nmap_connect":
        return [(["nmap", "-sT", "-Pn", "-n", "--max-retries", "1", "-p", "22,23,80,443,1883,2323,4444,6667,8088,8443", ip], None)]
    if action == "nmap_syn_scan":
        return [(["nmap", "-sS", "-Pn", "-n", "--max-retries", "1", "-p", "22,23,80,443,1883,2323,4444,6667,8088,8443", ip], None)]
    if action == "hping3_syn_flood":
        return [(["hping3", "-S", "-p", "80", "-c", "40", "-i", "u20000", ip], None)]
    if action == "hydra_telnet_bf":
        return [(["hydra", "-t", "2", "-w", "3", "-l", "root", "-P", "/lab/mini_pass.txt", "-s", str(tp), "-V", ip, "telnet"], None)]
    if action == "nc_cnc_beacon":
        return [
            (["nc", "-w", "2", ip, "4444"], "PING bot_01\n"),
            (["nc", "-w", "2", ip, "6667"], "NICK bot01\r\nUSER bot 0 * :bot\r\n"),
            (["nc", "-w", "2", ip, "8443"], "BEACON status=ready\n"),
        ]
    raise ValueError(f"Unknown action: {action}")


def run_tool_action(action: str, target_ip: str = TARGET_IP, http_port: int = DEFAULT_HTTP_PORT, telnet_port: int = DEFAULT_TELNET_PORT) -> dict:
    spec = TOOL_ACTIONS.get(action)
    if spec is None:
        return {"ok": False, "error": f"Unknown action: {action}"}
    try:
        ip = validate_lab_target_ip(target_ip)
        hp = _parse_port(http_port, DEFAULT_HTTP_PORT)
        tp = _parse_port(telnet_port, DEFAULT_TELNET_PORT)
        steps = build_action_steps(action, ip, hp, tp)
    except ValueError as exc:
        return {"ok": False, "error": str(exc)}

    t0 = time.monotonic()
    outputs = []
    rc_last = 0
    for argv, stdin_text in steps:
        cmd_str = " ".join(argv)
        try:
            proc = subprocess.run(argv, input=stdin_text, shell=False, timeout=20, capture_output=True, text=True)
            rc_last = proc.returncode
            body = (proc.stdout or "") + (("\n[stderr]\n" + proc.stderr) if proc.stderr else "")
            outputs.append(f"$ {cmd_str}\n[exit={proc.returncode}]\n{body.strip()}")
        except subprocess.TimeoutExpired as exc:
            rc_last = 124
            partial = (exc.stdout or "") if isinstance(exc.stdout, str) else ""
            outputs.append(f"$ {cmd_str}\n[exit=124 TIMEOUT (>20s — co the da bi iptables DROP)]\n{partial.strip()}")
    res_obj = {
        "ok": True,
        "action": action,
        "title": spec["title"],
        "target_ip": ip,
        "command": spec["preview"].format(ip=ip, hp=hp, tp=tp),
        "exit_code": rc_last,
        "duration_ms": round((time.monotonic() - t0) * 1000, 1),
        "output": "\n\n".join(outputs),
    }
    LAST_RESULT.clear()
    LAST_RESULT.update(res_obj)
    return res_obj


def _render_html() -> str:
    radmin_on = os.environ.get("RED_ALLOW_RADMIN_VPN", "").strip().lower() in ("1", "true", "yes")
    scope_txt = "LAN RFC1918 + Radmin 26.0.0.0/8" if radmin_on else "LAN RFC1918 only"
    cards = []
    for key, spec in TOOL_ACTIONS.items():
        cls = "btn-ok" if spec["group"] == "benign" else "btn-atk"
        pv = spec["preview"].format(ip=TARGET_IP, hp=DEFAULT_HTTP_PORT, tp=DEFAULT_TELNET_PORT)
        preview_template = spec["preview"]
        cards.append(
            f'<div class="card">'
            f'<h3>{spec["title"]}</h3>'
            f'<p>{spec["desc"]}</p>'
            f'<code class="command-preview" data-preview="{preview_template}">{pv}</code>'
            f'<button class="btn {cls}" onclick="runAction(\'{key}\', this)">Run {spec["title"]}</button>'
            f'</div>'
        )
    cards_html = "\n".join(cards)
    return f"""<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="utf-8">
<title>Real-Packet Red Team Console (:9092)</title>
<style>
  :root {{ --bg:#0b1120; --panel:#111827; --border:#243247; --text:#e2e8f0; --muted:#94a3b8; --ok:#0f766e; --atk:#b91c1c; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; font-family:ui-sans-serif,system-ui,-apple-system,Segoe UI,sans-serif; background:var(--bg); color:var(--text); padding:20px; }}
  header {{ display:flex; justify-content:space-between; align-items:center; border-bottom:1px solid var(--border); padding-bottom:14px; margin-bottom:14px; gap:12px; flex-wrap:wrap; }}
  h1 {{ margin:0; font-size:20px; }}
  .sub {{ margin:4px 0 0; color:var(--muted); font-size:13px; }}
  .badge {{ background:#1e293b; border:1px solid var(--border); padding:6px 10px; border-radius:6px; font-family:ui-monospace,monospace; font-size:12px; color:#38bdf8; }}
  .target-bar {{ display:flex; gap:10px; flex-wrap:wrap; align-items:end; background:var(--panel); border:1px solid var(--border); border-radius:8px; padding:12px; margin-bottom:16px; }}
  .field {{ display:flex; flex-direction:column; gap:4px; }}
  .field label {{ font-size:11px; color:var(--muted); text-transform:uppercase; letter-spacing:0.04em; }}
  .field input {{ background:#020617; color:var(--text); border:1px solid #334155; border-radius:6px; padding:7px 10px; font-family:ui-monospace,monospace; font-size:12.5px; }}
  .grid {{ display:grid; grid-template-columns:repeat(3,1fr); gap:12px; margin-bottom:16px; }}
  .card {{ background:var(--panel); border:1px solid var(--border); border-radius:8px; padding:14px; display:flex; flex-direction:column; justify-content:space-between; gap:8px; }}
  .card h3 {{ margin:0; font-size:15px; }}
  .card p {{ margin:0; font-size:12.5px; color:var(--muted); line-height:1.4; }}
  .card code {{ display:block; background:#020617; border:1px solid #1e293b; border-radius:4px; padding:6px 8px; font-size:11px; color:#93c5fd; word-break:break-all; }}
  .btn {{ border:0; border-radius:6px; padding:9px 12px; color:#fff; font-weight:600; cursor:pointer; font-size:12.5px; }}
  .btn-ok {{ background:var(--ok); }}
  .btn-atk {{ background:var(--atk); }}
  .btn:disabled {{ opacity:0.55; cursor:wait; }}
  .term-wrap {{ background:#020617; border:1px solid var(--border); border-radius:8px; padding:12px; }}
  .term-head {{ display:flex; justify-content:space-between; margin-bottom:8px; font-size:12px; color:var(--muted); font-family:ui-monospace,monospace; font-variant-numeric:tabular-nums; }}
  pre {{ margin:0; white-space:pre-wrap; word-break:break-word; font-family:ui-monospace,Consolas,monospace; font-size:12px; color:#e2e8f0; max-height:360px; overflow:auto; }}
  .note {{ margin-top:12px; font-size:12px; color:var(--muted); font-family:ui-monospace,monospace; line-height:1.5; }}
  @media (max-width:960px) {{ .grid {{ grid-template-columns:1fr; }} }}
</style>
</head>
<body>
<header>
  <div>
    <h1>Red Team — Real-Packet CLI Console</h1>
    <p class="sub">Chạy công cụ Linux thật (curl, dig, nmap -sT/-sS, hping3, hydra, nc) trong Docker lab hoặc sang Máy 1 qua LAN / Radmin VPN</p>
  </div>
  <span class="badge">PORT {PORT} | {scope_txt}</span>
</header>
<section class="target-bar">
  <div class="field" style="min-width:210px;">
    <label for="targetIp">Target IP (Docker / LAN / Radmin 26.x)</label>
    <input id="targetIp" value="{TARGET_IP}" placeholder="172.31.99.10 hoặc 26.x.x.x">
  </div>
  <div class="field" style="width:110px;">
    <label for="httpPort">HTTP Port</label>
    <input id="httpPort" type="number" value="{DEFAULT_HTTP_PORT}">
  </div>
  <div class="field" style="width:110px;">
    <label for="telnetPort">Telnet Port</label>
    <input id="telnetPort" type="number" value="{DEFAULT_TELNET_PORT}">
  </div>
</section>
<section class="grid">
{cards_html}
</section>
<section class="term-wrap">
  <div class="term-head"><span id="meta">Sẵn sàng — bấm nút để bắn gói tin thật.</span><span id="dur"></span></div>
  <pre id="out">Output thật từ stdout/stderr của công cụ sẽ hiển thị tại đây.</pre>
</section>
<div class="note">
  • 1 máy (Docker + Zeek 9.0.2 + iptables DROP): giữ Target IP = 172.31.99.10<br>
  • 2 máy (LAN / Radmin VPN): đổi Target IP sang IP Máy 1 (ví dụ 26.x.x.x) và ưu tiên nmap -sT / hydra / nc / curl.<br>
  • Chạy tay trong terminal: docker exec -it iot-real-red bash
</div>
<script>
function escapeHtml(s) {{
  return String(s).replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;");
}}
function updateCommandPreviews() {{
  const ip = document.getElementById("targetIp").value.trim() || "<target-ip>";
  const hp = document.getElementById("httpPort").value || "{DEFAULT_HTTP_PORT}";
  const tp = document.getElementById("telnetPort").value || "{DEFAULT_TELNET_PORT}";
  document.querySelectorAll(".command-preview").forEach((el) => {{
    el.textContent = el.dataset.preview
      .replaceAll("{{ip}}", ip)
      .replaceAll("{{hp}}", hp)
      .replaceAll("{{tp}}", tp);
  }});
}}
document.getElementById("targetIp").addEventListener("input", updateCommandPreviews);
document.getElementById("httpPort").addEventListener("input", updateCommandPreviews);
document.getElementById("telnetPort").addEventListener("input", updateCommandPreviews);
updateCommandPreviews();
async function runAction(action, btn) {{
  const all = document.querySelectorAll(".btn");
  all.forEach(b => b.disabled = true);
  const target_ip = document.getElementById("targetIp").value.trim();
  const http_port = Number(document.getElementById("httpPort").value || {DEFAULT_HTTP_PORT});
  const telnet_port = Number(document.getElementById("telnetPort").value || {DEFAULT_TELNET_PORT});
  document.getElementById("meta").textContent = "Đang chạy " + action + " -> " + target_ip + "...";
  document.getElementById("dur").textContent = "";
  try {{
    const res = await fetch("/api/run", {{
      method: "POST",
      headers: {{"Content-Type": "application/json"}},
      body: JSON.stringify({{action, target_ip, http_port, telnet_port}})
    }});
    const data = await res.json();
    if (!data.ok) {{
      document.getElementById("meta").textContent = "Lỗi: " + escapeHtml(data.error || "failed");
      document.getElementById("out").textContent = "";
    }} else {{
      document.getElementById("meta").textContent = data.title + " -> " + data.target_ip + " | exit=" + data.exit_code;
      document.getElementById("dur").textContent = data.duration_ms + " ms";
      document.getElementById("out").textContent = data.output || "(no output)";
    }}
  }} catch (err) {{
    document.getElementById("meta").textContent = "Lỗi kết nối";
    document.getElementById("out").textContent = String(err);
  }} finally {{
    all.forEach(b => b.disabled = false);
  }}
}}
async function loadLast() {{
  try {{
    const res = await fetch("/api/last");
    const data = await res.json();
    if (data && data.ok) {{
      document.getElementById("meta").textContent = data.title + " -> " + data.target_ip + " | exit=" + data.exit_code;
      document.getElementById("dur").textContent = data.duration_ms + " ms";
      document.getElementById("out").textContent = data.output || "(no output)";
    }}
  }} catch (e) {{}}
}}
loadLast();
</script>
</body>
</html>"""


class RedConsoleHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        return

    def _send_json(self, code: int, obj: dict):
        raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if self.path == "/api/actions":
            return self._send_json(200, {"target": TARGET_IP, "actions": list(TOOL_ACTIONS.keys())})
        if self.path == "/api/last":
            return self._send_json(200, LAST_RESULT or {"ok": False})
        raw = _render_html().encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_POST(self):
        if self.path != "/api/run":
            return self._send_json(404, {"ok": False, "error": "Not found"})
        length = int(self.headers.get("Content-Length", "0") or "0")
        if length > 4096:
            return self._send_json(413, {"ok": False, "error": "Payload too large"})
        try:
            body = json.loads(self.rfile.read(length).decode("utf-8"))
        except Exception:
            return self._send_json(400, {"ok": False, "error": "Invalid JSON"})
        result = run_tool_action(
            body.get("action", ""),
            target_ip=body.get("target_ip", TARGET_IP),
            http_port=body.get("http_port", DEFAULT_HTTP_PORT),
            telnet_port=body.get("telnet_port", DEFAULT_TELNET_PORT),
        )
        self._send_json(200 if result.get("ok") else 400, result)


if __name__ == "__main__":
    print(f"[*] Real-Packet Red Team Console listening on http://0.0.0.0:{PORT} (default target {TARGET_IP})")
    ThreadingHTTPServer(("0.0.0.0", PORT), RedConsoleHandler).serve_forever()
