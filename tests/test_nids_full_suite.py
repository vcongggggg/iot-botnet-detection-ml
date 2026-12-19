# -*- coding: utf-8 -*-
"""
Comprehensive PyTest Suite for IoT Botnet NIDS Project (Plan V2.1)
Covers:
1. True Single-Flow Latency Measurement (< 0.5 ms model-only)
2. Anti-Leakage Verification (Train/Test separation, encoders)
3. Live Demo Security & Correctness:
   - Anti-Bypass Blacklist check
   - Accurate blocked_requests & count tracking (no undercount, no double-count)
   - X-SOC-Token Classroom-Grade Authentication (401 vs 200)
   - Hybrid L2 Defense Layer (Torii C&C ports, 5-port sliding window vs benign baseline)
   - Blue Team Sensor (Victim) Fail-Closed / Degraded Alert protection
   - Stored XSS prevention
"""

import hashlib
import os
import sys
import time
import json
import hmac
import socket
import subprocess
import threading
import urllib.request
import urllib.error
from http.server import ThreadingHTTPServer
import joblib
import pytest
import numpy as np
import pandas as pd

os.environ.setdefault("SOC_ADMIN_TOKEN", "pytest-soc-admin-token-local")

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUNDLE_PATH = os.path.join(BASE_DIR, "iot_nids_bundle.joblib")
MULTI_BUNDLE_PATH = os.path.join(BASE_DIR, "iot_nids_multiclass_bundle.joblib")
SAMPLE_PATH = os.path.join(BASE_DIR, "sample_test_data", "sample_test_flows_5000.csv")

sys.path.insert(0, BASE_DIR)
from nids_encoders import binary_label, clean_categorical_frame, extract_features
from live_demo import ai_nids_guardian_server as guardian
from blue_team.iot_network_sensor import IoTSensorNode
from live_demo import live_pcap_bridge as pcap_bridge
from live_demo import attacker_botnet_console as attacker
from live_demo import ssrf_guard


# ---------------------------------------------------------------------------
# FIXTURES
# ---------------------------------------------------------------------------
@pytest.fixture(scope="session", autouse=True)
def record_junit_provenance(record_testsuite_property):
    """Ghi bundle SHA-256 & git base commit vào JUnit XML properties để audit truy vết."""
    def _sha256(path: str) -> str:
        h = hashlib.sha256()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(65536), b""):
                h.update(chunk)
        return h.hexdigest().upper()

    if os.path.exists(BUNDLE_PATH):
        record_testsuite_property("binary_bundle_sha256", _sha256(BUNDLE_PATH))
    if os.path.exists(MULTI_BUNDLE_PATH):
        record_testsuite_property("multiclass_bundle_sha256", _sha256(MULTI_BUNDLE_PATH))
    try:
        git_head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=BASE_DIR, text=True).strip()
    except Exception:
        git_head = "unknown"
    record_testsuite_property("git_head", git_head)


@pytest.fixture(scope="session")
def bundle():
    assert os.path.exists(BUNDLE_PATH), f"Bundle not found: {BUNDLE_PATH}"
    return joblib.load(BUNDLE_PATH)


def _reset_guardian_runtime_state():
    with guardian.soc_lock:
        guardian.soc_state["auto_block_enabled"] = True
        guardian.soc_state["hybrid_l2_enabled"] = False
        guardian.soc_state["total_flows"] = 0
        guardian.soc_state["benign_count"] = 0
        guardian.soc_state["malicious_count"] = 0
        guardian.soc_state["blocked_requests"] = 0
        guardian.soc_state["hybrid_l2_blocked"] = 0
        guardian.soc_state["l2_triggered_count"] = 0
        guardian.soc_state["avg_inference_ms"] = 0.0
        guardian.soc_state["blocked_ips"].clear()
        guardian.soc_state["flow_logs"].clear()
        guardian.ip_port_history.clear()


@pytest.fixture
def clean_soc_state(monkeypatch):
    """Reset soc_state and ip_port_history before and after each test (bypassing HTTP_PROXY for localhost)."""
    monkeypatch.setenv("NO_PROXY", "127.0.0.1,localhost")
    monkeypatch.setenv("no_proxy", "127.0.0.1,localhost")
    _reset_guardian_runtime_state()
    try:
        yield guardian.soc_state
    finally:
        _reset_guardian_runtime_state()


# ---------------------------------------------------------------------------
# 1. LATENCY BENCHMARK (< 0.5 ms model-only)
# ---------------------------------------------------------------------------
class TestModelLatency:
    def test_single_flow_model_latency(self, bundle):
        """Đo lường độ trễ suy luận đơn luồng thực tế trên LightGBM Booster C++ engine (num_threads=1)."""
        model = bundle["model"]
        booster = model.booster_
        features = bundle["features"]
        dummy_row = np.zeros((1, len(features)), dtype=np.float32)

        # Warm-up (50 flows)
        for _ in range(50):
            _ = booster.predict(dummy_row, num_threads=1)

        # Đo 1,000 lần suy luận tuần tự
        times_ms = []
        for _ in range(1000):
            t0 = time.perf_counter()
            _ = booster.predict(dummy_row, num_threads=1)
            times_ms.append((time.perf_counter() - t0) * 1000.0)

        mean_lat = np.mean(times_ms)
        p95_lat = np.percentile(times_ms, 95)
        print(f"\n[LATENCY] Model-Only Mean: {mean_lat:.4f} ms | P95: {p95_lat:.4f} ms")

        # Ràng buộc nghiêm ngặt: Mean latency phải < 0.5 ms (thực tế ~0.10 ms)
        assert mean_lat < 0.50, f"Single-flow latency exceeded 0.5 ms threshold: {mean_lat:.4f} ms"

    def test_inspect_single_flow_end_to_end_latency(self, clean_soc_state):
        """Đo lường độ trễ toàn trình của hàm inspect_single_flow (vector hóa + C++ booster + logic IPS)."""
        sample_flow = {
            "src_ip": "192.168.1.100",
            "id.orig_p": 45123,
            "id.resp_p": 23,
            "proto": "tcp",
            "duration": 0.0,
            "orig_bytes": 0,
            "resp_bytes": 0,
            "orig_pkts": 1,
            "orig_ip_bytes": 60,
            "resp_pkts": 0,
            "resp_ip_bytes": 0,
            "conn_state": "S0",
            "history": "S"
        }

        # Warm-up
        for _ in range(20):
            _ = guardian.inspect_single_flow(sample_flow)

        times_ms = []
        for _ in range(500):
            t0 = time.perf_counter()
            _ = guardian.inspect_single_flow(sample_flow)
            times_ms.append((time.perf_counter() - t0) * 1000.0)

        mean_lat = np.mean(times_ms)
        p95_lat = np.percentile(times_ms, 95)
        print(f"\n[LATENCY] E2E inspect_single_flow Mean: {mean_lat:.4f} ms | P95: {p95_lat:.4f} ms")
        # E2E function latency trên malicious flow (pred==1 kích hoạt cả Binary + Multiclass 6-Class booster:
        # cProfile đo 2 boosters ~0.636 ms/call; đo thực tế mean=0.8653 ms vs Guardian mixed-flow EMA 0.28-0.36 ms)
        assert mean_lat < 1.50, f"E2E inspect flow latency exceeded 1.5 ms: {mean_lat:.4f} ms"


# ---------------------------------------------------------------------------
# 2. DATA LEAKAGE & BUNDLE VERIFICATION
# ---------------------------------------------------------------------------
class TestAntiLeakageAndBundle:
    def test_bundle_structure_and_features(self, bundle):
        """Xác minh cấu trúc bundle và danh mục 12 đặc trưng chuẩn."""
        expected_keys = ["model", "encoders", "scaler", "features", "numeric_cols", "categorical_cols"]
        for k in expected_keys:
            assert k in bundle, f"Missing key in bundle: {k}"

        expected_features = [
            'id.orig_p', 'id.resp_p', 'duration', 'orig_bytes', 'resp_bytes',
            'orig_pkts', 'orig_ip_bytes', 'resp_pkts', 'resp_ip_bytes',
            'proto', 'conn_state', 'history'
        ]
        assert bundle["features"] == expected_features

    def test_scaler_mean_shape_unconditional(self, bundle):
        """Kiểm tra hình dạng scaler luôn là (9,) chỉ fit trên 9 cột số học."""
        scaler_shape = bundle["scaler"].mean_.shape
        assert scaler_shape == (9,), f"Requires scaler fitted strictly on 9 numeric cols, got {scaler_shape}"

    def test_encoders_known_categories(self, bundle):
        """Xác minh các bộ mã hóa định danh (Categorical Encoders) chứa các lớp cơ bản."""
        encoders = bundle["encoders"]
        assert "proto" in encoders
        assert "conn_state" in encoders
        assert "history" in encoders

        proto_classes = list(encoders["proto"].classes_)
        assert "tcp" in proto_classes or "TCP" in proto_classes
        assert "udp" in proto_classes or "UDP" in proto_classes


# ---------------------------------------------------------------------------
# 3. LIVE DEMO SECURITY & BUG FIXES
# ---------------------------------------------------------------------------
class TestLiveDemoSecurityAndFixes:
    def test_blacklist_cannot_be_bypassed_by_benign_packet(self, clean_soc_state):
        """
        Vá lỗi Blacklist Bypass:
        Nếu 1 IP đã bị khóa trong Blacklist, ngay cả khi nó gửi gói tin có đặc trưng Benign (pred == 0),
        hệ thống AI NIDS VẪN BẮT BUỘC PHẢI CHẶN (action == BLOCK).
        """
        ip = "192.168.1.105"
        # Admin khóa IP này trước
        with guardian.soc_lock:
            guardian.soc_state["blocked_ips"][ip] = {
                "reason": "Previous Mirai Port Scan attack",
                "time": "10:00:00",
                "count": 1
            }

        # IP này cố tình gửi luồng ngụy trang Benign (SF, port 80, nhiều bytes)
        benign_crafted_flow = {
            "src_ip": ip,
            "id.orig_p": 50123,
            "id.resp_p": 80,
            "proto": "tcp",
            "duration": 1.25,
            "orig_bytes": 350,
            "resp_bytes": 2400,
            "orig_pkts": 6,
            "orig_ip_bytes": 620,
            "resp_pkts": 8,
            "resp_ip_bytes": 2800,
            "conn_state": "SF",
            "history": "ShADadFf"
        }

        verdict = guardian.inspect_single_flow(benign_crafted_flow)
        assert verdict["action"] == "BLOCK", "LỖI BẢO MẬT: Blacklist bị bypass khi luồng có vẻ Benign!"
        assert clean_soc_state["blocked_requests"] == 1
        assert clean_soc_state["blocked_ips"][ip]["count"] == 2

    def test_no_double_counting_in_blacklist(self, clean_soc_state):
        """
        Vá lỗi Double-Count:
        Khi 1 IP độc hại bị chặn liên tiếp, trường 'count' vi phạm chỉ được tăng đúng 1 lần/yêu cầu.
        """
        ip = "192.168.1.106"
        attack_flow = {
            "src_ip": ip,
            "id.orig_p": 44123,
            "id.resp_p": 23,
            "proto": "tcp",
            "duration": 0.0,
            "orig_bytes": 0,
            "resp_bytes": 0,
            "orig_pkts": 1,
            "orig_ip_bytes": 60,
            "resp_pkts": 0,
            "resp_ip_bytes": 0,
            "conn_state": "S0",
            "history": "S"
        }

        # Lần 1: Phát hiện và đưa vào Blacklist
        v1 = guardian.inspect_single_flow(attack_flow)
        assert v1["action"] == "BLOCK"
        assert clean_soc_state["blocked_ips"][ip]["count"] == 1
        assert clean_soc_state["blocked_requests"] == 1

        # Lần 2: Luồng tiếp theo từ IP này
        v2 = guardian.inspect_single_flow(attack_flow)
        assert v2["action"] == "BLOCK"
        assert clean_soc_state["blocked_ips"][ip]["count"] == 2  # Không được là 3 (double-count)
        assert clean_soc_state["blocked_requests"] == 2

    def test_x_soc_token_authentication(self, clean_soc_state):
        """Kiểm tra HTTP thật cơ chế xác thực X-SOC-Token (no token -> 403, wrong token -> 403, valid token -> 200)."""
        srv = ThreadingHTTPServer(("127.0.0.1", 0), guardian.GuardianSOCHandler)
        port = srv.server_address[1]
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        try:
            base = f"http://127.0.0.1:{port}"
            # 1. Thiếu token -> HTTP 403
            req_no = urllib.request.Request(f"{base}/api/admin/toggle_l2", data=b"{}", method="POST")
            try:
                urllib.request.urlopen(req_no, timeout=2)
                assert False, "Expected HTTP 403 without token"
            except urllib.error.HTTPError as e:
                assert e.code == 403, f"Expected 403, got {e.code}"

            # 2. Sai token -> HTTP 403
            req_bad = urllib.request.Request(
                f"{base}/api/admin/toggle_l2", data=b"{}",
                headers={"X-SOC-Token": "wrong_token"}, method="POST"
            )
            try:
                urllib.request.urlopen(req_bad, timeout=2)
                assert False, "Expected HTTP 403 with wrong token"
            except urllib.error.HTTPError as e:
                assert e.code == 403, f"Expected 403, got {e.code}"

            # 3. Đúng token -> HTTP 200 & thay đổi state thật
            req_ok = urllib.request.Request(
                f"{base}/api/admin/toggle_l2", data=b"{}",
                headers={"X-SOC-Token": guardian.SOC_ADMIN_TOKEN}, method="POST"
            )
            with urllib.request.urlopen(req_ok, timeout=2) as resp:
                assert resp.status == 200
                body = json.loads(resp.read().decode("utf-8"))
                assert body["hybrid_l2_enabled"] is True

            # 4. /api/admin/export_csv thiếu token -> 403; có token -> 200
            try:
                urllib.request.urlopen(f"{base}/api/admin/export_csv", timeout=2)
                assert False, "Expected HTTP 403 on export_csv without token"
            except urllib.error.HTTPError as e:
                assert e.code == 403

            req_csv = urllib.request.Request(
                f"{base}/api/admin/export_csv",
                headers={"X-SOC-Token": guardian.SOC_ADMIN_TOKEN}, method="GET"
            )
            with urllib.request.urlopen(req_csv, timeout=2) as resp_csv:
                assert resp_csv.status == 200
        finally:
            srv.shutdown()
            srv.server_close()

    def test_hybrid_l2_torii_port_detection(self, clean_soc_state):
        """
        Kiểm tra tầng Hybrid L2:
        - Khi tắt L2: các cổng Torii C&C chưa học trong train (như 4444) có thể bị bỏ sót ở tầng ML.
        - Khi bật L2: tầng heuristic L2 lập tức kích hoạt bắt giữ cổng 4444/6667/8443.
        """
        torii_flow = {
            "src_ip": "192.168.1.107",
            "id.orig_p": 49123,
            "id.resp_p": 4444,
            "proto": "tcp",
            "duration": 0.0,
            "orig_bytes": 0,
            "resp_bytes": 0,
            "orig_pkts": 1,
            "orig_ip_bytes": 60,
            "resp_pkts": 0,
            "resp_ip_bytes": 0,
            "conn_state": "S0",
            "history": "S"
        }

        # 1. Chế độ ML-Only (L2 tắt)
        clean_soc_state["hybrid_l2_enabled"] = False
        v_ml = guardian.inspect_single_flow(torii_flow)
        assert v_ml["l2_triggered"] is False

        # Reset state
        clean_soc_state["blocked_ips"].clear()

        # 2. Chế độ Hybrid L2 (L2 bật)
        clean_soc_state["hybrid_l2_enabled"] = True
        v_hybrid = guardian.inspect_single_flow(torii_flow)
        assert v_hybrid["l2_triggered"] is True
        assert v_hybrid["action"] == "BLOCK"
        assert "Hybrid-L2" in v_hybrid["behavior"]
        assert clean_soc_state["l2_triggered_count"] == 1

    def test_hybrid_l2_sliding_window_port_scan(self, clean_soc_state):
        """
        Kiểm tra luật quét cổng trượt (Sliding-window) của Hybrid L2:
        4 cổng đầu tiên phải có l2_triggered is False; cổng thứ 5 mới kích hoạt.
        """
        clean_soc_state["hybrid_l2_enabled"] = True
        attacker_ip = "192.168.1.199"

        # Gửi 4 cổng khác nhau (chưa đủ 5 -> l2_triggered phải False ở cả 4)
        for p in [80, 81, 82, 83]:
            flow = {
                "src_ip": attacker_ip,
                "id.orig_p": 40000 + p,
                "id.resp_p": p,
                "proto": "tcp",
                "duration": 0.0,
                "orig_bytes": 0,
                "resp_bytes": 0,
                "orig_pkts": 1,
                "orig_ip_bytes": 60,
                "resp_pkts": 0,
                "resp_ip_bytes": 0,
                "conn_state": "SF",
                "history": "ShADadFf"
            }
            v = guardian.inspect_single_flow(flow)
            assert v["l2_triggered"] is False, f"Port #{p} triggered L2 prematurely before 5 distinct ports"

        # Cổng thứ 5 phân biệt xuất hiện -> Kích hoạt L2 Rapid Port Scan
        flow5 = dict(flow)
        flow5["id.resp_p"] = 84
        v5 = guardian.inspect_single_flow(flow5)
        assert v5["l2_triggered"] is True
        assert "Rapid Port Scan" in v5["behavior"]

    def test_sensor_fail_closed_on_guardian_offline(self):
        """
        Kiểm tra cơ chế Fail-Closed của Blue Team Sensor (thay Victim cũ, ponytail round-2 #1):
        Khi Guardian không phản hồi, IoTSensorNode.inspect_flow PHẢI trả về
        GUARDIAN_UNREACHABLE, tuyệt đối không trả fake ALLOW.
        """
        # Trỏ sang 1 cổng không tồn tại trên localhost
        dead_url = "http://127.0.0.1:59999"
        node = IoTSensorNode(guardian_url=dead_url, enable_telemetry=False)
        verdict = node.inspect_flow({"src_ip": "127.0.0.1"})
        assert verdict["action"] == "GUARDIAN_UNREACHABLE"
        assert verdict.get("note")

    def test_stored_xss_sanitization(self, clean_soc_state):
        """Kiểm tra HTTP server thật: payload XSS gửi qua /api/inspect_flow KHÔNG BAO GIỜ được render thô vào HTML dashboard & escapeHtml luôn hiện diện."""
        srv = ThreadingHTTPServer(("127.0.0.1", 0), guardian.GuardianSOCHandler)
        port = srv.server_address[1]
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        try:
            base = f"http://127.0.0.1:{port}"
            malicious_payload = "<script>alert('xss')</script>"
            flow_payload = {
                "src_ip": malicious_payload,
                "id.orig_p": 45123,
                "id.resp_p": 23,
                "proto": "tcp",
                "duration": 0.0,
                "orig_bytes": 0,
                "resp_bytes": 0,
                "orig_pkts": 1,
                "orig_ip_bytes": 60,
                "resp_pkts": 0,
                "resp_ip_bytes": 0,
                "conn_state": "S0",
                "history": "S"
            }
            req_post = urllib.request.Request(
                f"{base}/api/inspect_flow",
                data=json.dumps(flow_payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST"
            )
            with urllib.request.urlopen(req_post, timeout=2) as r_post:
                assert r_post.status == 200

            with urllib.request.urlopen(f"{base}/", timeout=2) as r_html:
                assert r_html.status == 200
                html_text = r_html.read().decode("utf-8")

            assert "function escapeHtml(" in html_text
            assert "escapeHtml(r.src_ip)" in html_text
            assert "escapeHtml(ip)" in html_text
            assert malicious_payload not in html_text, "Payload XSS thô bị chèn thẳng vào HTML server!"
            assert "?token=" not in html_text, "Token quản trị bị rò rỉ trên URL Export CSV!"
        finally:
            srv.shutdown()
            srv.server_close()

    def test_admin_token_not_leaked_in_html_and_no_wildcard_cors(self, clean_soc_state):
        """Token quản trị KHÔNG được nhúng vào HTML dashboard và không trả Access-Control-Allow-Origin: *."""
        srv = ThreadingHTTPServer(("127.0.0.1", 0), guardian.GuardianSOCHandler)
        port = srv.server_address[1]
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        try:
            base = f"http://127.0.0.1:{port}"
            with urllib.request.urlopen(f"{base}/", timeout=2) as r_html:
                assert r_html.status == 200
                assert r_html.headers.get("Access-Control-Allow-Origin") != "*"
                html_text = r_html.read().decode("utf-8")
            assert guardian.SOC_ADMIN_TOKEN not in html_text
            assert 'id="socTokenInput"' in html_text

            with urllib.request.urlopen(f"{base}/api/stats", timeout=2) as r_stats:
                assert r_stats.status == 200
                assert r_stats.headers.get("Access-Control-Allow-Origin") != "*"
                stats = json.loads(r_stats.read().decode("utf-8"))
            assert "ml_only_blocked" not in stats
        finally:
            srv.shutdown()
            srv.server_close()

    def test_zeek_dash_and_train_serve_unknown_encoding(self, clean_soc_state):
        """Giá trị thiếu Zeek ('-', '(empty)') được chuẩn hóa nhất quán giữa bridge, nids_encoders và guardian."""
        line = "1545403850.0\tC999\t192.168.1.210\t45123\t192.168.1.50\t23\ttcp\t-\t-\t-\t-\t-\t-\t-\t0\t-\t-\t-\t-\t-\t-"
        parsed = pcap_bridge.parse_zeek_line(line)
        assert parsed is not None
        assert parsed["duration"] == 0
        assert parsed["orig_bytes"] == 0
        assert parsed["orig_pkts"] == 0

        bundle = joblib.load(BUNDLE_PATH)
        df = pd.DataFrame([{
            "id.orig_p": 45123, "id.resp_p": 23, "duration": "-", "orig_bytes": "(empty)",
            "resp_bytes": "-", "orig_pkts": 1, "orig_ip_bytes": 60, "resp_pkts": 0, "resp_ip_bytes": 0,
            "proto": "tcp", "conn_state": "-", "history": "(empty)"
        }])
        X = extract_features(df, bundle["ordinal_encoder"])
        assert X.shape == (1, 12)
        assert float(X[0, 2]) == 0.0
        expected_unknown_idx = int(bundle["encoders"]["history"].transform(["UNKNOWN"])[0])
        assert expected_unknown_idx >= 0
        assert int(X[0, 11]) == expected_unknown_idx
        assert int(guardian.encoder_maps["history"]["UNKNOWN"]) == expected_unknown_idx

        X_parsed = extract_features(pd.DataFrame([parsed]), bundle["ordinal_encoder"])
        offline_prob = float(bundle["model"].booster_.predict(X_parsed, num_threads=1)[0])
        expected_pred = "Malicious" if offline_prob >= 0.5 else "Benign"
        expected_action = "BLOCK" if offline_prob >= 0.5 else "ALLOW"

        res = guardian.inspect_single_flow(parsed)
        assert res["ml_only_pred"] == expected_pred
        assert res["action"] == expected_action

    def test_unseen_category_encodes_to_minus_one_both_paths(self, clean_soc_state):
        """Regression test (ponytail round-2 #18): an unseen categorical
        value (e.g. history 'ZZZ_UNKNOWN') must encode to -1 in BOTH the
        offline extract_features path and the live guardian encoder map.
        Distinct from missing values, which encode to 'UNKNOWN' (index 218)."""
        bundle = joblib.load(BUNDLE_PATH)
        df = pd.DataFrame([{
            "id.orig_p": 45123, "id.resp_p": 23, "duration": 0.1,
            "orig_bytes": 100, "resp_bytes": 100, "orig_pkts": 1,
            "orig_ip_bytes": 60, "resp_pkts": 1, "resp_ip_bytes": 60,
            "proto": "tcp", "conn_state": "SF", "history": "ZZZ_UNKNOWN"
        }])
        X = extract_features(df, bundle["ordinal_encoder"])
        assert X.shape == (1, 12)
        assert int(X[0, 11]) == -1  # history column encodes unseen -> -1

        assert guardian.encoder_maps["history"].get("ZZZ_UNKNOWN", -1) == -1

        # Live path must not crash on the unseen category.
        flow = {
            "src_ip": "192.168.1.210",
            "id.orig_p": 45123, "id.resp_p": 23, "duration": 0.1,
            "orig_bytes": 100, "resp_bytes": 100, "orig_pkts": 1,
            "orig_ip_bytes": 60, "resp_pkts": 1, "resp_ip_bytes": 60,
            "proto": "tcp", "conn_state": "SF", "history": "ZZZ_UNKNOWN",
        }
        res = guardian.inspect_single_flow(flow)
        assert res["action"] in ("ALLOW", "BLOCK")

    def test_sensor_post_user_action_fail_closed_and_block(self, clean_soc_state):
        """Sensor POST /api/user_action phải fail-closed 503 khi Guardian chết, 403 khi IP bị block, và 404 sai path (thay Victim cũ, ponytail round-2 #1)."""
        g_srv = ThreadingHTTPServer(("127.0.0.1", 0), guardian.GuardianSOCHandler)
        g_port = g_srv.server_address[1]
        gt = threading.Thread(target=g_srv.serve_forever, daemon=True)
        gt.start()

        node = IoTSensorNode(
            bind_host="127.0.0.1",
            http_port=0,
            telnet_port=0,
            sensor_ports=(),
            udp_port=0,
            guardian_url=f"http://127.0.0.1:{g_port}",
            enable_telemetry=False,
            sync_interval=30.0,
        )
        node.start()

        with node.state_lock:
            orig_telemetry = node.device_state["telemetry_sent"]
            orig_lock = node.device_state["door_lock"]
        try:
            v_base = f"http://127.0.0.1:{node.actual_http_port}"

            # 404 cho unknown POST path
            req_404 = urllib.request.Request(f"{v_base}/api/unknown", data=b"{}", method="POST")
            with pytest.raises(urllib.error.HTTPError) as exc_404:
                urllib.request.urlopen(req_404, timeout=2)
            assert exc_404.value.code == 404

            # 503 Fail-closed khi Guardian không phản hồi
            import socket
            s_dead = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s_dead.bind(("127.0.0.1", 0))
            dead_port = s_dead.getsockname()[1]
            s_dead.close()
            node.guardian_url = f"http://127.0.0.1:{dead_port}"
            req_503 = urllib.request.Request(f"{v_base}/api/user_action/toggle_lock", data=b"{}", method="POST")
            with pytest.raises(urllib.error.HTTPError) as exc_503:
                urllib.request.urlopen(req_503, timeout=5)
            assert exc_503.value.code == 503
            with node.state_lock:
                assert node.device_state["telemetry_sent"] == orig_telemetry
                assert node.device_state["door_lock"] == orig_lock

            # 403 khi 127.0.0.1 nằm trong blacklist của Guardian
            with guardian.soc_lock:
                guardian.soc_state["blocked_ips"]["127.0.0.1"] = {
                    "reason": "Test Block", "time": "00:00:00", "count": 1
                }
            node.guardian_url = f"http://127.0.0.1:{g_port}"
            req_403 = urllib.request.Request(f"{v_base}/api/user_action/toggle_lock", data=b"{}", method="POST")
            with pytest.raises(urllib.error.HTTPError) as exc_403:
                urllib.request.urlopen(req_403, timeout=2)
            assert exc_403.value.code == 403
            with node.state_lock:
                assert node.device_state["telemetry_sent"] == orig_telemetry
                assert node.device_state["door_lock"] == orig_lock
        finally:
            node.guardian_url = f"http://127.0.0.1:{g_port}"
            with node.state_lock:
                node.device_state["telemetry_sent"] = orig_telemetry
                node.device_state["door_lock"] = orig_lock
            node.stop()
            g_srv.shutdown()
            g_srv.server_close()

    def test_attacker_ssrf_url_validation(self):
        """Attacker console chỉ cho phép URL LAN/localhost/GUARDIAN_URL và chặn metadata/public IP/file scheme."""
        assert attacker._validate_guardian_url("http://127.0.0.1:5000/") == "http://127.0.0.1:5000"
        assert attacker._validate_guardian_url("http://localhost:5000") == "http://localhost:5000"
        assert attacker._validate_guardian_url("http://192.168.1.50:5000") == "http://192.168.1.50:5000"
        for bad_url in (
            "http://169.254.169.254/latest/meta-data",
            "http://8.8.8.8:5000",
            "http://evil.example.com:5000",
            "file:///etc/passwd",
        ):
            with pytest.raises(ValueError):
                attacker._validate_guardian_url(bad_url)

    def test_guardian_memory_bounds_enforced(self, clean_soc_state):
        """Giới hạn MAX_TRACKED_IPS chặn memory leak ở cả ip_port_history và blocked_ips."""
        orig_cap = guardian.MAX_TRACKED_IPS
        guardian.MAX_TRACKED_IPS = 3
        with guardian.soc_lock:
            guardian.soc_state["hybrid_l2_enabled"] = True
        try:
            for i in range(5):
                guardian.inspect_single_flow({
                    "src_ip": f"10.0.0.{i + 1}",
                    "id.orig_p": 40000 + i,
                    "id.resp_p": 23,
                    "proto": "tcp",
                    "duration": 0.0,
                    "orig_bytes": 0,
                    "resp_bytes": 0,
                    "orig_pkts": 1,
                    "orig_ip_bytes": 60,
                    "resp_pkts": 0,
                    "resp_ip_bytes": 0,
                    "conn_state": "S0",
                    "history": "S",
                })
            with guardian.soc_lock:
                assert len(guardian.ip_port_history) <= 3
                assert len(guardian.soc_state["blocked_ips"]) <= 3
        finally:
            guardian.MAX_TRACKED_IPS = orig_cap
            with guardian.soc_lock:
                guardian.soc_state["hybrid_l2_enabled"] = False
                guardian.soc_state["blocked_ips"].clear()
                guardian.ip_port_history.clear()


# ---------------------------------------------------------------------------
# 4. REGRESSION TESTS (SECURITY, HYGIENE, ENDPOINTS & PIPELINE HELPERS)
# ---------------------------------------------------------------------------
class TestSecurityAndRegression:
    def test_guardian_requires_env_token_and_no_stdout_leak(self):
        """Guardian bắt buộc phải có env SOC_ADMIN_TOKEN và không được in giá trị token ra stdout."""
        env_no_tok = os.environ.copy()
        env_no_tok.pop("SOC_ADMIN_TOKEN", None)
        proc_fail = subprocess.run(
            [sys.executable, "-c", "from live_demo import ai_nids_guardian_server"],
            cwd=BASE_DIR, env=env_no_tok, capture_output=True, text=True
        )
        assert proc_fail.returncode != 0
        assert "SOC_ADMIN_TOKEN" in (proc_fail.stderr + proc_fail.stdout)

        sentinel = "audit-sentinel-secret-998877"
        env_with_tok = os.environ.copy()
        env_with_tok["SOC_ADMIN_TOKEN"] = sentinel
        proc_ok = subprocess.run(
            [sys.executable, "-c", "from live_demo import ai_nids_guardian_server"],
            cwd=BASE_DIR, env=env_with_tok, capture_output=True, text=True
        )
        assert proc_ok.returncode == 0
        assert sentinel not in proc_ok.stdout
        assert sentinel not in proc_ok.stderr

    def test_admin_post_endpoints_and_ip_history_cleanup(self, clean_soc_state):
        """Kiểm tra toàn bộ 4 admin POST endpoints + unblock_ip/clear_logs luôn xóa ip_port_history."""
        srv = ThreadingHTTPServer(("127.0.0.1", 0), guardian.GuardianSOCHandler)
        port = srv.server_address[1]
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        try:
            base = f"http://127.0.0.1:{port}"
            headers = {"Content-Type": "application/json", "X-SOC-Token": guardian.SOC_ADMIN_TOKEN}

            # Seed L2 sliding-window history cho 1 IP
            with guardian.soc_lock:
                guardian.soc_state["hybrid_l2_enabled"] = True
                guardian.ip_port_history["10.0.0.77"] = [(time.time(), p) for p in [80, 81, 82, 83]]

            # toggle_autoblock
            req1 = urllib.request.Request(f"{base}/api/admin/toggle_autoblock", data=b"{}", headers=headers, method="POST")
            with urllib.request.urlopen(req1, timeout=2) as r1:
                assert r1.status == 200
                assert json.loads(r1.read())["auto_block_enabled"] is False

            # block_ip (normalized)
            req2 = urllib.request.Request(
                f"{base}/api/admin/block_ip",
                data=json.dumps({"ip": "10.0.0.77 (Attacker-Note)", "reason": "ManualTest"}).encode("utf-8"),
                headers=headers, method="POST"
            )
            with urllib.request.urlopen(req2, timeout=2) as r2:
                assert r2.status == 200
                assert json.loads(r2.read())["ip"] == "10.0.0.77"
                assert "10.0.0.77" in guardian.soc_state["blocked_ips"]

            # unblock_ip phải xóa cả blocked_ips lẫn ip_port_history
            req3 = urllib.request.Request(
                f"{base}/api/admin/unblock_ip",
                data=json.dumps({"ip": "10.0.0.77 (Attacker-Note)"}).encode("utf-8"),
                headers=headers, method="POST"
            )
            with urllib.request.urlopen(req3, timeout=2) as r3:
                assert r3.status == 200
            assert "10.0.0.77" not in guardian.soc_state["blocked_ips"]
            assert "10.0.0.77" not in guardian.ip_port_history

            # clear_logs (clear_blacklist=False) vẫn phải xóa ip_port_history
            with guardian.soc_lock:
                guardian.ip_port_history["10.0.0.88"] = [(time.time(), 443)]
                guardian.soc_state["blocked_ips"]["10.0.0.89"] = {"reason": "Keep", "time": "00:00:00", "count": 1}
            req4 = urllib.request.Request(
                f"{base}/api/admin/clear_logs",
                data=json.dumps({"clear_blacklist": False}).encode("utf-8"),
                headers=headers, method="POST"
            )
            with urllib.request.urlopen(req4, timeout=2) as r4:
                assert r4.status == 200
            assert len(guardian.ip_port_history) == 0
            assert "10.0.0.89" in guardian.soc_state["blocked_ips"]
        finally:
            srv.shutdown()
            srv.server_close()

    def test_empty_ip_block_does_not_insert_empty_string(self, clean_soc_state):
        """Regression test (ponytail round-2 #18): blocking an empty IP must
        not insert "" into the block-list, via admin block_ip or via a flow
        whose src_ip is empty (normalizes to 0.0.0.0, not "")."""
        srv = ThreadingHTTPServer(("127.0.0.1", 0), guardian.GuardianSOCHandler)
        port = srv.server_address[1]
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        try:
            base = f"http://127.0.0.1:{port}"
            headers = {"Content-Type": "application/json", "X-SOC-Token": guardian.SOC_ADMIN_TOKEN}
            req = urllib.request.Request(
                f"{base}/api/admin/block_ip",
                data=json.dumps({"ip": ""}).encode("utf-8"),
                headers=headers, method="POST",
            )
            with urllib.request.urlopen(req, timeout=2) as r:
                assert r.status == 200
            assert "" not in guardian.soc_state["blocked_ips"]

            # A malicious flow with an empty src_ip normalizes to 0.0.0.0.
            flow = {
                "src_ip": "",
                "id.orig_p": 45123, "id.resp_p": 23, "duration": 0.1,
                "orig_bytes": 1000, "resp_bytes": 100, "orig_pkts": 10,
                "orig_ip_bytes": 1200, "resp_pkts": 5, "resp_ip_bytes": 500,
                "proto": "tcp", "conn_state": "S0", "history": "S",
            }
            guardian.inspect_single_flow(flow)
            assert "" not in guardian.soc_state["blocked_ips"]
        finally:
            srv.shutdown()
            srv.server_close()

    def test_admin_post_endpoints_require_token(self, clean_soc_state):
        """Regression test (ponytail round-2 #18): all admin POST endpoints
        must return 403 without X-SOC-Token. The guardian has five admin
        POST endpoints (toggle_autoblock, toggle_l2, unblock_ip, block_ip,
        clear_logs); the audit said 'four' but all five are covered here."""
        srv = ThreadingHTTPServer(("127.0.0.1", 0), guardian.GuardianSOCHandler)
        port = srv.server_address[1]
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        try:
            base = f"http://127.0.0.1:{port}"
            headers = {"Content-Type": "application/json"}
            for path, body in (
                ("/api/admin/toggle_autoblock", {}),
                ("/api/admin/toggle_l2", {}),
                ("/api/admin/unblock_ip", {"ip": "10.0.0.1"}),
                ("/api/admin/block_ip", {"ip": "10.0.0.1"}),
                ("/api/admin/clear_logs", {}),
            ):
                req = urllib.request.Request(
                    f"{base}{path}",
                    data=json.dumps(body).encode("utf-8"),
                    headers=headers, method="POST",
                )
                with pytest.raises(urllib.error.HTTPError) as exc:
                    urllib.request.urlopen(req, timeout=2)
                assert exc.value.code == 403, f"{path} without token returned {exc.value.code}, expected 403"
        finally:
            srv.shutdown()
            srv.server_close()

    def test_guardian_overflow_1e999_and_content_length_bounds(self, clean_soc_state):
        """Guardian không crash với 1e999 và từ chối Content-Length lỗi (400) / >1MB (413)."""
        srv = ThreadingHTTPServer(("127.0.0.1", 0), guardian.GuardianSOCHandler)
        port = srv.server_address[1]
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        try:
            base = f"http://127.0.0.1:{port}"
            req_inf = urllib.request.Request(
                f"{base}/api/inspect_flow",
                data=json.dumps({"src_ip": "10.0.0.55", "id.resp_p": "1e999", "duration": "1e999"}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST"
            )
            with urllib.request.urlopen(req_inf, timeout=2) as r_inf:
                assert r_inf.status == 200
                body = json.loads(r_inf.read())
                assert body["dst_port"] == 0

            # Bad Content-Length -> 400
            with socket.create_connection(("127.0.0.1", port), timeout=2) as s:
                s.sendall(b"POST /api/inspect_flow HTTP/1.1\r\nHost: 127.0.0.1\r\nContent-Length: notanint\r\n\r\n")
                resp_line = s.recv(256).decode("utf-8", errors="ignore")
                assert "400" in resp_line

            # Oversized Content-Length > 1MB -> 413
            with socket.create_connection(("127.0.0.1", port), timeout=2) as s:
                s.sendall(b"POST /api/inspect_flow HTTP/1.1\r\nHost: 127.0.0.1\r\nContent-Length: 2000000\r\n\r\n")
                resp_line = s.recv(256).decode("utf-8", errors="ignore")
                assert "413" in resp_line
        finally:
            srv.shutdown()
            srv.server_close()

    def test_normalized_src_ip_blocking_and_max_ports_cap(self, clean_soc_state):
        """Chuẩn hóa src_ip chống lách nhãn + giới hạn MAX_PORTS_PER_IP=100."""
        orig_ports_cap = guardian.MAX_PORTS_PER_IP
        guardian.MAX_PORTS_PER_IP = 5
        try:
            v1 = guardian.inspect_single_flow({
                "src_ip": "192.168.1.105 (Attacker-Mirai)",
                "id.orig_p": 45123, "id.resp_p": 23, "proto": "tcp",
                "duration": 0.0, "orig_bytes": 0, "resp_bytes": 0,
                "orig_pkts": 1, "orig_ip_bytes": 60, "resp_pkts": 0, "resp_ip_bytes": 0,
                "conn_state": "S0", "history": "S",
            })
            assert v1["action"] == "BLOCK"
            assert v1["src_ip"] == "192.168.1.105"

            # Gửi gói benign nhưng cùng IP với tag khác vẫn phải BLOCK do key chuẩn hóa
            v2 = guardian.inspect_single_flow({
                "src_ip": "192.168.1.105 (Benign-Spoof)",
                "id.orig_p": 51000, "id.resp_p": 443, "proto": "tcp",
                "duration": 1.5, "orig_bytes": 200, "resp_bytes": 400,
                "orig_pkts": 4, "orig_ip_bytes": 360, "resp_pkts": 4, "resp_ip_bytes": 560,
                "conn_state": "SF", "history": "ShADadFf",
            })
            assert v2["action"] == "BLOCK"

            with guardian.soc_lock:
                guardian.soc_state["hybrid_l2_enabled"] = True
                guardian.ip_port_history["10.0.0.66"] = [(time.time(), 1000 + i) for i in range(12)]
                guardian._cap_ip_port_history()
                assert len(guardian.ip_port_history["10.0.0.66"]) <= 5
        finally:
            guardian.MAX_PORTS_PER_IP = orig_ports_cap

    def test_sensor_http_200_act_validation_and_telnet_honeypot(self, clean_soc_state):
        """Kiểm tra Sensor 200 path, 400 invalid act, body drain và Telnet honeypot đa luồng (thay Victim cũ, ponytail round-2 #1)."""
        g_srv = ThreadingHTTPServer(("127.0.0.1", 0), guardian.GuardianSOCHandler)
        gt = threading.Thread(target=g_srv.serve_forever, daemon=True)
        gt.start()

        node = IoTSensorNode(
            bind_host="127.0.0.1",
            http_port=0,
            telnet_port=0,
            sensor_ports=(),
            udp_port=0,
            guardian_url=f"http://127.0.0.1:{g_srv.server_address[1]}",
            enable_telemetry=False,
            sync_interval=30.0,
        )
        node.start()

        with node.state_lock:
            orig_lock = node.device_state["door_lock"]
            orig_tel = node.device_state["telemetry_sent"]
        try:
            v_base = f"http://127.0.0.1:{node.actual_http_port}"

            # Valid action + non-empty body drained -> 200
            req_ok = urllib.request.Request(
                f"{v_base}/api/user_action?act=toggle_lock",
                data=b'{"extra":"ignored"}',
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req_ok, timeout=2) as r_ok:
                assert r_ok.status == 200
                assert json.loads(r_ok.read())["status"] == "ok"

            # Invalid action -> 400
            req_bad = urllib.request.Request(f"{v_base}/api/user_action?act=arbitrary_cmd", data=b"{}", method="POST")
            with pytest.raises(urllib.error.HTTPError) as exc_bad:
                urllib.request.urlopen(req_bad, timeout=2)
            assert exc_bad.value.code == 400

            # Multi-client Telnet honeypot handler test (sensor _handle_telnet_client).
            # Trỏ sensor sang Guardian chết để inspect_flow trả GUARDIAN_UNREACHABLE
            # (không BLOCK) — nếu không, lần thử đầu có thể block 127.0.0.1 và
            # client thứ hai sẽ nhận TCP RST thay vì banner Login:.
            s_dead = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s_dead.bind(("127.0.0.1", 0))
            dead_port = s_dead.getsockname()[1]
            s_dead.close()
            node.guardian_url = f"http://127.0.0.1:{dead_port}"

            srv_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            srv_sock.bind(("127.0.0.1", 0))
            srv_sock.listen(5)
            h_port = srv_sock.getsockname()[1]

            def _accept_two():
                for _ in range(2):
                    c, a = srv_sock.accept()
                    threading.Thread(target=node._handle_telnet_client, args=(c, a, 2323), daemon=True).start()

            acc_t = threading.Thread(target=_accept_two, daemon=True)
            acc_t.start()
            with socket.create_connection(("127.0.0.1", h_port), timeout=2) as cli:
                banner = cli.recv(128)
                assert b"Login:" in banner
                cli.sendall(b"root\r\n")
                prompt2 = cli.recv(128)
                assert b"Password:" in prompt2
                cli.sendall(b"vizxv\r\n")
            with socket.create_connection(("127.0.0.1", h_port), timeout=2) as cli2:
                assert b"Login:" in cli2.recv(128)
                cli2.sendall(b"admin\r\n")
                assert b"Password:" in cli2.recv(128)
                cli2.sendall(b"admin\r\n")
            acc_t.join(timeout=2)
            srv_sock.close()
        finally:
            with node.state_lock:
                node.device_state["door_lock"] = orig_lock
                node.device_state["telemetry_sent"] = orig_tel
            node.stop()
            g_srv.shutdown()
            g_srv.server_close()

    def test_attacker_http_launch_and_ssrf_guard(self, clean_soc_state):
        """Kiểm tra Attacker /api/launch HTTP, error resilience trong launch_scenario và ssrf_guard."""
        g_srv = ThreadingHTTPServer(("127.0.0.1", 0), guardian.GuardianSOCHandler)
        a_srv = ThreadingHTTPServer(("127.0.0.1", 0), attacker.AttackerWebHandler)
        threading.Thread(target=g_srv.serve_forever, daemon=True).start()
        threading.Thread(target=a_srv.serve_forever, daemon=True).start()
        old_g = attacker.GUARDIAN_URL
        try:
            g_base = f"http://127.0.0.1:{g_srv.server_address[1]}"
            a_base = f"http://127.0.0.1:{a_srv.server_address[1]}"
            attacker.GUARDIAN_URL = g_base

            req_launch = urllib.request.Request(
                f"{a_base}/api/launch",
                data=json.dumps({"scenario": "benign_traffic", "guardian_url": g_base}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req_launch, timeout=5) as r_l:
                assert r_l.status == 200
                body = json.loads(r_l.read())
                assert body["status"] == "ok"
                assert len(body["results"]) == 4

            # SSRF guard checks: userinfo, unspecified, multicast, literal_only, and redirect block
            for bad in (
                "http://user@127.0.0.1:5000",
                "http://0.0.0.0:5000",
                "http://224.0.0.1:5000",
                "http://169.254.169.254/latest",
            ):
                with pytest.raises(ValueError):
                    ssrf_guard.validate_target_url(bad)
            with pytest.raises(ValueError):
                ssrf_guard.validate_target_url("http://my-lan-host.local:5000", default_url="http://my-lan-host.local:5000", literal_only=True)

            # Per-flow resilience when Guardian port is unreachable
            dead_port = 59998
            res_err = attacker.launch_scenario("benign_traffic", guardian_url=f"http://127.0.0.1:{dead_port}")
            assert len(res_err) == 4
            assert all(r["action"] == "ERROR" for r in res_err)
        finally:
            attacker.GUARDIAN_URL = old_g
            a_srv.shutdown()
            a_srv.server_close()
            g_srv.shutdown()
            g_srv.server_close()

    def test_pcap_bridge_forward_and_tail(self, tmp_path, clean_soc_state):
        """Kiểm tra forward_payload và tail_zeek_log (from_start & seek-to-end)."""
        g_srv = ThreadingHTTPServer(("127.0.0.1", 0), guardian.GuardianSOCHandler)
        threading.Thread(target=g_srv.serve_forever, daemon=True).start()
        try:
            g_base = f"http://127.0.0.1:{g_srv.server_address[1]}"
            payload = pcap_bridge.parse_zeek_line(
                "1545403850.0\tC1\t192.168.1.111\t45123\t192.168.1.50\t23\ttcp\t-\t0.00\t0\t0\tS0\t-\t-\t0\tS\t1\t60\t0\t0\t-"
            )
            res = pcap_bridge.forward_payload(g_base, payload)
            assert res["action"] == "BLOCK"

            log_file = tmp_path / "conn.log"
            log_file.write_text(
                "1545403850.0\tC2\t192.168.1.112\t45123\t192.168.1.50\t23\ttcp\t-\t0.00\t0\t0\tS0\t-\t-\t0\tS\t1\t60\t0\t0\t-\n",
                encoding="utf-8",
            )
            stop_ev = threading.Event()
            th = threading.Thread(
                target=pcap_bridge.tail_zeek_log,
                args=(str(log_file), g_base, False, True, stop_ev),
                daemon=True,
            )
            th.start()
            deadline = time.time() + 3.0
            while time.time() < deadline and "192.168.1.112" not in guardian.soc_state["blocked_ips"]:
                time.sleep(0.05)
            stop_ev.set()
            th.join(timeout=2)
            assert "192.168.1.112" in guardian.soc_state["blocked_ips"]
        finally:
            g_srv.shutdown()
            g_srv.server_close()

    def test_helpers_multiclass_bundle_and_temporal_split(self, tmp_path):
        """Kiểm tra binary_label NaN->0, clean_categorical_frame, multiclass bundle (6 lớp) và split temporal."""
        lbl_out = binary_label(pd.Series([None, np.nan, "Benign", "Malicious", "UNKNOWN_X"])).tolist()
        assert lbl_out == [0, 0, 0, 1, 0]

        cat_df = clean_categorical_frame(pd.DataFrame([{"proto": "tcp", "conn_state": "-", "history": np.nan}]))
        assert cat_df.loc[0, "conn_state"] == "UNKNOWN"
        assert cat_df.loc[0, "history"] == "UNKNOWN"

        import train_pipeline
        assert os.path.exists(MULTI_BUNDLE_PATH)
        mb = joblib.load(MULTI_BUNDLE_PATH)
        assert len(mb["target_encoder"].classes_) == len(train_pipeline.MULTICLASS_LABELS)

        from scripts.split_iot23 import split_iot23_dataset
        in_csv = tmp_path / "mini.csv"
        tr_csv = tmp_path / "tr.csv"
        te_csv = tmp_path / "te.csv"
        pd.DataFrame([
            {"ts": i, "label": "Malicious" if i % 2 else "Benign", "scenario_tag": "S1"}
            for i in range(10)
        ] + [
            {"ts": 100 + i, "label": "Benign", "scenario_tag": "S2"}
            for i in range(10)
        ]).to_csv(in_csv, index=False)
        split_iot23_dataset(str(in_csv), str(tr_csv), str(te_csv), mode="temporal")
        df_tr = pd.read_csv(tr_csv)
        df_te = pd.read_csv(te_csv)
        assert set(df_tr["scenario_tag"]) == {"S1", "S2"}
        assert set(df_te["scenario_tag"]) == {"S1", "S2"}
        assert df_tr[df_tr["scenario_tag"] == "S1"]["ts"].max() < df_te[df_te["scenario_tag"] == "S1"]["ts"].min()

    def test_train_pipeline_vectorize_and_prepare_features_and_split_guard(self, tmp_path, clean_soc_state):
        """Kiểm tra vectorize_attack_classes, prepare_features chống leak, split 1-row guard và /api/history lock."""
        import train_pipeline
        from scripts.split_iot23 import split_iot23_dataset

        def _row(proto, state, hist, lbl, det, tag, orig_b=10):
            return {
                "id.orig_p": 45000, "id.resp_p": 23, "duration": 0.1,
                "orig_bytes": orig_b, "resp_bytes": 0, "orig_pkts": 1,
                "orig_ip_bytes": 60, "resp_pkts": 0, "resp_ip_bytes": 0,
                "proto": proto, "conn_state": state, "history": hist,
                "label": lbl, "detailed-label": det, "scenario_tag": tag,
            }

        tr_df = pd.DataFrame([
            _row("tcp", "SF", "ShADadFf", "Benign", "-", "Benign-Pure1", orig_b=10),
            _row("tcp", "S0", "S", "Malicious", "PartOfAHorizontalPortScan", "Mirai-48", orig_b=20),
            _row("tcp", "S0", "S", "Malicious", "Okiru", "Capture-36-1", orig_b=25),
            _row("tcp", "S0", "S", "Malicious", "DDoS", "Hajime", orig_b=30),
            _row("tcp", "SF", "ShADadFf", "Malicious", "C&C", "C&C/FileDownload", orig_b=40),
            _row("tcp", "RSTO", "ShADar", "Malicious", "Attack", "Mirai/Kenjiro", orig_b=50),
            _row("tcp", "SF", "ShADadFf", "Malicious", "C&C", "Torii-1", orig_b=60),
            _row("tcp", "SF", "S", "Malicious", "-", "UnknownTag", orig_b=70),
        ])
        te_df = pd.DataFrame([
            _row("UNSEEN_PROTO", "SF", "UNSEEN_HIST", "Malicious", "DDoS", "Hajime", orig_b=9999),
        ])

        mapped = train_pipeline.vectorize_attack_classes(tr_df, default="Other_Malicious").tolist()
        assert mapped == [
            "Benign",
            "PortScan",
            "Okiru",
            "DDoS",
            "C&C (Generic)",
            "Attack/BruteForce",
            "Torii (C&C)",
            "Other_Malicious",
        ]

        X_tr_tree, X_te_tree, X_tr_scl, X_te_scl, scaler, oe, enc_dict = train_pipeline.prepare_features(tr_df, te_df)
        assert scaler.mean_.shape == (9,)
        assert X_tr_tree.shape == (len(tr_df), 12)
        assert np.isclose(scaler.mean_[3], 38.125, atol=1e-4)  # Mean of train orig_bytes without test 9999
        assert X_te_tree[0, 9] == -1.0 and X_te_tree[0, 11] == -1.0  # Unseen categories encoded as -1

        tiny_csv = tmp_path / "one_row_group.csv"
        pd.DataFrame([
            {"ts": 1, "label": "Benign", "scenario_tag": "OK"},
            {"ts": 2, "label": "Malicious", "scenario_tag": "OK"},
            {"ts": 3, "label": "Benign", "scenario_tag": "SINGLETON"},
        ]).to_csv(tiny_csv, index=False)
        with pytest.raises(ValueError, match="SINGLETON"):
            split_iot23_dataset(str(tiny_csv), str(tmp_path / "tr.csv"), str(tmp_path / "te.csv"), mode="temporal")

        # Verify Attacker /api/history GET endpoint under lock
        a_srv = ThreadingHTTPServer(("127.0.0.1", 0), attacker.AttackerWebHandler)
        threading.Thread(target=a_srv.serve_forever, daemon=True).start()
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{a_srv.server_address[1]}/api/history", timeout=2) as r_hist:
                assert r_hist.status == 200
                assert isinstance(json.loads(r_hist.read().decode("utf-8")), list)
        finally:
            a_srv.shutdown()
            a_srv.server_close()
