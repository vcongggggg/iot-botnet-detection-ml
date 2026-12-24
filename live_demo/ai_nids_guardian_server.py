"""
BÊN 2 (TRẠM GÁC AI NIDS - ADMIN SOC DASHBOARD): HỆ THỐNG PHÁT HIỆN VÀ PHÂN LOẠI MÃ ĐỘC BOTNET IoT
Phục vụ Chương 3 (Mục 3.2.1 - Chức năng Người Quản Trị Admin):
- Nạp trực tiếp mô hình Machine Learning LightGBM (iot_nids_bundle.joblib) đã huấn luyện trên 4.55 triệu dòng IoT-23.
- Phân tích từng luồng mạng theo thời gian thực (Real-time Flow Inspection).
- Phân loại chi tiết hành vi Botnet (Mirai Port Scan, Telnet Brute-Force, C&C mô phỏng, SYN Flood mô phỏng).
- Cung cấp Giao diện Quản trị viên (Admin SOC Dashboard) tại cổng 5000 với cơ chế IPS tự động khóa IP kẻ tấn công.
- Hỗ trợ phòng thủ Hybrid 2 tầng (ML-Only vs Hybrid-L2) có báo cáo đối sánh riêng biệt.
- Bảo mật xác thực lớp học X-SOC-Token cho các endpoint quản trị /api/admin/*.
"""

import os
import re
import sys
import csv
import io
import math
import time
import json
import hmac
import ipaddress
from functools import lru_cache
import argparse
import joblib
import threading
import numpy as np
from datetime import datetime
from urllib.parse import urlparse
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

import warnings
warnings.filterwarnings("ignore")

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)
import nids_encoders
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


BUNDLE_PATH = os.path.join(BASE_DIR, "iot_nids_bundle.joblib")
GUARDIAN_PORT = _parse_port(os.environ.get("GUARDIAN_PORT", 5000))
GUARDIAN_HOST = os.environ.get("GUARDIAN_HOST", "127.0.0.1")

# Quản trị Token xác thực lớp học X-SOC-Token (Bắt buộc set env, không hardcode fallback)
SOC_ADMIN_TOKEN = os.environ.get("SOC_ADMIN_TOKEN", "").strip()
if not SOC_ADMIN_TOKEN:
    raise RuntimeError(
        "SOC_ADMIN_TOKEN environment variable is required and must not be unset or empty."
    )
print(f"[+] X-SOC-Token đã được cấu hình qua biến môi trường SOC_ADMIN_TOKEN (length={len(SOC_ADMIN_TOKEN)})")

print(f"[*] Đang nạp mô hình AI NIDS từ: {BUNDLE_PATH} ...")
bundle = joblib.load(BUNDLE_PATH)
model = bundle["model"]
booster = model.booster_
encoders = bundle["encoders"]
features = bundle["features"]
numeric_cols = bundle["numeric_cols"]
categorical_cols = bundle["categorical_cols"]

# Tạo bảng ánh xạ nhanh cho Categorical Encoders để suy luận < 0.5ms
encoder_maps = {}
for col in categorical_cols:
    le = encoders[col]
    encoder_maps[col] = dict(zip(le.classes_, le.transform(le.classes_)))

# Tích hợp mô hình Đa lớp hành vi (iot_nids_multiclass_bundle.joblib) nếu có
MULTI_BUNDLE_PATH = os.path.join(BASE_DIR, "iot_nids_multiclass_bundle.joblib")
multi_booster = None
multi_classes = None
multi_acc_val = 0.9994
multi_f1_val = 0.9795
if os.path.exists(MULTI_BUNDLE_PATH):
    try:
        mb = joblib.load(MULTI_BUNDLE_PATH)
        multi_booster = mb["model"].booster_
        multi_classes = [str(c) for c in mb["target_encoder"].classes_]
        multi_acc_val = float(mb.get("accuracy", multi_acc_val))
        multi_f1_val = float(mb.get("macro_f1", multi_f1_val))
        print(f"[+] Nạp thành công mô hình Multiclass ({len(multi_classes)} lớp hành vi)!")
    except Exception as e:
        print(f"[!] Không thể nạp Multiclass bundle (dùng fallback heuristic): {e}")

_prov = bundle.get("provenance", {}) if isinstance(bundle, dict) else {}
_bin_acc_str = f"{float(_prov['binary_accuracy'])*100:.2f}%" if "binary_accuracy" in _prov else "99.99%"
_train_rows_str = f"{int(_prov.get('train_rows', 4557036)):,}"
_n_scen_val = int(_prov.get("num_scenarios", 11))
_n_multi_cls = len(multi_classes) if multi_classes else 6
MODEL_SUMMARY_HTML = (
    f"LightGBM Binary (Acc {_bin_acc_str}) + Multiclass {_n_multi_cls} lớp "
    f"(Acc {multi_acc_val*100:.2f}%, Macro F1 {multi_f1_val*100:.2f}%)"
    f"</b> | Train: <b>{_train_rows_str} luồng IoT-23 ({_n_scen_val} kịch bản)"
)

print(f"[+] Nạp thành công mô hình {model.__class__.__name__} với {len(features)} đặc trưng!")

# Khóa luồng bảo vệ trạng thái SOC
soc_lock = threading.Lock()
MAX_TRACKED_IPS = 10000
MAX_PORTS_PER_IP = 100
MAX_BODY_BYTES = 1_048_576

# Lịch sử cổng quét trượt (Sliding Window): src_ip -> list of (timestamp, dst_port)
ip_port_history = {}

# Bộ nhớ trạng thái của hệ thống Admin SOC
soc_state = {
    "auto_block_enabled": True,
    "hybrid_l2_enabled": False,
    "total_flows": 0,
    "benign_count": 0,
    "malicious_count": 0,
    "blocked_requests": 0,
    "hybrid_l2_blocked": 0,
    "l2_triggered_count": 0,
    "avg_inference_ms": 0.0,
    "blocked_ips": {},  # ip -> {"reason": ..., "time": ..., "count": ...}
    "blocked_dropped": 0,  # Số IP bị từ chối vì block-list đầy (không tự evict, ponytail round-2 #10)
    "flow_logs": []     # Lưu tối đa 120 luồng gần nhất
}


def _parse_quad_octet(part: str) -> int:
    """Parse one dotted-quad octet with inet_aton semantics: 0x.. = hex,
    leading 0 = octal, otherwise decimal. Raises ValueError on junk.
    (Note: int(part, 0) alone cannot parse leading-zero octets such as
    '001' — it raises ValueError — so the per-octet split is required.)"""
    if not part:
        raise ValueError("empty octet")
    low = part.lower()
    if low.startswith("0x"):
        return int(part, 16)
    if len(part) > 1 and part[0] == "0" and part.isdigit():
        return int(part, 8)
    if not part.isdigit():
        raise ValueError(f"not a decimal octet: {part!r}")
    return int(part, 10)


@lru_cache(maxsize=4096)
def _normalize_src_ip_str(s: str) -> str:
    if not s:
        return "0.0.0.0"
    token = re.split(r"[\s(]+", s, maxsplit=1)[0].strip()
    if token:
        try:
            ip = ipaddress.ip_address(token)
            mapped = getattr(ip, "ipv4_mapped", None)
            if mapped is not None:
                return str(mapped)
            return str(ip)
        except ValueError:
            pass
        # Manual parse for non-canonical spellings ipaddress rejects:
        # dotted quads with leading-zero / hex octets, and single-integer
        # forms (e.g. "2130706433", "0x7f000001") — inet_aton semantics.
        parts = token.split(".")
        if len(parts) == 4:
            try:
                quads = [_parse_quad_octet(p) for p in parts]
            except ValueError:
                quads = None
            if quads is not None and all(0 <= q <= 255 for q in quads):
                return ".".join(str(q) for q in quads)
        elif len(parts) == 1:
            try:
                if token.lower().startswith("0x"):
                    num = int(token, 16)
                elif token.isdigit():
                    num = int(token, 10)
                else:
                    num = None
                if num is not None and 0 <= num <= 0xFFFFFFFF:
                    return str(ipaddress.IPv4Address(num))
            except ValueError:
                pass
    return s


def _normalize_src_ip(raw) -> str:
    """Chuẩn hóa src_ip bằng cách tách tại khoảng trắng/'(' đầu tiên và parse IP chuẩn nếu hợp lệ (cached)."""
    return _normalize_src_ip_str(str(raw or "").strip())


def _safe_int(val, default=0):
    if val in (None, "", "-", "(empty)"):
        return default
    try:
        fval = float(val)
        if not math.isfinite(fval):
            return default
        return int(fval)
    except (ValueError, TypeError, OverflowError):
        return default


def _add_blocked_ip_locked(ip: str, reason: str) -> bool:
    """Insert ip into the block-list (caller must hold soc_lock). If ip is
    already blocked, bump its count. When the list is full and ip is new,
    refuse the entry and count it in blocked_dropped instead of silently
    evicting the oldest entry (ponytail round-2 #10). Returns True if the
    entry is present after the call."""
    entry = soc_state["blocked_ips"].get(ip)
    if entry is not None:
        entry["count"] = entry.get("count", 0) + 1
        return True
    if len(soc_state["blocked_ips"]) >= MAX_TRACKED_IPS:
        soc_state["blocked_dropped"] = soc_state.get("blocked_dropped", 0) + 1
        return False
    soc_state["blocked_ips"][ip] = {
        "reason": reason,
        "time": datetime.now().strftime("%H:%M:%S"),
        "count": 1,
    }
    return True


def _cap_ip_port_history(now_ts=None):
    """Dọn entry quá hạn 60s và giới hạn MAX_PORTS_PER_IP / MAX_TRACKED_IPS vô điều kiện (chạy dưới soc_lock)."""
    if not ip_port_history:
        return
    now_ts = time.time() if now_ts is None else now_ts
    stale_ips = [ip for ip, hist in ip_port_history.items() if not hist or now_ts - hist[-1][0] > 60.0]
    for ip in stale_ips:
        ip_port_history.pop(ip, None)
    for ip, hist in list(ip_port_history.items()):
        if len(hist) > MAX_PORTS_PER_IP:
            ip_port_history[ip] = hist[-MAX_PORTS_PER_IP:]
    while len(ip_port_history) > MAX_TRACKED_IPS and ip_port_history:
        ip_port_history.pop(next(iter(ip_port_history)), None)


def classify_botnet_behavior(flow_dict, pred_label):
    """Phân loại chi tiết họ mã độc và hành vi dựa trên đặc trưng luồng mạng khi AI phát hiện Malicious."""
    if pred_label == 0:
        return "Benign (Lưu lượng IoT hợp lệ)"
    dst_port = _safe_int(flow_dict.get("id.resp_p", 0))
    conn_state = str(flow_dict.get("conn_state", "S0"))
    orig_pkts = _safe_int(flow_dict.get("orig_pkts", 1), default=1)
    orig_bytes = _safe_int(flow_dict.get("orig_bytes", 0))

    # Luật L2 do nhóm chọn cổng đáng ngờ 4444, 6667, 8443 (không phải dấu hiệu đặc trưng Torii trên IoT-23 — Torii thực tế dùng TCP 443)
    if dst_port in [4444, 6667, 8443]:
        return "C&C mô phỏng - Kênh điều khiển (cổng luật L2)"
    if orig_pkts > 20 or orig_bytes > 5000:
        return "SYN Flood mô phỏng - Lưu lượng lớn"
    if dst_port in [23, 2323, 22] and (orig_pkts >= 3 or conn_state in ["REJ", "RSTO", "RSTR"]):
        return "Mirai - Telnet/SSH Credential Brute-Force"
    if conn_state == "S0" and orig_pkts <= 2:
        return "Horizontal Port Scan (S0)"
    return "Malicious Botnet Activity (Anomalous Flow)"


def inspect_single_flow(flow_dict):
    """Đưa 1 luồng mạng qua mô hình LightGBM và trả về kết quả phân loại + hành động IPS."""
    t0 = time.perf_counter()
    if not isinstance(flow_dict, dict):
        raise ValueError("flow_dict must be a JSON object")
    src_ip = _normalize_src_ip(flow_dict.get("src_ip", "127.0.0.1"))
    dst_p = _safe_int(flow_dict.get("id.resp_p", 0))

    # Chuẩn bị vector 12 đặc trưng đúng thứ tự features như khi huấn luyện LGBMClassifier
    row_vals = []
    for col in features:
        if col in numeric_cols:
            val = flow_dict.get(col, 0)
            if col == "id.orig_p" and "src_port" in flow_dict:
                val = flow_dict["src_port"]
            try:
                fval = float(val)
                val = fval if math.isfinite(fval) else 0.0
            except (ValueError, TypeError, OverflowError):
                val = 0.0
            row_vals.append(val)
        elif col in categorical_cols:
            # Live encoding must match offline clean_categorical_frame:
            # None / float NaN / literal "nan"/"None" strings are missing
            # values -> "UNKNOWN" (ponytail round-2 #16). Unseen categories
            # still encode to -1 via the .get(..., -1) fallback below.
            raw_val = flow_dict.get(col, "-")
            if raw_val is None:
                raw_str = "UNKNOWN"
            else:
                raw_str = str(raw_val)
                if raw_str in ("-", "(empty)", "", "nan", "NaN", "None"):
                    raw_str = "UNKNOWN"
            mapped = encoder_maps[col].get(raw_str, -1)
            row_vals.append(mapped)

    # Suy luận siêu tốc bằng LightGBM C++ Booster API (num_threads=1, không overhead đa luồng OpenMP)
    X_arr = np.array([row_vals], dtype=np.float32)
    prob_malicious = float(booster.predict(X_arr, num_threads=1)[0])
    pred = 1 if prob_malicious >= 0.5 else 0
    confidence = float(max(prob_malicious, 1.0 - prob_malicious) * 100.0)

    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    # Đánh giá tầng Hybrid L2 (nếu bật) + luôn áp dụng giới hạn bộ nhớ ip_port_history
    l2_triggered = False
    l2_reason = ""
    now_ts = time.time()
    with soc_lock:
        hybrid_enabled = soc_state.get("hybrid_l2_enabled", False)
        if hybrid_enabled:
            if dst_p in [4444, 6667, 8443]:
                l2_triggered = True
                l2_reason = f"Hybrid-L2: Known Botnet C&C Port ({dst_p})"
            else:
                port_hist = ip_port_history.setdefault(src_ip, [])
                port_hist.append((now_ts, dst_p))
                port_hist = [(ts, p) for ts, p in port_hist if now_ts - ts <= 60.0][-MAX_PORTS_PER_IP:]
                ip_port_history[src_ip] = port_hist
                distinct_ports = len(set(p for _, p in port_hist))
                if distinct_ports >= 5:
                    l2_triggered = True
                    l2_reason = f"Hybrid-L2: Rapid Port Scan (>=5 distinct ports in 60s: {distinct_ports})"
        _cap_ip_port_history(now_ts)

    behavior_detail = classify_botnet_behavior(flow_dict, pred)
    if pred == 1 and multi_booster is not None and multi_classes is not None:
        try:
            m_probs = multi_booster.predict(X_arr, num_threads=1)[0]
            m_cls = multi_classes[int(np.argmax(m_probs))]
            if m_cls != "Benign":
                behavior_detail = f"LightGBM-Multiclass: {m_cls}"
        except Exception:
            pass
    if l2_triggered and pred == 0:
        behavior_detail = l2_reason

    # Cập nhật thống kê và quyết định IPS dưới lock an toàn
    with soc_lock:
        soc_state["total_flows"] += 1
        if soc_state["total_flows"] == 1:
            soc_state["avg_inference_ms"] = round(elapsed_ms, 2)
        else:
            soc_state["avg_inference_ms"] = round(0.85 * soc_state["avg_inference_ms"] + 0.15 * elapsed_ms, 2)

        # 1. Kiểm tra Blacklist trước: IP đã bị khóa thì LUÔN LUÔN BLOCK (triệt tiêu bypass)
        is_already_blocked = src_ip in soc_state["blocked_ips"]
        action = "ALLOW"

        if is_already_blocked:
            action = "BLOCK"
            soc_state["blocked_requests"] += 1
            soc_state["blocked_ips"][src_ip]["count"] += 1
            if pred == 1:
                soc_state["malicious_count"] += 1
            else:
                soc_state["benign_count"] += 1
        elif pred == 1 or (hybrid_enabled and l2_triggered):
            soc_state["malicious_count"] += 1
            if soc_state["auto_block_enabled"]:
                action = "BLOCK"
                soc_state["blocked_requests"] += 1
                # At cap, the persistent entry is refused (blocked_dropped++)
                # but the current flow is still BLOCKed — ponytail round-2 #10.
                _add_blocked_ip_locked(src_ip, behavior_detail)
        else:
            soc_state["benign_count"] += 1

        # Cập nhật thống kê riêng biệt cột thuần Hybrid-L2 block
        if action == "BLOCK" and (not is_already_blocked) and pred == 0 and hybrid_enabled and l2_triggered:
            soc_state["hybrid_l2_blocked"] += 1
        if l2_triggered:
            soc_state["l2_triggered_count"] += 1

        flow_id = soc_state["total_flows"]

        log_entry = {
            "id": flow_id,
            "time": datetime.now().strftime("%H:%M:%S"),
            "src_ip": src_ip,
            "dst_port": dst_p,
            "proto": str(flow_dict.get("proto", "tcp")).upper(),
            "conn_state": str(flow_dict.get("conn_state", "SF")),
            "history": str(flow_dict.get("history", "S")),
            "orig_bytes": _safe_int(flow_dict.get("orig_bytes", 0)),
            "resp_bytes": _safe_int(flow_dict.get("resp_bytes", 0)),
            "prediction": "Malicious (Độc hại)" if (pred == 1 or (hybrid_enabled and l2_triggered)) else "Benign (Sạch)",
            "ml_only_pred": "Malicious" if pred == 1 else "Benign",
            "is_malicious": (pred == 1 or (hybrid_enabled and l2_triggered)),
            "l2_triggered": l2_triggered,
            "behavior": behavior_detail,
            "confidence": f"{confidence:.1f}%",
            "latency_ms": f"{elapsed_ms:.2f}ms",
            "action": action
        }
        soc_state["flow_logs"].insert(0, log_entry)
        if len(soc_state["flow_logs"]) > 120:
            soc_state["flow_logs"].pop()

    return log_entry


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


class GuardianSOCHandler(BaseHTTPRequestHandler):
    # Socket timeout per connection (ponytail round-2 #5): a slow client
    # cannot hold a handler thread forever. BaseHTTPRequestHandler.setup()
    # applies this to the connection socket.
    timeout = 10

    def log_message(self, format, *args):
        pass

    def _send_json(self, data, status=200):
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.end_headers()
        self.wfile.write(json.dumps(data, ensure_ascii=False).encode("utf-8"))

    def _check_admin_auth(self):
        """Xác thực token lớp học X-SOC-Token bằng hmac.compare_digest (chỉ nhận qua Header, trả 403)."""
        token = self.headers.get("X-SOC-Token", "")
        if not token or not hmac.compare_digest(str(token), SOC_ADMIN_TOKEN):
            self._send_json({"error": "Forbidden", "message": "Invalid or missing X-SOC-Token"}, status=403)
            return False
        return True

    def do_OPTIONS(self):
        self.send_response(204)
        self.end_headers()

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/api/stats":
            with soc_lock:
                data = dict(soc_state)
                data["blocked_ips"] = dict(soc_state["blocked_ips"])
                data["flow_logs"] = list(soc_state["flow_logs"])
            self._send_json(data)
            return

        if parsed.path == "/api/admin/export_csv":
            if not self._check_admin_auth():
                return
            with soc_lock:
                logs_snapshot = list(soc_state["flow_logs"])
            output = io.StringIO()
            writer = csv.writer(output)
            writer.writerow(["ID", "Time", "Source_IP", "Proto", "Dst_Port", "Conn_State", "Orig_Bytes", "Resp_Bytes", "Prediction", "Botnet_Behavior", "Confidence", "Action"])
            for row in logs_snapshot:
                writer.writerow([
                    row["id"], row["time"], row["src_ip"], row["proto"], row["dst_port"],
                    row["conn_state"], row["orig_bytes"], row["resp_bytes"],
                    row["prediction"], row["behavior"], row["confidence"], row["action"]
                ])
            csv_bytes = output.getvalue().encode("utf-8-sig")
            self.send_response(200)
            self.send_header("Content-Type", "text/csv; charset=utf-8")
            self.send_header("Content-Disposition", "attachment; filename=iot_nids_security_logs.csv")
            self.end_headers()
            self.wfile.write(csv_bytes)
            return

        # Giao diện Web Quản trị viên (Admin SOC Dashboard)
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        html = f"""<!DOCTYPE html>
<html lang="vi">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>AI IoT-NIDS · SOC Console</title>
    <style>
        :root {{
            --bg: #0c0c0e;
            --surface: #121215;
            --surface-2: #18181c;
            --border: #26262b;
            --border-strong: #323239;
            --text: #f4f4f5;
            --text-muted: #9a9aa3;
            --text-dim: #71717a;
            --teal: #14b8a6;
            --teal-soft: rgba(20, 184, 166, 0.12);
            --crimson: #e11d48;
            --crimson-soft: rgba(225, 29, 72, 0.12);
            --amber: #f59e0b;
            --amber-soft: rgba(245, 158, 11, 0.12);
            --sans: 'Inter', 'SF Pro Text', 'Segoe UI', system-ui, -apple-system, sans-serif;
            --mono: 'JetBrains Mono', 'Cascadia Mono', 'Consolas', ui-monospace, monospace;
        }}
        * {{ box-sizing: border-box; }}
        html, body {{ margin: 0; padding: 0; scroll-behavior: smooth; }}
        body {{
            font-family: var(--sans);
            background-color: var(--bg);
            background-image: radial-gradient(#1f1f24 1px, transparent 1px);
            background-size: 20px 20px;
            color: var(--text);
            font-size: 13px;
            line-height: 1.45;
            -webkit-font-smoothing: antialiased;
        }}
        .layout {{
            display: grid;
            grid-template-columns: 240px minmax(0, 1fr);
            min-height: 100vh;
        }}
        .sidebar {{
            position: sticky;
            top: 0;
            height: 100vh;
            overflow-y: auto;
            background: var(--surface);
            border-right: 1px solid var(--border);
            padding: 18px 16px;
            display: flex;
            flex-direction: column;
            gap: 18px;
        }}
        .content {{
            padding: 20px 22px 28px;
            min-width: 0;
            max-width: 1600px;
            width: 100%;
        }}
        .brand {{
            display: flex;
            align-items: center;
            gap: 10px;
            min-width: 0;
        }}
        .brand-mark {{
            width: 34px;
            height: 34px;
            border-radius: 7px;
            background: var(--surface-2);
            border: 1px solid var(--border-strong);
            display: grid;
            place-items: center;
            color: var(--teal);
            flex-shrink: 0;
        }}
        .title-row {{
            display: flex;
            align-items: center;
            gap: 8px;
            flex-wrap: wrap;
        }}
        .title-box h1 {{
            margin: 0;
            font-size: 14.5px;
            font-weight: 600;
            letter-spacing: -0.02em;
            color: var(--text);
        }}
        .live-pill {{
            display: inline-flex;
            align-items: center;
            gap: 5px;
            font-family: var(--mono);
            font-size: 10px;
            font-weight: 600;
            letter-spacing: 0.04em;
            color: var(--teal);
            background: var(--teal-soft);
            border: 1px solid rgba(20, 184, 166, 0.28);
            padding: 1px 7px;
            border-radius: 4px;
        }}
        .live-dot {{
            width: 5px;
            height: 5px;
            border-radius: 50%;
            background: var(--teal);
            animation: pulse 2s ease-in-out infinite;
        }}
        @keyframes pulse {{
            0%, 100% {{ opacity: 1; }}
            50% {{ opacity: 0.35; }}
        }}
        .side-section {{
            display: flex;
            flex-direction: column;
            gap: 7px;
            padding-top: 14px;
            border-top: 1px solid var(--border);
        }}
        .side-label {{
            font-size: 10px;
            font-weight: 600;
            letter-spacing: 0.07em;
            text-transform: uppercase;
            color: var(--text-dim);
            padding: 0 2px;
        }}
        .nav-link {{
            display: flex;
            align-items: center;
            gap: 9px;
            padding: 7px 10px;
            border-radius: 6px;
            color: var(--text-muted);
            text-decoration: none;
            font-size: 12.5px;
            font-weight: 500;
            border: 1px solid transparent;
            transition: background 0.15s, color 0.15s, border-color 0.15s;
        }}
        .nav-link:hover {{
            background: var(--surface-2);
            color: var(--text);
        }}
        .nav-link.active {{
            background: var(--teal-soft);
            color: #5eead4;
            border-color: rgba(20, 184, 166, 0.25);
        }}
        .side-footer {{
            margin-top: auto;
            padding-top: 14px;
            border-top: 1px solid var(--border);
            font-size: 11px;
            line-height: 1.5;
            color: var(--text-dim);
        }}
        .side-footer b {{
            color: #d4d4d8;
            font-weight: 500;
        }}
        .controls {{
            display: flex;
            flex-direction: column;
            gap: 7px;
        }}
        .controls .btn {{
            width: 100%;
            justify-content: flex-start;
        }}
        .controls-row {{
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 7px;
        }}
        .controls-row .btn {{
            justify-content: center;
            padding: 0 8px;
        }}
        .token-input {{
            background: var(--bg);
            border: 1px solid var(--border-strong);
            color: var(--text);
            padding: 7px 10px;
            border-radius: 6px;
            width: 100%;
            font-family: var(--mono);
            font-size: 11.5px;
            outline: none;
            transition: border-color 0.15s;
        }}
        .token-input:focus, .input-ip:focus {{
            border-color: var(--teal);
        }}
        .token-input::placeholder, .input-ip::placeholder {{ color: var(--text-dim); }}
        .btn {{
            display: inline-flex;
            align-items: center;
            justify-content: center;
            gap: 6px;
            height: 32px;
            padding: 0 12px;
            border-radius: 6px;
            border: 1px solid var(--border-strong);
            background: var(--surface-2);
            color: var(--text);
            font-family: var(--sans);
            font-weight: 500;
            font-size: 12px;
            cursor: pointer;
            transition: background 0.15s, border-color 0.15s, color 0.15s;
            white-space: nowrap;
        }}
        .btn:hover {{ background: #222228; border-color: #3f3f46; }}
        .btn:active {{ transform: translateY(1px); }}
        .btn-on {{
            background: var(--teal-soft);
            border-color: rgba(20, 184, 166, 0.42);
            color: #5eead4;
        }}
        .btn-on:hover {{ background: rgba(20, 184, 166, 0.2); border-color: var(--teal); }}
        .btn-off {{
            background: var(--crimson-soft);
            border-color: rgba(225, 29, 72, 0.42);
            color: #fda4af;
        }}
        .btn-off:hover {{ background: rgba(225, 29, 72, 0.2); border-color: var(--crimson); }}
        .btn-amber {{
            background: var(--amber-soft);
            border-color: rgba(245, 158, 11, 0.42);
            color: #fcd34d;
        }}
        .btn-amber:hover {{ background: rgba(245, 158, 11, 0.2); border-color: var(--amber); }}
        .btn-danger {{
            background: #be123c;
            border-color: #e11d48;
            color: #fff;
            font-weight: 600;
        }}
        .btn-danger:hover {{ background: #e11d48; }}
        .btn-sm {{ height: 26px; padding: 0 9px; font-size: 11px; }}

        .toast {{
            display: none;
            margin-bottom: 12px;
            padding: 8px 12px;
            border-radius: 6px;
            font-size: 12px;
            border: 1px solid rgba(225, 29, 72, 0.4);
            background: var(--crimson-soft);
            color: #fda4af;
        }}
        .toast.ok {{
            border-color: rgba(20, 184, 166, 0.4);
            background: var(--teal-soft);
            color: #5eead4;
        }}

        .kpi-strip {{
            display: grid;
            grid-template-columns: repeat(6, minmax(0, 1fr));
            background: var(--surface);
            border: 1px solid var(--border);
            border-radius: 8px;
            overflow: hidden;
            margin-bottom: 14px;
        }}
        .kpi-card {{
            padding: 14px 16px;
            border-right: 1px solid var(--border);
            position: relative;
        }}
        .kpi-card:last-child {{ border-right: none; }}
        .kpi-label {{
            font-size: 10.5px;
            color: var(--text-dim);
            text-transform: uppercase;
            letter-spacing: 0.06em;
            font-weight: 600;
            display: flex;
            align-items: center;
            gap: 6px;
        }}
        .dot {{
            width: 6px;
            height: 6px;
            border-radius: 50%;
            flex-shrink: 0;
        }}
        .kpi-val {{
            font-family: var(--mono);
            font-variant-numeric: tabular-nums;
            font-size: 24px;
            font-weight: 600;
            letter-spacing: -0.02em;
            margin-top: 6px;
            color: var(--text);
        }}
        .kpi-sub {{
            font-size: 11px;
            color: var(--text-dim);
            margin-top: 2px;
        }}

        .main-grid {{
            display: grid;
            grid-template-columns: 1fr;
            gap: 14px;
            align-items: start;
        }}
        .panel {{
            background: var(--surface);
            border: 1px solid var(--border);
            border-radius: 8px;
            overflow: hidden;
        }}
        .panel-header {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            gap: 12px;
            padding: 12px 16px;
            border-bottom: 1px solid var(--border);
            background: var(--surface);
        }}
        .panel-header h2 {{
            margin: 0;
            font-size: 13px;
            font-weight: 600;
            color: var(--text);
            display: flex;
            align-items: center;
            gap: 8px;
        }}
        .mode-chip {{
            font-family: var(--mono);
            font-size: 11px;
            font-weight: 500;
            padding: 2px 8px;
            border-radius: 4px;
            border: 1px solid var(--border-strong);
            background: var(--surface-2);
            color: var(--teal);
        }}
        .mode-chip.hybrid {{
            color: #fcd34d;
            border-color: rgba(245, 158, 11, 0.35);
            background: var(--amber-soft);
        }}
        .table-wrap {{
            overflow-x: auto;
            max-height: 620px;
            overflow-y: auto;
        }}
        table {{
            width: 100%;
            border-collapse: collapse;
            font-size: 12px;
        }}
        th {{
            position: sticky;
            top: 0;
            z-index: 1;
            text-align: left;
            padding: 9px 10px;
            background: var(--surface-2);
            color: var(--text-dim);
            font-weight: 600;
            font-size: 10.5px;
            letter-spacing: 0.05em;
            text-transform: uppercase;
            border-bottom: 1px solid var(--border);
            white-space: nowrap;
        }}
        td {{
            padding: 8px 10px;
            border-bottom: 1px solid #1c1c21;
            font-variant-numeric: tabular-nums;
            vertical-align: middle;
        }}
        tbody tr:hover {{ background: rgba(255, 255, 255, 0.025); }}
        .row-mal td:first-child {{ box-shadow: inset 2px 0 0 var(--crimson); }}
        .row-ben td:first-child {{ box-shadow: inset 2px 0 0 var(--teal); }}
        .mono {{ font-family: var(--mono); font-size: 11.5px; }}
        .muted {{ color: var(--text-muted); }}
        .dim {{ color: var(--text-dim); }}
        .code-chip {{
            font-family: var(--mono);
            font-size: 11px;
            background: var(--surface-2);
            border: 1px solid var(--border);
            color: #d4d4d8;
            padding: 1px 6px;
            border-radius: 4px;
            white-space: nowrap;
        }}
        .pill {{
            display: inline-flex;
            align-items: center;
            gap: 4px;
            padding: 2px 7px;
            border-radius: 4px;
            font-family: var(--mono);
            font-weight: 600;
            font-size: 10.5px;
            letter-spacing: 0.02em;
            white-space: nowrap;
        }}
        .pill-mal {{ background: var(--crimson-soft); color: #fda4af; border: 1px solid rgba(225, 29, 72, 0.35); }}
        .pill-ben {{ background: var(--teal-soft); color: #5eead4; border: 1px solid rgba(20, 184, 166, 0.32); }}
        .pill-blk {{ background: #9f1239; color: #fff; border: 1px solid #e11d48; }}
        .pill-alw {{ background: var(--surface-2); color: #d4d4d8; border: 1px solid var(--border-strong); }}
        .pill-l2 {{ background: var(--amber-soft); color: #fcd34d; border: 1px solid rgba(245, 158, 11, 0.4); margin-left: 4px; padding: 1px 5px; font-size: 10px; }}
        .empty-state {{
            padding: 28px 16px;
            text-align: center;
            color: var(--text-dim);
            font-size: 12px;
        }}

        .rail-body {{ padding: 14px; }}
        .block-form {{
            display: flex;
            gap: 8px;
            max-width: 420px;
            margin-bottom: 12px;
        }}
        #blacklist-box {{
            display: grid;
            grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
            gap: 8px;
        }}
        .input-ip {{
            flex: 1;
            min-width: 0;
            background: var(--bg);
            border: 1px solid var(--border-strong);
            color: var(--text);
            padding: 0 10px;
            height: 32px;
            border-radius: 6px;
            font-family: var(--mono);
            font-size: 12px;
            outline: none;
        }}
        .blacklist-item {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            gap: 10px;
            background: var(--surface-2);
            padding: 10px 12px;
            border-radius: 6px;
            border: 1px solid var(--border);
            border-left: 2px solid var(--crimson);
        }}
        .blk-ip {{
            font-family: var(--mono);
            font-weight: 600;
            color: #fda4af;
            font-size: 12.5px;
        }}
        .blk-meta {{
            font-size: 11px;
            color: var(--text-muted);
            margin-top: 2px;
            word-break: break-word;
        }}

        @media (max-width: 1260px) {{
            .kpi-strip {{ grid-template-columns: repeat(3, minmax(0, 1fr)); }}
            .kpi-card:nth-child(3n) {{ border-right: none; }}
            .kpi-card:nth-child(-n+3) {{ border-bottom: 1px solid var(--border); }}
            .main-grid {{ grid-template-columns: 1fr; }}
        }}
        @media (max-width: 900px) {{
            .layout {{ grid-template-columns: 1fr; }}
            .sidebar {{
                position: static;
                height: auto;
                border-right: none;
                border-bottom: 1px solid var(--border);
                gap: 12px;
            }}
            .side-footer {{ margin-top: 0; }}
        }}
        @media (max-width: 640px) {{
            .kpi-strip {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
            .content {{ padding: 14px; }}
        }}
    </style>
</head>
<body>
    <div class="layout">
        <aside class="sidebar" aria-label="SOC Navigation & Controls">
            <div class="brand">
                <div class="brand-mark" aria-hidden="true">
                    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><path d="m9 12 2 2 4-4"/></svg>
                </div>
                <div class="title-box">
                    <div class="title-row">
                        <h1>AI IoT-NIDS SOC</h1>
                        <span class="live-pill"><span class="live-dot"></span>LIVE</span>
                    </div>
                </div>
            </div>

            <nav class="side-section" aria-label="Sections">
                <div class="side-label">Monitor</div>
                <a href="#overview" class="nav-link active" onclick="setActiveNav(this)">
                    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="7" height="7"/><rect x="14" y="3" width="7" height="7"/><rect x="14" y="14" width="7" height="7"/><rect x="3" y="14" width="7" height="7"/></svg>
                    Overview
                </a>
                <a href="#flows" class="nav-link" onclick="setActiveNav(this)">
                    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/></svg>
                    Flow Stream
                </a>
                <a href="#blacklist" class="nav-link" onclick="setActiveNav(this)">
                    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="11" width="18" height="11" rx="2" ry="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/></svg>
                    IP Blacklist
                </a>
            </nav>

            <div class="side-section">
                <div class="side-label">Admin Auth</div>
                <input type="password" id="socTokenInput" class="token-input" placeholder="X-SOC-Token" autocomplete="off">
            </div>

            <div class="side-section controls">
                <div class="side-label">Defense Controls</div>
                <button id="autoblockBtn" class="btn btn-on" onclick="toggleAutoBlock()">Auto-Block: ON</button>
                <button id="l2Btn" class="btn" onclick="toggleHybridL2()">Hybrid L2: OFF</button>
                <div class="controls-row">
                    <button id="exportBtn" class="btn" onclick="exportCsv()">
                        <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>
                        CSV
                    </button>
                    <button class="btn" onclick="clearLogs()">Clear</button>
                </div>
            </div>

            <div class="side-footer">
                <div>Mô hình: <b>{MODEL_SUMMARY_HTML}</b></div>
                <div style="margin-top:4px;">Nhóm 4: Nguyễn Công Minh &amp; Ngô Văn Công</div>
            </div>
        </aside>

        <div class="content">
            <div id="socToast" class="toast" role="alert"></div>

            <section id="overview" class="kpi-strip" aria-label="Security KPIs">
            <div class="kpi-card">
                <div class="kpi-label">Total Flows</div>
                <div class="kpi-val" id="kpi-total">0</div>
                <div class="kpi-sub">Inspected inline</div>
            </div>
            <div class="kpi-card">
                <div class="kpi-label"><span class="dot" style="background:var(--teal);"></span>Benign</div>
                <div class="kpi-val" id="kpi-ben">0</div>
                <div class="kpi-sub">Allowed traffic</div>
            </div>
            <div class="kpi-card">
                <div class="kpi-label"><span class="dot" style="background:var(--crimson);"></span>Malicious</div>
                <div class="kpi-val" id="kpi-mal">0</div>
                <div class="kpi-sub">ML / L2 flagged</div>
            </div>
            <div class="kpi-card">
                <div class="kpi-label"><span class="dot" style="background:var(--crimson);"></span>Blocked</div>
                <div class="kpi-val" id="kpi-blk">0</div>
                <div class="kpi-sub">IPS drops &amp; RST</div>
            </div>
            <div class="kpi-card">
                <div class="kpi-label"><span class="dot" style="background:var(--amber);"></span>Blacklist IPs</div>
                <div class="kpi-val" id="kpi-ips">0</div>
                <div class="kpi-sub">Active rules</div>
            </div>
            <div class="kpi-card">
                <div class="kpi-label">Avg Latency</div>
                <div class="kpi-val" id="kpi-lat">-- ms</div>
                <div class="kpi-sub">C++ Booster EMA</div>
            </div>
        </section>

        <main class="main-grid">
            <section id="flows" class="panel">
                <div class="panel-header">
                    <h2>
                        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" style="color:var(--teal);"><polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/></svg>
                        Real-time Flow Stream
                    </h2>
                    <span id="defense-mode" class="mode-chip">ML-Only</span>
                </div>
                <div class="table-wrap">
                    <table>
                        <thead>
                            <tr>
                                <th>ID</th>
                                <th>Time</th>
                                <th>Source IP</th>
                                <th>Proto / Port</th>
                                <th>TCP State</th>
                                <th>Bytes</th>
                                <th>Verdict</th>
                                <th>Behavior Class</th>
                                <th>Conf.</th>
                                <th>Action</th>
                            </tr>
                        </thead>
                        <tbody id="flow-tbody">
                            <tr><td colspan="10" class="empty-state">Đang chờ luồng mạng tới /api/inspect_flow...</td></tr>
                        </tbody>
                    </table>
                </div>
            </section>

            <aside id="blacklist" class="panel">
                <div class="panel-header">
                    <h2>
                        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" style="color:var(--crimson);"><rect x="3" y="11" width="18" height="11" rx="2" ry="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/></svg>
                        IP Blacklist
                    </h2>
                    <span id="blk-badge" class="code-chip">0 active</span>
                </div>
                <div class="rail-body">
                    <div class="block-form">
                        <input type="text" id="manualIp" class="input-ip" placeholder="192.168.1.99" onkeydown="if(event.key==='Enter')manualBlock()">
                        <button class="btn btn-danger" onclick="manualBlock()">Block IP</button>
                    </div>
                    <div id="blacklist-box"></div>
                </div>
            </aside>
        </main>
        </div>
    </div>

    <script>
        function setActiveNav(el) {{
            document.querySelectorAll('.nav-link').forEach(a => a.classList.remove('active'));
            if (el) el.classList.add('active');
        }}
        let toastTimer = null;
        function showToast(msg, ok = false) {{
            const el = document.getElementById('socToast');
            if (!el) return;
            el.textContent = msg;
            el.className = ok ? 'toast ok' : 'toast';
            el.style.display = 'block';
            clearTimeout(toastTimer);
            toastTimer = setTimeout(() => {{ el.style.display = 'none'; }}, 3600);
        }}

        function getSocToken() {{
            const inp = document.getElementById('socTokenInput');
            let tok = (inp && inp.value.trim()) || sessionStorage.getItem('soc_token') || '';
            if (!tok) {{
                tok = (window.prompt('Nhập X-SOC-Token từ cửa sổ console Guardian:') || '').trim();
            }}
            if (tok) {{
                sessionStorage.setItem('soc_token', tok);
                if (inp) inp.value = tok;
            }}
            return tok;
        }}
        window.addEventListener('DOMContentLoaded', () => {{
            const saved = sessionStorage.getItem('soc_token');
            const inp = document.getElementById('socTokenInput');
            if (saved && inp) inp.value = saved;
            if (inp) {{
                inp.addEventListener('change', () => {{
                    if (inp.value.trim()) sessionStorage.setItem('soc_token', inp.value.trim());
                }});
            }}
        }});

        function escapeHtml(str) {{
            if (str === null || str === undefined) return '';
            return String(str)
                .replace(/&/g, '&amp;')
                .replace(/</g, '&lt;')
                .replace(/>/g, '&gt;')
                .replace(/"/g, '&quot;')
                .replace(/'/g, '&#39;');
        }}

        async function fetchStats() {{
            try {{
                const res = await fetch('/api/stats');
                const d = await res.json();
                const ips = Object.entries(d.blocked_ips || {{}});
                document.getElementById('kpi-total').innerText = d.total_flows.toLocaleString();
                document.getElementById('kpi-ben').innerText = d.benign_count.toLocaleString();
                document.getElementById('kpi-mal').innerText = d.malicious_count.toLocaleString();
                document.getElementById('kpi-blk').innerText = (d.blocked_requests || 0).toLocaleString();
                document.getElementById('kpi-ips').innerText = ips.length;
                document.getElementById('blk-badge').innerText = ips.length + ' active';
                document.getElementById('kpi-lat').innerText = d.total_flows > 0 ? (d.avg_inference_ms + ' ms') : '-- ms';

                const abBtn = document.getElementById('autoblockBtn');
                if (d.auto_block_enabled) {{
                    abBtn.innerText = 'Auto-Block: ON';
                    abBtn.className = 'btn btn-on';
                }} else {{
                    abBtn.innerText = 'Auto-Block: OFF';
                    abBtn.className = 'btn btn-off';
                }}

                const l2Btn = document.getElementById('l2Btn');
                const defMode = document.getElementById('defense-mode');
                if (d.hybrid_l2_enabled) {{
                    l2Btn.innerText = 'Hybrid L2: ON';
                    l2Btn.className = 'btn btn-amber';
                    defMode.innerText = 'Hybrid ML + L2';
                    defMode.className = 'mode-chip hybrid';
                }} else {{
                    l2Btn.innerText = 'Hybrid L2: OFF';
                    l2Btn.className = 'btn';
                    defMode.innerText = 'ML-Only';
                    defMode.className = 'mode-chip';
                }}

                const tbody = document.getElementById('flow-tbody');
                const logs = (d.flow_logs || []).slice(0, 20);
                if (logs.length === 0) {{
                    tbody.innerHTML = '<tr><td colspan="10" class="empty-state">Chưa ghi nhận luồng mạng nào.</td></tr>';
                }} else {{
                    tbody.innerHTML = logs.map(r => `
                        <tr class="${{r.is_malicious ? 'row-mal' : 'row-ben'}}">
                            <td class="mono dim">#${{r.id}}</td>
                            <td class="mono muted">${{escapeHtml(r.time)}}</td>
                            <td class="mono" style="font-weight:600;">${{escapeHtml(r.src_ip)}}</td>
                            <td class="mono">${{escapeHtml(r.proto)}}/${{r.dst_port}}</td>
                            <td><span class="code-chip">${{escapeHtml(r.conn_state)}} (${{escapeHtml(r.history)}})</span></td>
                            <td class="mono muted" style="white-space:nowrap;">${{r.orig_bytes}} / ${{r.resp_bytes}} B</td>
                            <td style="white-space:nowrap;">
                                <span style="display:inline-flex;align-items:center;gap:4px;"><span class="pill ${{r.is_malicious ? 'pill-mal' : 'pill-ben'}}">${{escapeHtml(r.prediction)}}</span>${{r.l2_triggered ? '<span class="pill pill-l2">L2</span>' : ''}}</span>
                            </td>
                            <td style="font-weight:500; color:${{r.is_malicious ? '#fda4af' : '#99f6e4'}};">${{escapeHtml(r.behavior)}}</td>
                            <td class="mono">${{escapeHtml(r.confidence)}}</td>
                            <td><span class="pill ${{r.action === 'BLOCK' ? 'pill-blk' : 'pill-alw'}}">${{escapeHtml(r.action)}}</span></td>
                        </tr>
                    `).join('');
                }}

                const blkBox = document.getElementById('blacklist-box');
                if (ips.length === 0) {{
                    blkBox.innerHTML = '<div class="empty-state" style="padding:18px 8px;">Chưa có địa chỉ IP nào bị khóa.</div>';
                }} else {{
                    blkBox.innerHTML = ips.map(([ip, info]) => `
                        <div class="blacklist-item">
                            <div style="min-width:0;">
                                <div class="blk-ip">${{escapeHtml(ip)}} <span class="dim" style="font-weight:400; font-size:11px;">(${{info.count}}x)</span></div>
                                <div class="blk-meta">${{escapeHtml(info.reason)}} &middot; ${{escapeHtml(info.time)}}</div>
                            </div>
                            <button class="btn btn-sm btn-unblock" data-ip="${{escapeHtml(ip)}}">Unblock</button>
                        </div>
                    `).join('');

                    document.querySelectorAll('.btn-unblock').forEach(btn => {{
                        btn.onclick = () => unblockIp(btn.getAttribute('data-ip'));
                    }});
                }}
            }} catch (err) {{
                console.error("Fetch stats error:", err);
            }}
        }}

        async function adminPost(path, body = {{}}) {{
            const res = await fetch(path, {{
                method: 'POST',
                headers: {{'X-SOC-Token': getSocToken(), 'Content-Type': 'application/json'}},
                body: JSON.stringify(body)
            }});
            if (!res.ok) {{
                const err = await res.json().catch(() => ({{}}));
                showToast('HTTP ' + res.status + ': ' + (err.error || err.message || 'Từ chối truy cập'));
                return null;
            }}
            return res.json();
        }}

        async function toggleAutoBlock() {{
            if (await adminPost('/api/admin/toggle_autoblock')) fetchStats();
        }}

        async function toggleHybridL2() {{
            if (await adminPost('/api/admin/toggle_l2')) fetchStats();
        }}

        async function unblockIp(ip) {{
            if (await adminPost('/api/admin/unblock_ip', {{ip}})) {{
                showToast('Đã mở khóa ' + ip, true);
                fetchStats();
            }}
        }}

        async function manualBlock() {{
            const ip = document.getElementById('manualIp').value.trim();
            if (!ip) return;
            if (await adminPost('/api/admin/block_ip', {{ip, reason: 'Admin khóa thủ công'}})) {{
                document.getElementById('manualIp').value = '';
                showToast('Đã thêm ' + ip + ' vào blacklist', true);
                fetchStats();
            }}
        }}

        async function clearLogs() {{
            if (await adminPost('/api/admin/clear_logs', {{clear_blacklist: true}})) {{
                showToast('Đã xóa nhật ký & blacklist', true);
                fetchStats();
            }}
        }}

        async function exportCsv() {{
            const res = await fetch('/api/admin/export_csv', {{
                method: 'GET',
                headers: {{'X-SOC-Token': getSocToken()}}
            }});
            if (!res.ok) {{
                showToast('HTTP ' + res.status + ': Không thể xuất CSV (kiểm tra X-SOC-Token)');
                return;
            }}
            const blob = await res.blob();
            const url = window.URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = 'iot_nids_security_logs.csv';
            document.body.appendChild(a);
            a.click();
            a.remove();
            window.URL.revokeObjectURL(url);
        }}

        fetchStats();
        setInterval(fetchStats, 1000);
    </script>
</body>
</html>"""
        self.wfile.write(html.encode("utf-8"))

    def do_POST(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except (ValueError, TypeError):
            self._send_json({"error": "Invalid Content-Length"}, status=400)
            return
        if length < 0:
            self._send_json({"error": "Negative Content-Length"}, status=400)
            return
        if length > MAX_BODY_BYTES:
            self._send_json({"error": "Payload Too Large"}, status=413)
            return

        body_raw = self.rfile.read(length).decode("utf-8", errors="replace") if length > 0 else "{}"
        try:
            payload = json.loads(body_raw)
        except Exception:
            self._send_json({"error": "Invalid JSON object"}, status=400)
            return
        if not isinstance(payload, dict):
            self._send_json({"error": "Invalid JSON object"}, status=400)
            return

        if self.path == "/api/inspect_flow":
            try:
                result = inspect_single_flow(payload)
            except Exception as exc:
                self._send_json({"error": f"Bad flow payload: {exc}"}, status=400)
                return
            self._send_json(result)
            return

        # Mọi endpoint quản trị /api/admin/* đều phải qua xác thực X-SOC-Token
        if not self._check_admin_auth():
            return

        if self.path == "/api/admin/toggle_autoblock":
            with soc_lock:
                soc_state["auto_block_enabled"] = not soc_state["auto_block_enabled"]
                val = soc_state["auto_block_enabled"]
            self._send_json({"auto_block_enabled": val})
            return

        if self.path == "/api/admin/toggle_l2":
            with soc_lock:
                soc_state["hybrid_l2_enabled"] = not soc_state.get("hybrid_l2_enabled", False)
                val = soc_state["hybrid_l2_enabled"]
            self._send_json({"hybrid_l2_enabled": val})
            return

        if self.path == "/api/admin/unblock_ip":
            raw_ip = str(payload.get("ip", "")).strip()
            ip = _normalize_src_ip(raw_ip) if raw_ip else ""
            with soc_lock:
                soc_state["blocked_ips"].pop(ip, None)
                if raw_ip and raw_ip != ip:
                    soc_state["blocked_ips"].pop(raw_ip, None)
                ip_port_history.pop(ip, None)
                if raw_ip and raw_ip != ip:
                    ip_port_history.pop(raw_ip, None)
            self._send_json({"status": "unblocked", "ip": ip})
            return

        if self.path == "/api/admin/block_ip":
            raw_ip = str(payload.get("ip", "")).strip()
            ip = _normalize_src_ip(raw_ip) if raw_ip else ""
            if ip:
                with soc_lock:
                    inserted = _add_blocked_ip_locked(ip, payload.get("reason", "Admin Manual Block"))
                if inserted:
                    self._send_json({"status": "blocked", "ip": ip})
                else:
                    self._send_json({
                        "status": "dropped",
                        "ip": ip,
                        "reason": "block list full (cap reached)",
                        "blocked_dropped": soc_state.get("blocked_dropped", 0),
                    })
            else:
                self._send_json({"status": "blocked", "ip": ip})
            return

        if self.path == "/api/admin/clear_logs":
            with soc_lock:
                soc_state["flow_logs"].clear()
                soc_state["total_flows"] = 0
                soc_state["benign_count"] = 0
                soc_state["malicious_count"] = 0
                soc_state["blocked_requests"] = 0
                soc_state["hybrid_l2_blocked"] = 0
                soc_state["l2_triggered_count"] = 0
                soc_state["avg_inference_ms"] = 0.0
                ip_port_history.clear()
                if payload.get("clear_blacklist", False):
                    soc_state["blocked_ips"].clear()
                    soc_state["blocked_dropped"] = 0
            self._send_json({"status": "cleared", "blacklist_cleared": bool(payload.get("clear_blacklist", False))})
            return

        self._send_json({"error": "Endpoint not found"}, status=404)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Trạm Gác AI NIDS - Admin SOC Dashboard")
    parser.add_argument("--host", type=str, default=GUARDIAN_HOST, help="Địa chỉ host lắng nghe (mặc định: 127.0.0.1)")
    parser.add_argument("--port", type=_parse_port, default=GUARDIAN_PORT, help="Cổng dịch vụ (mặc định: 5000)")
    args = parser.parse_args()

    listen_host = args.host
    listen_port = args.port

    print("=" * 72)
    print(" KHỞI ĐỘNG BÊN 2: TRẠM GÁC AI IoT-NIDS (ADMIN SOC DASHBOARD)")
    print(f" - Địa chỉ truy cập Admin Dashboard: http://{listen_host}:{listen_port}")
    print(f" - API nhận luồng kiểm tra         : http://{listen_host}:{listen_port}/api/inspect_flow")
    print("=" * 72)
    server = _BoundedThreadingHTTPServer((listen_host, listen_port), GuardianSOCHandler)
    server.serve_forever()
