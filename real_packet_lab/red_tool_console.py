# -*- coding: utf-8 -*-
"""
Real-Packet Red Team Tool Console (:9092, bound on 127.0.0.1 by docker-compose).
Runs REAL Linux CLI pentest tools (curl, dig, nmap, hping3, hydra, nc) strictly
against the isolated Docker victim (172.31.99.10) with shell=False.
"""

import json
import subprocess
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

TARGET_IP = "172.31.99.10"
PORT = 9092

# Each action maps to a list of (argv, stdin_text_or_None) steps; zero shell interpolation.
TOOL_ACTIONS = {
    "benign_http": {
        "title": "Benign HTTP (curl)",
        "group": "benign",
        "desc": "Gửi GET HTTP thật tới /api/sensors trên cổng 80 (kiểm tra ALLOW hay bị iptables DROP).",
        "preview": f"curl -sS -i --max-time 3 http://{TARGET_IP}:80/api/sensors",
        "steps": [
            (["curl", "-sS", "-i", "--max-time", "3", f"http://{TARGET_IP}:80/api/sensors"], None),
        ],
    },
    "benign_dns": {
        "title": "Benign DNS (dig)",
        "group": "benign",
        "desc": "Truy vấn DNS UDP thật tới cổng 53 của máy nạn nhân.",
        "preview": f"dig @{TARGET_IP} -p 53 iot.local +short +time=2 +tries=1",
        "steps": [
            (["dig", f"@{TARGET_IP}", "-p", "53", "iot.local", "+short", "+time=2", "+tries=1"], None),
        ],
    },
    "nmap_syn_scan": {
        "title": "Port Scan (nmap -sS)",
        "group": "attack",
        "desc": "Quét SYN thật 10 cổng IoT và C&C bằng nmap.",
        "preview": f"nmap -sS -Pn -n --max-retries 1 -p 22,23,80,443,1883,2323,4444,6667,8088,8443 {TARGET_IP}",
        "steps": [
            (["nmap", "-sS", "-Pn", "-n", "--max-retries", "1", "-p", "22,23,80,443,1883,2323,4444,6667,8088,8443", TARGET_IP], None),
        ],
    },
    "hping3_syn_flood": {
        "title": "SYN Flood (hping3)",
        "group": "attack",
        "desc": "Bắn 40 gói TCP SYN thật tới cổng 80 bằng hping3 (giới hạn an toàn trong lab).",
        "preview": f"hping3 -S -p 80 -c 40 -i u20000 {TARGET_IP}",
        "steps": [
            (["hping3", "-S", "-p", "80", "-c", "40", "-i", "u20000", TARGET_IP], None),
        ],
    },
    "hydra_telnet_bf": {
        "title": "Telnet Brute-Force (hydra)",
        "group": "attack",
        "desc": "Thử đăng nhập Telnet thật bằng hydra với danh sách 6 mật khẩu lab.",
        "preview": f"hydra -t 2 -w 3 -l root -P /lab/mini_pass.txt -s 2323 -V {TARGET_IP} telnet",
        "steps": [
            (["hydra", "-t", "2", "-w", "3", "-l", "root", "-P", "/lab/mini_pass.txt", "-s", "2323", "-V", TARGET_IP, "telnet"], None),
        ],
    },
    "nc_cnc_beacon": {
        "title": "C&C Beacon (netcat)",
        "group": "attack",
        "desc": "Gửi phiên TCP thật kèm payload beacon tới 3 cổng luật L2 (4444, 6667, 8443).",
        "preview": f"nc -w 2 {TARGET_IP} 4444/6667/8443",
        "steps": [
            (["nc", "-w", "2", TARGET_IP, "4444"], "PING bot_01\n"),
            (["nc", "-w", "2", TARGET_IP, "6667"], "NICK bot01\r\nUSER bot 0 * :bot\r\n"),
            (["nc", "-w", "2", TARGET_IP, "8443"], "BEACON status=ready\n"),
        ],
    },
}


def run_tool_action(action: str) -> dict:
    spec = TOOL_ACTIONS.get(action)
    if spec is None:
        return {"ok": False, "error": f"Unknown action: {action}"}
    t0 = time.monotonic()
    outputs = []
    rc_last = 0
    for argv, stdin_text in spec["steps"]:
        # Guardrail: target must always remain locked to isolated Docker victim.
        assert all(TARGET_IP in a or not a.startswith("172.") for a in argv), "Blocked non-lab IP"
        cmd_str = " ".join(argv)
        try:
            proc = subprocess.run(
                argv,
                input=stdin_text,
                shell=False,
                timeout=20,
                capture_output=True,
                text=True,
            )
            rc_last = proc.returncode
            body = (proc.stdout or "") + (("\n[stderr]\n" + proc.stderr) if proc.stderr else "")
            outputs.append(f"$ {cmd_str}\n[exit={proc.returncode}]\n{body.strip()}")
        except subprocess.TimeoutExpired as exc:
            rc_last = 124
            partial = (exc.stdout or "") if isinstance(exc.stdout, str) else ""
            outputs.append(f"$ {cmd_str}\n[exit=124 TIMEOUT (>20s — co the da bi iptables DROP)]\n{partial.strip()}")
    return {
        "ok": True,
        "action": action,
        "title": spec["title"],
        "command": spec["preview"],
        "exit_code": rc_last,
        "duration_ms": round((time.monotonic() - t0) * 1000, 1),
        "output": "\n\n".join(outputs),
    }


def _render_html() -> str:
    cards = []
    for key, spec in TOOL_ACTIONS.items():
        cls = "btn-ok" if spec["group"] == "benign" else "btn-atk"
        cards.append(
            f'<div class="card">'
            f'<h3>{spec["title"]}</h3>'
            f'<p>{spec["desc"]}</p>'
            f'<code>{spec["preview"]}</code>'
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
  header {{ display:flex; justify-content:space-between; align-items:center; border-bottom:1px solid var(--border); padding-bottom:14px; margin-bottom:18px; }}
  h1 {{ margin:0; font-size:20px; }}
  .sub {{ margin:4px 0 0; color:var(--muted); font-size:13px; }}
  .badge {{ background:#1e293b; border:1px solid var(--border); padding:6px 10px; border-radius:6px; font-family:ui-monospace,monospace; font-size:12px; color:#38bdf8; }}
  .grid {{ display:grid; grid-template-columns:repeat(3,1fr); gap:12px; margin-bottom:18px; }}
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
  .note {{ margin-top:12px; font-size:12px; color:var(--muted); font-family:ui-monospace,monospace; }}
  @media (max-width:960px) {{ .grid {{ grid-template-columns:1fr; }} }}
</style>
</head>
<body>
<header>
  <div>
    <h1>Red Team — Real-Packet CLI Console</h1>
    <p class="sub">Chạy công cụ Linux thật (curl, dig, nmap, hping3, hydra, nc) qua mạng Docker cô lập tới Zeek 9.0.2 &amp; Guardian SOC (:5000)</p>
  </div>
  <span class="badge">TARGET {TARGET_IP} | PORT {PORT}</span>
</header>
<section class="grid">
{cards_html}
</section>
<section class="term-wrap">
  <div class="term-head"><span id="meta">Sẵn sàng — bấm nút để bắn gói tin thật.</span><span id="dur"></span></div>
  <pre id="out">Output thật từ stdout/stderr của công cụ sẽ hiển thị tại đây.</pre>
</section>
<div class="note">Chạy tay trong terminal: docker exec -it iot-real-red bash</div>
<script>
function escapeHtml(s) {{
  return String(s).replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;");
}}
async function runAction(action, btn) {{
  const all = document.querySelectorAll(".btn");
  all.forEach(b => b.disabled = true);
  document.getElementById("meta").textContent = "Đang chạy " + action + "...";
  document.getElementById("dur").textContent = "";
  try {{
    const res = await fetch("/api/run", {{
      method: "POST",
      headers: {{"Content-Type": "application/json"}},
      body: JSON.stringify({{action}})
    }});
    const data = await res.json();
    if (!data.ok) {{
      document.getElementById("meta").textContent = "Lỗi: " + escapeHtml(data.error || "failed");
      document.getElementById("out").textContent = "";
    }} else {{
      document.getElementById("meta").textContent = data.title + " | exit=" + data.exit_code;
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
        action = body.get("action", "")
        result = run_tool_action(action)
        self._send_json(200 if result.get("ok") else 400, result)


if __name__ == "__main__":
    print(f"[*] Real-Packet Red Team Console listening on http://0.0.0.0:{PORT} -> target {TARGET_IP}")
    ThreadingHTTPServer(("0.0.0.0", PORT), RedConsoleHandler).serve_forever()
