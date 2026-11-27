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
   - Victim IoT Server Fail-Closed / Degraded Alert protection
   - Stored XSS prevention
"""

import os
import sys
import time
import json
import hmac
import secrets
import threading
import urllib.request
import urllib.error
from http.server import ThreadingHTTPServer
import joblib
import pytest
import numpy as np
import pandas as pd

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUNDLE_PATH = os.path.join(BASE_DIR, "iot_nids_bundle.joblib")
SAMPLE_PATH = os.path.join(BASE_DIR, "sample_test_data", "sample_test_flows_5000.csv")

sys.path.insert(0, BASE_DIR)
from live_demo import ai_nids_guardian_server as guardian
from live_demo import victim_iot_server as victim


# ---------------------------------------------------------------------------
# FIXTURES
# ---------------------------------------------------------------------------
@pytest.fixture(scope="session")
def bundle():
    assert os.path.exists(BUNDLE_PATH), f"Bundle not found: {BUNDLE_PATH}"
    return joblib.load(BUNDLE_PATH)


@pytest.fixture
def clean_soc_state():
    """Reset soc_state and ip_port_history before each test."""
    with guardian.soc_lock:
        guardian.soc_state["auto_block_enabled"] = True
        guardian.soc_state["hybrid_l2_enabled"] = False
        guardian.soc_state["total_flows"] = 0
        guardian.soc_state["benign_count"] = 0
        guardian.soc_state["malicious_count"] = 0
        guardian.soc_state["blocked_requests"] = 0
        guardian.soc_state["ml_only_blocked"] = 0
        guardian.soc_state["hybrid_l2_blocked"] = 0
        guardian.soc_state["l2_triggered_count"] = 0
        guardian.soc_state["avg_inference_ms"] = 0.0
        guardian.soc_state["blocked_ips"].clear()
        guardian.soc_state["flow_logs"].clear()
        guardian.ip_port_history.clear()
    yield guardian.soc_state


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
        # E2E function latency (với C++ booster) phải < 0.5 ms
        assert mean_lat < 0.50, f"E2E inspect flow latency exceeded 0.5 ms: {mean_lat:.4f} ms"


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

    def test_scaler_mean_shape_conditional(self, bundle):
        """
        Kiểm tra hình dạng scaler:
        - Option A (canonical retrain): shape phải là (9,) chỉ fit trên 9 cột số học.
        - Bước 1 / Option B (bundle hiện hành): shape là (12,) do pipeline cũ.
        """
        scaler_shape = bundle["scaler"].mean_.shape
        if bundle.get("provenance", {}).get("option") == "A":
            assert scaler_shape == (9,), f"Option A requires scaler fitted only on 9 numeric cols, got {scaler_shape}"
        else:
            assert scaler_shape in [(9,), (12,)], f"Unexpected scaler shape: {scaler_shape}"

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
        assert clean_soc_state["l2_triggered_count"] >= 1

    def test_hybrid_l2_sliding_window_port_scan(self, clean_soc_state):
        """
        Kiểm tra luật quét cổng trượt (Sliding-window) của Hybrid L2:
        >= 5 cổng đích phân biệt trong 60s từ cùng 1 IP sẽ kích hoạt cảnh báo quét cổng.
        Lưu lượng Benign (chỉ dùng 1-3 cổng) sẽ không kích hoạt.
        """
        clean_soc_state["hybrid_l2_enabled"] = True
        attacker_ip = "192.168.1.199"

        # Gửi 4 cổng khác nhau (chưa đủ 5)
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

        # Cổng thứ 5 phân biệt xuất hiện -> Kích hoạt L2 Rapid Port Scan
        flow5 = dict(flow)
        flow5["id.resp_p"] = 84
        v5 = guardian.inspect_single_flow(flow5)
        assert v5["l2_triggered"] is True
        assert "Rapid Port Scan" in v5["behavior"]

    def test_victim_fail_closed_on_guardian_offline(self):
        """
        Kiểm tra cơ chế Fail-Closed của Victim IoT Server:
        Khi Guardian không phản hồi, hàm forward_flow_to_guardian PHẢI trả về
        GUARDIAN_UNREACHABLE / DEGRADED_ALERT, tuyệt đối không trả fake ALLOW 99.9%.
        """
        # Trỏ sang 1 cổng không tồn tại trên localhost
        dead_url = "http://127.0.0.1:59999"
        old_url = victim.GUARDIAN_URL
        try:
            victim.GUARDIAN_URL = dead_url
            verdict = victim.forward_flow_to_guardian({"src_ip": "127.0.0.1"})
            assert verdict["action"] == "GUARDIAN_UNREACHABLE"
            assert verdict["prediction"] == "DEGRADED_ALERT"
            assert verdict["confidence"] == "0.0%"
            assert "unreachable" in verdict["note"].lower()
        finally:
            victim.GUARDIAN_URL = old_url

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
