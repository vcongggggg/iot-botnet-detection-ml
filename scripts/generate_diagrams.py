# -*- coding: utf-8 -*-
"""
Sinh 3 sơ đồ kiến trúc và quy trình chuyên nghiệp chuẩn học thuật (300 DPI)
bằng HTML/CSS + SVG kết xuất qua Headless Microsoft Edge (scale factor = 3):
1. report_assets/fig1_system_architecture.png  (Hình 1.1 & Slide 5)
2. report_assets/fig1_2_ml_pipeline_steps.png  (Hình 1.2 - Quy trình 6 bước ML 23s)
3. report_assets/fig3_5_live_defense_flow.png  (Hình 3.5 - Lưu đồ xử lý Live & Fail-Closed)
"""

import os
import shutil
import subprocess
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS_DIR = os.path.join(BASE_DIR, "report_assets")
SCRATCH_DIR = os.path.join(BASE_DIR, "scratch")


def _find_edge_binary() -> str:
    candidates = [
        shutil.which("msedge"),
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    ]
    for path in candidates:
        if path and os.path.isfile(path):
            return path
    raise FileNotFoundError("Microsoft Edge (msedge.exe) not found for headless SVG rendering.")


def _render_html_to_png(html_content: str, out_png: str, width: int, height: int) -> None:
    os.makedirs(ASSETS_DIR, exist_ok=True)
    os.makedirs(SCRATCH_DIR, exist_ok=True)
    edge = _find_edge_binary()

    base_name = os.path.splitext(os.path.basename(out_png))[0]
    tmp_html = os.path.join(SCRATCH_DIR, f"_tmp_{base_name}.html")
    tmp_profile = os.path.join(SCRATCH_DIR, f"_edge_prof_{base_name}")
    os.makedirs(tmp_profile, exist_ok=True)

    with open(tmp_html, "w", encoding="utf-8") as f:
        f.write(html_content)

    file_uri = "file:///" + tmp_html.replace("\\", "/")
    cmd = [
        edge,
        "--headless=new",
        "--disable-gpu",
        "--no-first-run",
        "--no-default-browser-check",
        "--hide-scrollbars",
        f"--user-data-dir={tmp_profile}",
        "--force-device-scale-factor=3",
        f"--window-size={width},{height}",
        f"--screenshot={out_png}",
        file_uri,
    ]
    try:
        subprocess.run(cmd, check=True, capture_output=True, text=True, timeout=45)
    finally:
        if os.path.exists(tmp_html):
            os.remove(tmp_html)
        shutil.rmtree(tmp_profile, ignore_errors=True)
        # Clean scratch/ if empty so git working tree stays clean
        try:
            if os.path.isdir(SCRATCH_DIR) and not os.listdir(SCRATCH_DIR):
                os.rmdir(SCRATCH_DIR)
        except OSError:
            pass


_COMMON_CSS = """
* { box-sizing: border-box; margin: 0; padding: 0; }
body {
  font-family: "Segoe UI", "Inter", Arial, sans-serif;
  background: #ffffff;
  color: #0f172a;
  overflow: hidden;
  -webkit-font-smoothing: antialiased;
}
.canvas {
  position: relative;
  background: #ffffff;
  overflow: hidden;
}
.title-bar {
  position: absolute;
  top: 18px;
  left: 32px;
  right: 32px;
  text-align: center;
}
.title-bar h1 {
  font-size: 21px;
  font-weight: 800;
  letter-spacing: 0.3px;
  color: #0f172a;
}
.title-bar p {
  margin-top: 4px;
  font-size: 13px;
  font-weight: 600;
  color: #475569;
}
.swimlane {
  position: absolute;
  background: #f8fafc;
  border: 1.5px solid #cbd5e1;
  border-radius: 16px;
}
.lane-label {
  position: absolute;
  top: 12px;
  left: 20px;
  font-size: 12px;
  font-weight: 800;
  letter-spacing: 0.6px;
  color: #334155;
  text-transform: uppercase;
}
.card {
  position: absolute;
  background: #ffffff;
  border-radius: 14px;
  box-shadow: 0 6px 18px rgba(15, 23, 42, 0.08);
  overflow: hidden;
  display: flex;
  flex-direction: column;
}
.card-head {
  padding: 10px 14px;
  display: flex;
  align-items: center;
  gap: 10px;
  border-bottom: 1.5px solid;
}
.badge {
  width: 26px;
  height: 26px;
  border-radius: 50%;
  color: #ffffff;
  font-size: 12.5px;
  font-weight: 800;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}
.head-title {
  font-size: 13.5px;
  font-weight: 800;
  line-height: 1.25;
}
.head-sub {
  font-size: 11.5px;
  font-weight: 700;
  opacity: 0.9;
}
.card-body {
  padding: 11px 14px;
  font-size: 12.2px;
  line-height: 1.48;
  color: #1e293b;
  flex: 1;
}
.card-body ul {
  list-style: none;
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.card-body li {
  position: relative;
  padding-left: 14px;
}
.card-body li::before {
  content: "•";
  position: absolute;
  left: 0;
  font-weight: 900;
  color: #475569;
}
.pill-tag {
  display: inline-block;
  padding: 2px 8px;
  border-radius: 999px;
  font-size: 11px;
  font-weight: 700;
}
.mini-stack {
  display: flex;
  flex-direction: column;
  gap: 7px;
}
.mini-row {
  display: flex;
  align-items: center;
  gap: 8px;
  background: #f1f5f9;
  border: 1px solid #cbd5e1;
  border-radius: 8px;
  padding: 5px 9px;
  font-size: 12px;
  font-weight: 600;
  color: #0f172a;
}
.mini-num {
  width: 20px;
  height: 20px;
  border-radius: 6px;
  background: #1d4ed8;
  color: #ffffff;
  font-size: 11px;
  font-weight: 800;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}
.mono {
  font-family: "Consolas", "Courier New", monospace;
  font-size: 11.5px;
  background: #f1f5f9;
  padding: 1px 5px;
  border-radius: 4px;
  font-weight: 700;
}
svg.overlay {
  position: absolute;
  top: 0;
  left: 0;
  pointer-events: none;
}
.edge-pill {
  position: absolute;
  background: #ffffff;
  border: 1.5px solid #cbd5e1;
  border-radius: 999px;
  padding: 2px 10px;
  font-size: 11px;
  font-weight: 800;
  color: #1e293b;
  box-shadow: 0 2px 6px rgba(15, 23, 42, 0.08);
  white-space: nowrap;
  transform: translate(-50%, -50%);
}
"""


def generate_fig1_architecture(out_path: str) -> None:
    w, h = 1400, 740
    html = f"""<!DOCTYPE html>
<html lang="vi">
<head><meta charset="utf-8"><style>{_COMMON_CSS}
.canvas {{ width: {w}px; height: {h}px; }}
</style></head>
<body>
<div class="canvas">
  <div class="title-bar">
    <h1>KIẾN TRÚC HỆ THỐNG AI IoT-NIDS &amp; MÔ HÌNH PHÒNG THỦ THỰC NGHIỆM 3 BÊN</h1>
    <p>Huấn luyện trên 23/23 kịch bản IoT-23 (3.178.692 luồng sạch) &bull; Phòng thủ lai 2 tầng thời gian thực (&lt; 0,2 ms C++ Booster)</p>
  </div>

  <!-- SWIMLANE 1 -->
  <div class="swimlane" style="left:32px; top:78px; width:1336px; height:326px;">
    <div class="lane-label">Tầng 1: Phòng thủ Thời gian thực 3 Bên (Live IPS Testbed)</div>
  </div>

  <!-- Card 1: Attacker -->
  <div class="card" style="left:48px; top:120px; width:326px; height:260px; border:2px solid #dc2626;">
    <div class="card-head" style="background:#fef2f2; border-color:#fecaca;">
      <span class="badge" style="background:#dc2626;">01</span>
      <div>
        <div class="head-title" style="color:#991b1b;">BÊN 1: RED TEAM ATTACKER</div>
        <div class="head-sub" style="color:#b91c1c;">Console :9090 &bull; Black-Box :9091</div>
      </div>
    </div>
    <div class="card-body">
      <ul>
        <li><b>Mirai Port Scan (S0):</b> Quét ngang 8 cổng mục tiêu (<span class="mono">23, 2323, 8080...</span>).</li>
        <li><b>Telnet Brute-Force:</b> Mở socket TCP thật dò mật khẩu cổng <span class="mono">:2323</span>.</li>
        <li><b>Torii C&amp;C Beaconing:</b> Phiên dài ẩn danh qua cổng <span class="mono">4444 / 6667 / 8443</span>.</li>
        <li><b>Hajime Flood &amp; Benign:</b> Phát bão SYN và lưu lượng SmartHome đối chứng.</li>
      </ul>
    </div>
  </div>

  <!-- Card 2: Guardian -->
  <div class="card" style="left:494px; top:112px; width:412px; height:276px; border:2.2px solid #1d4ed8;">
    <div class="card-head" style="background:#eff6ff; border-color:#bfdbfe;">
      <span class="badge" style="background:#1d4ed8;">02</span>
      <div>
        <div class="head-title" style="color:#1e3a8a;">BÊN 2: TRẠM GÁC AI NIDS GUARDIAN</div>
        <div class="head-sub" style="color:#1d4ed8;">Admin SOC Loopback :5000 &bull; Inline Inspection</div>
      </div>
    </div>
    <div class="card-body">
      <div class="mini-stack">
        <div class="mini-row"><span class="mini-num">1</span><span><b>Blacklist Gate:</b> Chuẩn hóa IP &amp; khóa trước mọi luồng vi phạm</span></div>
        <div class="mini-row"><span class="mini-num">2</span><span><b>L1 LightGBM Binary:</b> C++ Booster (<b>0,1819 ms</b>, F1 99,9954%)</span></div>
        <div class="mini-row"><span class="mini-num">3</span><span><b>Hybrid-L2:</b> Luật cổng C&amp;C + cửa sổ trượt (&ge; 5 cổng / 60s)</span></div>
        <div class="mini-row"><span class="mini-num">4</span><span><b>Multiclass 7 lớp:</b> Định danh PortScan, DDoS, <b>Okiru</b>, Torii (6/6)</span></div>
      </div>
    </div>
  </div>

  <!-- Card 3: Victim -->
  <div class="card" style="left:1026px; top:120px; width:326px; height:260px; border:2px solid #15803d;">
    <div class="card-head" style="background:#f0fdf4; border-color:#bbf7d0;">
      <span class="badge" style="background:#15803d;">03</span>
      <div>
        <div class="head-title" style="color:#14532d;">BÊN 3: CẢM BIẾN &amp; THIẾT BỊ IoT</div>
        <div class="head-sub" style="color:#15803d;">HTTP :8088 &bull; Telnet :2323 &bull; UDP :1230</div>
      </div>
    </div>
    <div class="card-body">
      <ul>
        <li><b>DUT-SmartCam-Pro-X1:</b> Mô phỏng Camera IoT &amp; cảm biến NTP/MQTT định kỳ.</li>
        <li><b>Inline TCP/UDP Sensor:</b> Tự đo đặc trưng luồng socket thật trước khi phục vụ.</li>
        <li><b>Thực thi chặn tức thì:</b> Trả <span class="mono">HTTP 403</span> và bắn <span class="mono">TCP RST</span> ngắt kết nối.</li>
        <li><b>Fail-Closed (Đóng an toàn):</b> Mất AI Guardian tự khóa trả <span class="mono">HTTP 503</span>.</li>
      </ul>
    </div>
  </div>

  <!-- SWIMLANE 2 -->
  <div class="swimlane" style="left:32px; top:456px; width:1336px; height:258px;">
    <div class="lane-label">Tầng 2: Nguồn Log, Huấn luyện &amp; Kiểm toán</div>
  </div>

  <!-- Card A: Zeek Bridge -->
  <div class="card" style="left:56px; top:498px; width:396px; height:196px; border:2px solid #d97706;">
    <div class="card-head" style="background:#fffbeb; border-color:#fde68a;">
      <span class="badge" style="background:#d97706;">A</span>
      <div>
        <div class="head-title" style="color:#92400e;">ZEEK LIVE BRIDGE (conn.log)</div>
        <div class="head-sub" style="color:#b45309;">Cầu nối dữ liệu mạng thật thời gian thực</div>
      </div>
    </div>
    <div class="card-body">
      <ul>
        <li>Đọc <span class="mono">tail -f</span> theo dòng từ <span class="mono">conn.log</span> (hỗ trợ xoay vòng log).</li>
        <li>Ánh xạ 23 trường Zeek về đúng 12 đặc trưng hành vi (<span class="mono">'-' &rarr; 0 / UNKNOWN</span>).</li>
        <li>Kiểm tra <span class="mono">ssrf_guard.py</span> trước khi đẩy tới <span class="mono">/api/inspect_flow</span>.</li>
      </ul>
    </div>
  </div>

  <!-- Card B: ML Pipeline -->
  <div class="card" style="left:502px; top:498px; width:396px; height:196px; border:2px solid #0f766e;">
    <div class="card-head" style="background:#f0fdfa; border-color:#99f6e4;">
      <span class="badge" style="background:#0f766e;">B</span>
      <div>
        <div class="head-title" style="color:#134e4a;">PIPELINE ML 23 KỊCH BẢN (OFFLINE)</div>
        <div class="head-sub" style="color:#0f766e;">Streaming &bull; Data Hygiene &bull; Anti-Leakage</div>
      </div>
    </div>
    <div class="card-body">
      <ul>
        <li><b>23/23 Kịch bản:</b> Trần 250k/file &rarr; Lọc <b>274.073</b> nhiễu &rarr; <b>3.178.692</b> luồng sạch.</li>
        <li><b>Điều chuẩn cổng 8088:</b> LightGBM <span class="mono">colsample=0,7, lambda=5,0</span> (<b>0/50</b> báo nhầm).</li>
        <li>Xuất 2 bundle <span class="mono">.joblib</span> (F1 <b>99,9954%</b>, FPR <b>0,14%</b>, Đa lớp 7 họ <b>98,59%</b>).</li>
      </ul>
    </div>
  </div>

  <!-- Card C: SOC & Audit -->
  <div class="card" style="left:948px; top:498px; width:396px; height:196px; border:2px solid #334155;">
    <div class="card-head" style="background:#f1f5f9; border-color:#cbd5e1;">
      <span class="badge" style="background:#334155;">C</span>
      <div>
        <div class="head-title" style="color:#0f172a;">ADMIN SOC &amp; KIỂM ĐỊNH KHOA HỌC</div>
        <div class="head-sub" style="color:#334155;">Bảo mật quản trị &bull; Kiểm chứng đa chiều</div>
      </div>
    </div>
    <div class="card-body">
      <ul>
        <li><b>Bảo mật SOC:</b> Header <span class="mono">X-SOC-Token (hmac)</span>, chống Stored XSS, giới hạn 10k IP.</li>
        <li><b>Kiểm định:</b> TreeSHAP, Ablation (<b>-0,32%</b>), <b>5-LOSO OOD</b>, 3 Honeypot (<b>99,23%</b> TNR).</li>
        <li><b>Tự động hóa:</b> <b>55/55 PyTest</b>, Demo 3 vòng (<b>28/28, 0/4 FP</b>) &amp; Verifier 7/7.</li>
      </ul>
    </div>
  </div>

  <!-- SVG ARROWS -->
  <svg class="overlay" viewBox="0 0 {w} {h}" width="{w}" height="{h}">
    <defs>
      <marker id="arrRed" markerWidth="9" markerHeight="9" refX="7" refY="4.5" orient="auto">
        <path d="M0,1 L8,4.5 L0,8 Z" fill="#dc2626"/>
      </marker>
      <marker id="arrGreen" markerWidth="9" markerHeight="9" refX="7" refY="4.5" orient="auto">
        <path d="M0,1 L8,4.5 L0,8 Z" fill="#15803d"/>
      </marker>
      <marker id="arrGreenRev" markerWidth="9" markerHeight="9" refX="2" refY="4.5" orient="auto">
        <path d="M8,1 L0,4.5 L8,8 Z" fill="#15803d"/>
      </marker>
      <marker id="arrAmber" markerWidth="9" markerHeight="9" refX="7" refY="4.5" orient="auto">
        <path d="M0,1 L8,4.5 L0,8 Z" fill="#d97706"/>
      </marker>
      <marker id="arrTeal" markerWidth="9" markerHeight="9" refX="7" refY="4.5" orient="auto">
        <path d="M0,1 L8,4.5 L0,8 Z" fill="#0f766e"/>
      </marker>
      <marker id="arrSlate" markerWidth="9" markerHeight="9" refX="7" refY="4.5" orient="auto">
        <path d="M0,1 L8,4.5 L0,8 Z" fill="#334155"/>
      </marker>
    </defs>

    <!-- Attacker -> Guardian -->
    <line x1="376" y1="250" x2="486" y2="250" stroke="#dc2626" stroke-width="3" marker-end="url(#arrRed)"/>

    <!-- Guardian <-> Victim -->
    <line x1="914" y1="250" x2="1018" y2="250" stroke="#15803d" stroke-width="3" marker-start="url(#arrGreenRev)" marker-end="url(#arrGreen)"/>

    <!-- Card A (Zeek) -> Guardian bottom-left (exits at x=395 right of lane-label) -->
    <polyline points="395,496 395,430 600,430 600,393" fill="none" stroke="#d97706" stroke-width="2.6" stroke-linejoin="round" marker-end="url(#arrAmber)"/>

    <!-- Card B (ML Pipeline) -> Guardian bottom-center -->
    <line x1="700" y1="496" x2="700" y2="393" stroke="#0f766e" stroke-width="2.8" marker-end="url(#arrTeal)"/>

    <!-- Card C (SOC Audit) -> Guardian bottom-right -->
    <polyline points="1146,496 1146,430 800,430 800,393" fill="none" stroke="#334155" stroke-width="2.6" stroke-linejoin="round" marker-end="url(#arrSlate)"/>
  </svg>

  <!-- Edge Labels -->
  <div class="edge-pill" style="left:434px; top:220px; color:#b91c1c; border-color:#fecaca;">TCP / HTTP</div>
  <div class="edge-pill" style="left:966px; top:220px; color:#15803d; border-color:#bbf7d0;">ALLOW / 403 / 503</div>
  <div class="edge-pill" style="left:488px; top:430px; color:#b45309; border-color:#fde68a;">Luồng Zeek thực</div>
  <div class="edge-pill" style="left:700px; top:430px; color:#0f766e; border-color:#99f6e4;">Nạp 2 Bundle .joblib</div>
  <div class="edge-pill" style="left:985px; top:430px; color:#334155; border-color:#cbd5e1;">Quản trị &amp; Audit CSV</div>
</div>
</body>
</html>
"""
    _render_html_to_png(html, out_path, w, h)


def generate_fig1_2_ml_pipeline(out_path: str) -> None:
    w, h = 1400, 710
    html = f"""<!DOCTYPE html>
<html lang="vi">
<head><meta charset="utf-8"><style>{_COMMON_CSS}
.canvas {{ width: {w}px; height: {h}px; }}
.kpi-chip {{
  display: inline-block;
  margin-top: 8px;
  padding: 4px 10px;
  border-radius: 8px;
  font-size: 11.5px;
  font-weight: 800;
}}
</style></head>
<body>
<div class="canvas">
  <div class="title-bar">
    <h1>QUY TRÌNH 6 BƯỚC XÂY DỰNG DỮ LIỆU 23 KỊCH BẢN, DATA HYGIENE &amp; HUẤN LUYỆN MÔ HÌNH ML</h1>
    <p>Chuẩn chống rò rỉ dữ liệu (Anti-Data Leakage) &bull; Từ ~325,31 triệu luồng thô Stratosphere IoT-23 tới 2 mô hình .joblib (0,1819 ms)</p>
  </div>

  <!-- Row 1 Band -->
  <div class="swimlane" style="left:36px; top:76px; width:1328px; height:282px; background:#f8fafc;">
    <div class="lane-label">Giai đoạn A: Thu thập Streaming 23/23 Kịch bản, Làm sạch Data Hygiene &amp; Chia tách Stratified</div>
  </div>

  <!-- Step 01 -->
  <div class="card" style="left:58px; top:112px; width:380px; height:228px; border:2px solid #0284c7;">
    <div class="card-head" style="background:#e0f2fe; border-color:#bae6fd;">
      <span class="badge" style="background:#0284c7;">01</span>
      <div>
        <div class="head-title" style="color:#075985;">Thu thập 23/23 Kịch bản (Streaming)</div>
        <div class="head-sub" style="color:#0369a1;">scripts/build_23scenarios_dataset.py</div>
      </div>
    </div>
    <div class="card-body">
      <ul>
        <li>Đọc streaming trực tiếp từ <span class="mono">.tar.gz</span> (20 Malware + 3 Honeypots sạch), không giải nén &gt;20 GB.</li>
        <li>Giữ 100% file nhỏ; lấy sải bước đều (trần <b>250.000</b> dòng/file lớn) để bảo toàn lớp hiếm.</li>
      </ul>
      <span class="kpi-chip" style="background:#e0f2fe; color:#0369a1;">Đầu ra: 3.452.765 luồng thô (23/23 capture)</span>
    </div>
  </div>

  <!-- Step 02 -->
  <div class="card" style="left:510px; top:112px; width:380px; height:228px; border:2px solid #d97706;">
    <div class="card-head" style="background:#fef3c7; border-color:#fde68a;">
      <span class="badge" style="background:#d97706;">02</span>
      <div>
        <div class="head-title" style="color:#92400e;">Làm sạch Data Hygiene</div>
        <div class="head-sub" style="color:#b45309;">Loại bỏ nhiễu xung đột nhãn</div>
      </div>
    </div>
    <div class="card-body">
      <ul>
        <li>Loại <b>274.073</b> luồng TCP cổng <span class="mono">23 S0</span> bị gán nhầm <span class="mono">Benign</span> tại <span class="mono">Capture-35-1 &amp; 43-1</span>.</li>
        <li>Giữ nguyên <span class="mono">Capture-33-1</span> (neo Benign cổng cao); lưu song song tập Test thô để đối chứng.</li>
      </ul>
      <span class="kpi-chip" style="background:#fef3c7; color:#92400e;">Đầu ra: 3.178.692 luồng sạch (tránh FPR 64,97%)</span>
    </div>
  </div>

  <!-- Step 03 -->
  <div class="card" style="left:962px; top:112px; width:380px; height:228px; border:2px solid #0f766e;">
    <div class="card-head" style="background:#ccfbf1; border-color:#99f6e4;">
      <span class="badge" style="background:#0f766e;">03</span>
      <div>
        <div class="head-title" style="color:#134e4a;">Chia Phân tầng Stratified 80/20</div>
        <div class="head-sub" style="color:#0f766e;">random_state = 42 &bull; Không lệch kịch bản</div>
      </div>
    </div>
    <div class="card-body">
      <ul>
        <li><b>Train 80% (<span class="mono">train_23s</span>):</b> <b>2.542.956</b> luồng (95,34% Mal / 4,66% Ben &rarr; lệch <b>20,5:1</b>).</li>
        <li><b>Clean Test 20% (<span class="mono">test_23s</span>):</b> <b>635.736</b> luồng (606.116 Mal / 29.620 Ben).</li>
      </ul>
      <span class="kpi-chip" style="background:#ccfbf1; color:#115e59;">Tỷ lệ tự nhiên 20,5:1 + 690.553 Raw Test</span>
    </div>
  </div>

  <!-- Row 2 Band -->
  <div class="swimlane" style="left:36px; top:418px; width:1328px; height:274px; background:#f8fafc;">
    <div class="lane-label" style="left:295px;">Giai đoạn B: Tiền xử lý Anti-Leakage, Huấn luyện Điều chuẩn &amp; Kiểm định Khoa học</div>
  </div>

  <!-- Step 04 -->
  <div class="card" style="left:58px; top:454px; width:380px; height:222px; border:2px solid #4338ca;">
    <div class="card-head" style="background:#e0e7ff; border-color:#c7d2fe;">
      <span class="badge" style="background:#4338ca;">04</span>
      <div>
        <div class="head-title" style="color:#312e81;">12 Đặc trưng &amp; Chống Rò rỉ</div>
        <div class="head-sub" style="color:#4338ca;">nids_encoders.py &bull; extract_features()</div>
      </div>
    </div>
    <div class="card-body">
      <ul>
        <li>Bỏ 11 cột IP/UID/rỗng; giữ 9 cột số + 3 cột phân loại (<span class="mono">proto, conn_state, history</span>).</li>
        <li><span class="mono">OrdinalEncoder(-1)</span> (<span class="mono">3 / 13 / 185</span>) &amp; <span class="mono">StandardScaler(9,)</span> <b>chỉ .fit() trên Train</b>.</li>
      </ul>
      <span class="kpi-chip" style="background:#e0e7ff; color:#312e81;">1 hàm dùng chung cho Train / Test / Live</span>
    </div>
  </div>

  <!-- Step 05 -->
  <div class="card" style="left:510px; top:454px; width:380px; height:222px; border:2px solid #1d4ed8;">
    <div class="card-head" style="background:#dbeafe; border-color:#bfdbfe;">
      <span class="badge" style="background:#1d4ed8;">05</span>
      <div>
        <div class="head-title" style="color:#1e3a8a;">Huấn luyện 5 ML &amp; Điều chuẩn</div>
        <div class="head-sub" style="color:#1d4ed8;">train_pipeline.py --dataset-mode 23s</div>
      </div>
    </div>
    <div class="card-body">
      <ul>
        <li><b>Binary LGBM (250 cây, colsample=0,7, &lambda;=5,0):</b> F1 <b>99,9954%</b>, FPR <b>0,14%</b>, <b>0/50</b> lỗi <span class="mono">:8088</span>.</li>
        <li><b>Xử lý lệch 20,5:1:</b> Giữ Natural + Threshold Tuning (2 lớp); <span class="mono">sample_weight</span> cho <b>7 lớp hành vi</b>.</li>
      </ul>
      <span class="kpi-chip" style="background:#dbeafe; color:#1e3a8a;">ROC 0,999998 &bull; PR 1,000000 &bull; 7-Class 98,59%</span>
    </div>
  </div>

  <!-- Step 06 -->
  <div class="card" style="left:962px; top:454px; width:380px; height:222px; border:2px solid #15803d;">
    <div class="card-head" style="background:#dcfce7; border-color:#bbf7d0;">
      <span class="badge" style="background:#15803d;">06</span>
      <div>
        <div class="head-title" style="color:#14532d;">Kiểm định Đa chiều &amp; Đóng gói</div>
        <div class="head-sub" style="color:#15803d;">2 Bundle .joblib &bull; C++ Booster 0,1819 ms</div>
      </div>
    </div>
    <div class="card-body">
      <ul>
        <li><b>Khoa học:</b> TreeSHAP, Ablation (bỏ cả 2 cổng F1 chỉ giảm <b>-0,32%</b>), <b>5-LOSO OOD</b>.</li>
        <li><b>Đối kiểm chéo:</b> 3 Honeypot sạch (<b>99,23%</b> TNR) &amp; <b>0/50</b> lỗi cổng <span class="mono">:8088</span>.</li>
      </ul>
      <span class="kpi-chip" style="background:#dcfce7; color:#14532d;">Sẵn sàng nạp vào Guardian (:5000)</span>
    </div>
  </div>

  <svg class="overlay" viewBox="0 0 {w} {h}" width="{w}" height="{h}">
    <defs>
      <marker id="arrDark" markerWidth="9" markerHeight="9" refX="7" refY="4.5" orient="auto">
        <path d="M0,1 L8,4.5 L0,8 Z" fill="#334155"/>
      </marker>
      <marker id="arrBlue" markerWidth="9" markerHeight="9" refX="7" refY="4.5" orient="auto">
        <path d="M0,1 L8,4.5 L0,8 Z" fill="#1d4ed8"/>
      </marker>
    </defs>

    <!-- 01 -> 02 -->
    <line x1="440" y1="226" x2="503" y2="226" stroke="#334155" stroke-width="2.8" marker-end="url(#arrDark)"/>
    <!-- 02 -> 03 -->
    <line x1="892" y1="226" x2="955" y2="226" stroke="#334155" stroke-width="2.8" marker-end="url(#arrDark)"/>
    <!-- 03 -> 04 clean S-turn in y=388 gap between swimlanes -->
    <polyline points="1152,342 1152,388 248,388 248,447" fill="none" stroke="#1d4ed8" stroke-width="2.8" stroke-linejoin="round" marker-end="url(#arrBlue)"/>
    <!-- 04 -> 05 -->
    <line x1="440" y1="565" x2="503" y2="565" stroke="#334155" stroke-width="2.8" marker-end="url(#arrDark)"/>
    <!-- 05 -> 06 -->
    <line x1="892" y1="565" x2="955" y2="565" stroke="#334155" stroke-width="2.8" marker-end="url(#arrDark)"/>
  </svg>

  <div class="edge-pill" style="left:700px; top:388px; color:#1d4ed8; border-color:#93c5fd;">Chỉ tập Train (2.542.956 dòng) đi qua .fit() &mdash; Tập Test đứng ngoài hoàn toàn</div>
</div>
</body>
</html>
"""
    _render_html_to_png(html, out_path, w, h)


def generate_fig3_5_live_flow(out_path: str) -> None:
    w, h = 1400, 680
    html = f"""<!DOCTYPE html>
<html lang="vi">
<head><meta charset="utf-8"><style>{_COMMON_CSS}
.canvas {{ width: {w}px; height: {h}px; }}
.g-step {{
  position: relative;
  background: #ffffff;
  border: 1.5px solid #cbd5e1;
  border-radius: 10px;
  padding: 9px 12px;
  box-shadow: 0 2px 6px rgba(15, 23, 42, 0.05);
}}
.g-step-title {{
  font-size: 12.8px;
  font-weight: 800;
  color: #1e3a8a;
  display: flex;
  align-items: center;
  gap: 8px;
}}
.g-step-desc {{
  margin-top: 3px;
  font-size: 11.7px;
  color: #334155;
  line-height: 1.38;
}}
</style></head>
<body>
<div class="canvas">
  <div class="title-bar">
    <h1>LƯU ĐỒ XỬ LÝ LUỒNG MẠNG THỜI GIAN THỰC &amp; CƠ CHẾ ĐÓNG AN TOÀN FAIL-CLOSED</h1>
    <p>Kiểm soát truy cập Inline giữa Cảm biến IoT (:8088 / :2323) và Trạm gác AI NIDS Guardian (:5000)</p>
  </div>

  <!-- Node 1: Incoming Request at Sensor -->
  <div class="card" style="left:36px; top:206px; width:235px; height:215px; border:2px solid #0284c7;">
    <div class="card-head" style="background:#e0f2fe; border-color:#bae6fd;">
      <span class="badge" style="background:#0284c7;">1</span>
      <div>
        <div class="head-title" style="color:#075985;">YÊU CẦU TỚI SENSOR</div>
        <div class="head-sub" style="color:#0369a1;">HTTP :8088 &bull; Telnet :2323</div>
      </div>
    </div>
    <div class="card-body">
      <ul>
        <li>Nhận kết nối socket TCP/UDP thật (Red Team / User IoT).</li>
        <li>Trích <span class="mono">src_ip</span>, cổng, bytes, packets, flags &rarr; <span class="mono">POST /api/inspect_flow</span>.</li>
      </ul>
    </div>
  </div>

  <!-- Node 2: Guardian Reachability Check -->
  <div class="card" style="left:316px; top:242px; width:195px; height:142px; border:2px solid #475569;">
    <div class="card-head" style="background:#f1f5f9; border-color:#cbd5e1;">
      <span class="badge" style="background:#475569;">?</span>
      <div>
        <div class="head-title" style="color:#0f172a;">KIỂM TRA GUARDIAN</div>
        <div class="head-sub" style="color:#475569;">127.0.0.1:5000</div>
      </div>
    </div>
    <div class="card-body" style="display:flex; align-items:center; font-weight:700; color:#1e293b;">
      Trạm gác AI có phản hồi bình thường trong timeout không?
    </div>
  </div>

  <!-- Branch UP: Fail-Closed 503 -->
  <div class="card" style="left:286px; top:82px; width:256px; height:104px; border:2px solid #ea580c;">
    <div class="card-head" style="background:#ffedd5; border-color:#fed7aa; padding:7px 12px;">
      <span class="badge" style="background:#ea580c; width:22px; height:22px; font-size:11px;">!</span>
      <div>
        <div class="head-title" style="color:#9a3412; font-size:12.8px;">FAIL-CLOSED (NGẮT AN TOÀN)</div>
      </div>
    </div>
    <div class="card-body" style="padding:8px 12px; font-size:11.8px;">
      Không thay đổi trạng thái thiết bị IoT &rarr; Trả ngay <span class="mono">HTTP 503 DEGRADED_ALERT</span>.
    </div>
  </div>

  <!-- Node 3: Guardian 4-Step Pipeline Container -->
  <div class="swimlane" style="left:574px; top:82px; width:456px; height:492px; background:#eff6ff; border:2px solid #1d4ed8;">
    <div class="lane-label" style="color:#1e3a8a;">PIPELINE KIỂM TRA 4 BƯỚC TRONG AI GUARDIAN (:5000)</div>
  </div>

  <!-- 4 explicitly positioned steps inside Guardian (left:592, w:420, h:86, gap:28) -->
  <div class="g-step" style="position:absolute; left:592px; top:124px; width:420px; height:86px;">
    <div class="g-step-title"><span class="mini-num">1</span>Kiểm tra Blacklist Gate trước ML (Zero-Bypass)</div>
    <div class="g-step-desc">Chuẩn hóa IP (<span class="mono">::ffff:</span>, hex, int) qua <span class="mono">_normalize_src_ip()</span>. IP đã khóa bị chặn ngay, kể cả gửi gói Benign giả danh.</div>
  </div>

  <div class="g-step" style="position:absolute; left:592px; top:238px; width:420px; height:86px;">
    <div class="g-step-title"><span class="mini-num">2</span>L1 LightGBM Binary (C++ Booster: 0,1819 ms)</div>
    <div class="g-step-desc">Mã hóa <span class="mono">encoder_maps</span> O(1), dự đoán <span class="mono">np.float32</span> (<span class="mono">num_threads=1</span>). Nếu <span class="mono">P(mal) &ge; 0,50</span> &rarr; Bắt độc hại (<b>23/28 ML</b>).</div>
  </div>

  <div class="g-step" style="position:absolute; left:592px; top:352px; width:420px; height:86px;">
    <div class="g-step-title"><span class="mini-num">3</span>Tầng luật bổ trợ Hybrid-L2 (Bọc Zero-Day)</div>
    <div class="g-step-desc">Bắt cổng C&amp;C nhạy cảm (<span class="mono">4444, 6667, 8443</span>) &amp; cửa sổ trượt <b>&ge; 5 cổng khác nhau / 60s</b> &rarr; Nâng lên <b>28/28 (100%)</b>.</div>
  </div>

  <div class="g-step" style="position:absolute; left:592px; top:466px; width:420px; height:86px;">
    <div class="g-step-title"><span class="mini-num">4</span>Multiclass 7 lớp &amp; Nhật ký SOC Dashboard</div>
    <div class="g-step-desc">Phân loại chi tiết (<span class="mono">PortScan, DDoS, Okiru, BruteForce, Torii</span>), cập nhật EMA (<b>0,23–0,26 ms</b>) &amp; lọc XSS.</div>
  </div>

  <!-- Outcome Green: ALLOW -->
  <div class="card" style="left:1116px; top:112px; width:248px; height:206px; border:2px solid #15803d;">
    <div class="card-head" style="background:#dcfce7; border-color:#bbf7d0;">
      <span class="badge" style="background:#15803d;">&check;</span>
      <div>
        <div class="head-title" style="color:#14532d;">BENIGN &rarr; ALLOW</div>
        <div class="head-sub" style="color:#15803d;">Lưu lượng IoT hợp lệ</div>
      </div>
    </div>
    <div class="card-body">
      <ul>
        <li>Cổng dịch vụ hợp lệ (<span class="mono">8088, 443, 53, 123</span>).</li>
        <li>Trả <span class="mono">HTTP 200 OK</span>, cập nhật trạng thái SmartCam.</li>
        <li><b>Kết quả đo:</b> <b>0 / 4 (0,0% FP)</b> và <b>0 / 50</b> lỗi cổng <span class="mono">8088</span>.</li>
      </ul>
    </div>
  </div>

  <!-- Outcome Red: BLOCK -->
  <div class="card" style="left:1116px; top:364px; width:248px; height:228px; border:2px solid #dc2626;">
    <div class="card-head" style="background:#fee2e2; border-color:#fecaca;">
      <span class="badge" style="background:#dc2626;">&times;</span>
      <div>
        <div class="head-title" style="color:#991b1b;">MALICIOUS &rarr; BLOCK</div>
        <div class="head-sub" style="color:#dc2626;">Tự động khóa IP (IPS)</div>
      </div>
    </div>
    <div class="card-body">
      <ul>
        <li>Ghi IP vào Blacklist (tối đa 10.000 IP) khi bật Auto-Block.</li>
        <li>Sensor trả <span class="mono">HTTP 403</span> hoặc bắn <span class="mono">TCP RST</span> cắt kết nối tức thì.</li>
        <li><b>Kết quả đo:</b> Chặn <b>27/28</b> (ML+BL) &rarr; <b>28/28 (100%)</b> với Hybrid-L2.</li>
      </ul>
    </div>
  </div>

  <!-- KPI Footer Card on Bottom-Left -->
  <div class="card" style="left:36px; top:458px; width:475px; height:134px; border:1.5px solid #cbd5e1; background:#f8fafc;">
    <div class="card-body" style="padding:12px 16px;">
      <div style="font-size:12.5px; font-weight:800; color:#0f172a; margin-bottom:7px;">CHỈ SỐ ĐO LƯỜNG THỰC TẾ TRÊN DEMO 3 BÊN (3 VÒNG RESET SẠCH)</div>
      <div style="display:grid; grid-template-columns:0.92fr 1.08fr; gap:6px 12px; font-size:11.8px; color:#1e293b;">
        <div>&bull; <b>ML Trực tiếp:</b> 23/28 (82,14%)</div>
        <div>&bull; <b>AI Guardian EMA:</b> 0,23–0,26 ms</div>
        <div>&bull; <b>ML + Blacklist:</b> 27/28 (96,4%)</div>
        <div>&bull; <b>HTTP E2E:</b> Mean 5,97 / P95 16,25 ms</div>
        <div>&bull; <b>Hybrid-L2:</b> <b>28/28 (100,0%)</b></div>
        <div>&bull; <b>Báo động giả Benign:</b> <b>0/4 (0,0% FP)</b></div>
      </div>
    </div>
  </div>

  <!-- Footer protection note -->
  <div style="position:absolute; left:36px; right:36px; bottom:18px; text-align:center; font-size:12px; font-weight:700; color:#475569;">
    6 lớp gia cố an toàn: Cô lập Loopback :5000 &bull; X-SOC-Token (hmac) &bull; Chống Stored XSS &bull; SSRF Guard &bull; Giới hạn 64 Thread / 10k IP &bull; Fail-Closed 503
  </div>

  <!-- SVG ARROWS -->
  <svg class="overlay" viewBox="0 0 {w} {h}" width="{w}" height="{h}">
    <defs>
      <marker id="aBlue" markerWidth="9" markerHeight="9" refX="7" refY="4.5" orient="auto">
        <path d="M0,1 L8,4.5 L0,8 Z" fill="#1d4ed8"/>
      </marker>
      <marker id="aOrange" markerWidth="9" markerHeight="9" refX="7" refY="4.5" orient="auto">
        <path d="M0,1 L8,4.5 L0,8 Z" fill="#ea580c"/>
      </marker>
      <marker id="aGreen" markerWidth="9" markerHeight="9" refX="7" refY="4.5" orient="auto">
        <path d="M0,1 L8,4.5 L0,8 Z" fill="#15803d"/>
      </marker>
      <marker id="aRed" markerWidth="9" markerHeight="9" refX="7" refY="4.5" orient="auto">
        <path d="M0,1 L8,4.5 L0,8 Z" fill="#dc2626"/>
      </marker>
    </defs>

    <!-- Node 1 -> Node 2 -->
    <line x1="273" y1="313" x2="310" y2="313" stroke="#1d4ed8" stroke-width="2.8" marker-end="url(#aBlue)"/>
    <!-- Node 2 -> Fail-Closed (UP) -->
    <line x1="414" y1="240" x2="414" y2="192" stroke="#ea580c" stroke-width="2.8" marker-end="url(#aOrange)"/>
    <!-- Node 2 -> Guardian Container (RIGHT) -->
    <line x1="513" y1="313" x2="567" y2="313" stroke="#1d4ed8" stroke-width="2.8" marker-end="url(#aBlue)"/>

    <!-- Internal arrows inside Guardian container (28px gaps: 210..238, 324..352, 438..466) -->
    <line x1="802" y1="212" x2="802" y2="233" stroke="#1d4ed8" stroke-width="2.2" marker-end="url(#aBlue)"/>
    <line x1="802" y1="326" x2="802" y2="347" stroke="#1d4ed8" stroke-width="2.2" marker-end="url(#aBlue)"/>
    <line x1="802" y1="440" x2="802" y2="461" stroke="#1d4ed8" stroke-width="2.2" marker-end="url(#aBlue)"/>

    <!-- Guardian Container -> ALLOW (Green) -->
    <polyline points="1032,215 1109,215" fill="none" stroke="#15803d" stroke-width="3" marker-end="url(#aGreen)"/>
    <!-- Guardian Container -> BLOCK (Red) -->
    <polyline points="1032,478 1109,478" fill="none" stroke="#dc2626" stroke-width="3" marker-end="url(#aRed)"/>
  </svg>

  <div class="edge-pill" style="left:414px; top:216px; color:#c2410c; border-color:#fed7aa;">Offline / Lỗi</div>
  <div class="edge-pill" style="left:542px; top:288px; color:#1d4ed8; border-color:#bfdbfe;">Online</div>
  <div class="edge-pill" style="left:1073px; top:190px; color:#15803d; border-color:#bbf7d0;">Sạch</div>
  <div class="edge-pill" style="left:1073px; top:452px; color:#dc2626; border-color:#fecaca;">Độc hại</div>
</div>
</body>
</html>
"""
    _render_html_to_png(html, out_path, w, h)


def main():
    p1 = os.path.join(ASSETS_DIR, "fig1_system_architecture.png")
    p2 = os.path.join(ASSETS_DIR, "fig1_2_ml_pipeline_steps.png")
    p3 = os.path.join(ASSETS_DIR, "fig3_5_live_defense_flow.png")
    generate_fig1_architecture(p1)
    print(f"[+] Đã xuất {p1}")
    generate_fig1_2_ml_pipeline(p2)
    print(f"[+] Đã xuất {p2}")
    generate_fig3_5_live_flow(p3)
    print(f"[+] Đã xuất {p3}")


if __name__ == "__main__":
    main()
