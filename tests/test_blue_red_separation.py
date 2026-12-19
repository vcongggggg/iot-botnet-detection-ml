# -*- coding: utf-8 -*-
"""
PyTest suite verifying strict Blue Team / Red Team module separation:
1. Static AST & source check ensuring red_team/blackbox_attacker.py uses ONLY Python stdlib
   and contains zero internal SOC/Guardian/ML references.
2. Target IP SSRF/lab-scope safety validation in red_team.
3. End-to-end real socket Black-Box traffic + Fail-Closed IPS HTTP 403 / TCP RST +
   Admin unblock recovery + Hybrid-L2 C&C blocking.
"""

import ast
import json
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

os.environ.setdefault("SOC_ADMIN_TOKEN", "pytest-soc-admin-token-local")

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from blue_team.iot_network_sensor import IoTSensorNode  # noqa: E402
from live_demo import ai_nids_guardian_server as guardian  # noqa: E402
from red_team import blackbox_attacker as red_box  # noqa: E402


def _reset_guardian_state():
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


def _admin_post(guardian_url: str, path: str, body: dict | None = None) -> dict:
    data = json.dumps(body or {}).encode("utf-8")
    req = urllib.request.Request(
        f"{guardian_url}{path}",
        data=data,
        headers={
            "Content-Type": "application/json",
            "X-SOC-Token": os.environ["SOC_ADMIN_TOKEN"],
        },
        method="POST",
    )
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(req, timeout=2.0) as resp:
        return json.loads(resp.read().decode("utf-8"))


def test_red_team_strict_blackbox_static_isolation():
    red_path = os.path.join(BASE_DIR, "red_team", "blackbox_attacker.py")
    with open(red_path, "r", encoding="utf-8") as f:
        src = f.read()

    tree = ast.parse(src, filename=red_path)
    imported_roots = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imported_roots.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported_roots.add(node.module.split(".")[0])

    forbidden_modules = {
        "blue_team",
        "live_demo",
        "nids_encoders",
        "joblib",
        "lightgbm",
        "sklearn",
        "numpy",
        "pandas",
        "requests",
    }
    assert imported_roots.isdisjoint(forbidden_modules), (
        f"red_team must not import non-stdlib/BlueTeam modules: {imported_roots & forbidden_modules}"
    )
    assert imported_roots.issubset(sys.stdlib_module_names), (
        f"red_team must use Python stdlib only, found: {imported_roots - sys.stdlib_module_names}"
    )

    forbidden_tokens = [
        "/api/inspect_flow",
        "/api/stats",
        "X-SOC-Token",
        "SOC_ADMIN_TOKEN",
        "guardian_url",
    ]
    for tok in forbidden_tokens:
        assert tok not in src, f"Forbidden White/Gray-Box token found in red_team: {tok}"

    # Dynamic code execution / import must not exist in the black-box module
    # (ponytail round-2 #18). AST-based so comments/docstrings do not
    # false-positive; source tokens only for the dynamic-import patterns.
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            func = node.func
            if isinstance(func, ast.Name) and func.id in ("eval", "exec", "__import__"):
                raise AssertionError(f"Forbidden dynamic call in red_team: {func.id}")
            if isinstance(func, ast.Attribute) and func.attr == "import_module":
                raise AssertionError("Forbidden dynamic import in red_team: import_module")
    for tok in ("importlib", "__import__"):
        assert tok not in src, f"Forbidden dynamic-import token in red_team: {tok}"


def test_red_team_target_ip_guard(monkeypatch):
    monkeypatch.delenv("RED_ALLOW_RADMIN_VPN", raising=False)
    assert red_box.validate_target_ip("127.0.0.1") == "127.0.0.1"
    assert red_box.validate_target_ip("localhost") == "127.0.0.1"
    assert red_box.validate_target_ip("192.168.1.10") == "192.168.1.10"
    assert red_box.validate_target_ip("10.0.0.5") == "10.0.0.5"

    for bad in ("8.8.8.8", "1.1.1.1", "0.0.0.0", "169.254.169.254", "26.42.210.253", "evil.example.com", ""):
        with pytest.raises(ValueError):
            red_box.validate_target_ip(bad)

    monkeypatch.setenv("RED_ALLOW_RADMIN_VPN", "1")
    assert red_box.validate_target_ip("26.42.210.253") == "26.42.210.253"
    with pytest.raises(ValueError):
        red_box.validate_target_ip("8.8.8.8")


def test_end_to_end_blackbox_attack_and_ips_enforcement(monkeypatch):
    monkeypatch.setenv("NO_PROXY", "127.0.0.1,localhost")
    monkeypatch.setenv("no_proxy", "127.0.0.1,localhost")
    _reset_guardian_state()

    guardian_srv = ThreadingHTTPServer(("127.0.0.1", 0), guardian.GuardianSOCHandler)
    guardian_port = int(guardian_srv.server_address[1])
    guardian_url = f"http://127.0.0.1:{guardian_port}"
    t_guard = threading.Thread(target=guardian_srv.serve_forever, daemon=True)
    t_guard.start()

    sensor = IoTSensorNode(
        bind_host="127.0.0.1",
        http_port=0,
        telnet_port=2323,
        sensor_ports=(8080, 4444, 6667),
        udp_port=0,
        guardian_url=guardian_url,
        enable_telemetry=False,
        sync_interval=0.1,
    )
    sensor.start()

    try:
        assert sensor.actual_http_port > 0
        assert sensor.actual_telnet_port == 2323
        assert {8080, 4444, 6667}.issubset(set(sensor.bound_sensor_ports))

        # Verify closed port isolation check vs open port detection
        closed_probe_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        closed_probe_sock.bind(("127.0.0.1", 0))
        unused_port = int(closed_probe_sock.getsockname()[1])
        closed_probe_sock.close()
        iso_closed = red_box.run_verify_isolation("127.0.0.1", soc_port=unused_port)
        assert iso_closed[0]["outcome"] == "ISOLATED (CLOSED/REFUSED)"
        iso_open = red_box.run_verify_isolation("127.0.0.1", soc_port=guardian_port)
        # Loopback probe: same host, not LAN exposure (ponytail round-2 #3).
        assert iso_open[0]["outcome"] == "SAME-HOST (LOOPBACK)"

        # (a) Benign user traffic allowed before attack
        benign_res = red_box.run_benign_user("127.0.0.1", http_port=sensor.actual_http_port)
        assert len(benign_res) == 2
        assert all(r["outcome"] == "ALLOWED" and r["status_code"] == 200 for r in benign_res)
        with guardian.soc_lock:
            assert guardian.soc_state["total_flows"] >= 2
            assert guardian.soc_state["blocked_requests"] == 0

        # (b) Real Telnet Brute-Force triggers ML block & TCP RST on subsequent attempts
        brute_res = red_box.run_mirai_telnet_bruteforce("127.0.0.1", telnet_port=2323)
        assert len(brute_res) == 6
        assert any(r["outcome"] == "BLOCKED (TCP RST)" for r in brute_res), (
            f"Expected subsequent brute-force connections to hit TCP RST, got: {brute_res}"
        )
        with guardian.soc_lock:
            assert "127.0.0.1" in guardian.soc_state["blocked_ips"]

        # (c) Subsequent HTTP access from blocked IP gets HTTP 403 without ML verdict leaks
        blocked_http = red_box.run_benign_user("127.0.0.1", http_port=sensor.actual_http_port)
        assert all(r["outcome"] == "BLOCKED (HTTP 403)" and r["status_code"] == 403 for r in blocked_http)
        for r in blocked_http:
            for leaked_word in ("LightGBM", "confidence", "Malicious", "behavior"):
                assert leaked_word not in r["detail"]

        # (d) Admin unblocks IP -> sensor syncs within 0.25s -> HTTP traffic allowed again
        unblock_resp = _admin_post(guardian_url, "/api/admin/unblock_ip", {"ip": "127.0.0.1"})
        assert unblock_resp["status"] == "unblocked"
        time.sleep(0.25)
        assert not sensor.is_blocked("127.0.0.1")

        recovered_http = red_box.run_benign_user("127.0.0.1", http_port=sensor.actual_http_port)
        assert all(r["outcome"] == "ALLOWED" and r["status_code"] == 200 for r in recovered_http)

        # (e) Torii C&C beacon port 4444: Hybrid-L2 OFF -> ACK; Hybrid-L2 ON -> BLOCKED (TCP RST)
        cnc_l2_off = red_box.run_torii_cnc_beacon("127.0.0.1", ports=(4444,))
        assert cnc_l2_off[0]["outcome"] == "CONNECTED (ACK)"

        l2_state = _admin_post(guardian_url, "/api/admin/toggle_l2", {})
        assert l2_state["hybrid_l2_enabled"] is True

        cnc_l2_on = red_box.run_torii_cnc_beacon("127.0.0.1", ports=(4444,))
        assert cnc_l2_on[0]["outcome"] == "BLOCKED (TCP RST)"
    finally:
        sensor.stop()
        guardian_srv.shutdown()
        guardian_srv.server_close()
        _reset_guardian_state()


def test_sensor_start_stop_start_restarts_all_loops(monkeypatch):
    """Regression test (ponytail round-2 #13): start() after stop() must
    restart the HTTP server and the TCP accept loop, not leave the node
    half-dead (HTTP serving while TCP/UDP/sync/telemetry loops exited)."""
    monkeypatch.setenv("NO_PROXY", "127.0.0.1,localhost")
    monkeypatch.setenv("no_proxy", "127.0.0.1,localhost")
    _reset_guardian_state()

    guardian_srv = ThreadingHTTPServer(("127.0.0.1", 0), guardian.GuardianSOCHandler)
    guardian_port = int(guardian_srv.server_address[1])
    guardian_url = f"http://127.0.0.1:{guardian_port}"
    threading.Thread(target=guardian_srv.serve_forever, daemon=True).start()

    sensor = IoTSensorNode(
        bind_host="127.0.0.1",
        http_port=0,
        telnet_port=0,
        sensor_ports=(),
        udp_port=0,
        guardian_url=guardian_url,
        enable_telemetry=False,
        sync_interval=0.1,
    )
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        sensor.start()
        assert sensor.actual_http_port > 0
        assert sensor.actual_telnet_port > 0
        with opener.open(f"http://127.0.0.1:{sensor.actual_http_port}/", timeout=2.0) as resp:
            assert resp.status == 200

        sensor.stop()
        # Restart: every loop must come back, and the portal must serve again.
        sensor.start()
        assert sensor.actual_http_port > 0
        assert sensor.actual_telnet_port > 0
        with opener.open(f"http://127.0.0.1:{sensor.actual_http_port}/", timeout=2.0) as resp:
            assert resp.status == 200
        # The Telnet accept loop is alive after restart: a fresh connection
        # gets the login banner.
        with socket.create_connection(("127.0.0.1", sensor.actual_telnet_port), timeout=2.0) as cli:
            banner = cli.recv(128)
            assert b"Login:" in banner
    finally:
        sensor.stop()
        guardian_srv.shutdown()
        guardian_srv.server_close()
        _reset_guardian_state()


def test_port_scan_flood_udp_proxy_and_sync_race(monkeypatch):
    _reset_guardian_state()

    guardian_srv = ThreadingHTTPServer(("127.0.0.1", 0), guardian.GuardianSOCHandler)
    guardian_port = int(guardian_srv.server_address[1])
    guardian_url = f"http://127.0.0.1:{guardian_port}"
    threading.Thread(target=guardian_srv.serve_forever, daemon=True).start()

    sensor = IoTSensorNode(
        bind_host="127.0.0.1",
        http_port=0,
        telnet_port=2323,
        sensor_ports=(2222, 5555, 7547, 8080, 37215),
        udp_port=1230,
        guardian_url=guardian_url,
        enable_telemetry=False,
        sync_interval=0.5,
    )
    sensor.start()

    try:
        assert sensor.actual_udp_port == 1230

        # System HTTP_PROXY must NOT break sensor-to-Guardian or Red Team HTTP calls
        monkeypatch.setenv("HTTP_PROXY", "http://127.0.0.1:1")
        monkeypatch.delenv("NO_PROXY", raising=False)
        monkeypatch.delenv("no_proxy", raising=False)
        benign_via_proxy = red_box.run_benign_user("127.0.0.1", http_port=sensor.actual_http_port)
        assert all(r["outcome"] == "ALLOWED" and r["status_code"] == 200 for r in benign_via_proxy)

        # UDP :1230 allows clean traffic and responds UDP-OK
        udp_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        udp_sock.settimeout(1.0)
        try:
            udp_sock.sendto(b"PING-IOT", ("127.0.0.1", 1230))
            reply, _ = udp_sock.recvfrom(128)
            assert reply == b"UDP-OK\n"
        finally:
            udp_sock.close()

        # Real TCP port scan across Telnet + decoy ports triggers block -> TCP RST
        scan_res = red_box.run_mirai_port_scan(
            "127.0.0.1",
            ports=(2323, 2222, 5555, 7547, 8080, 37215, sensor.actual_http_port),
        )
        assert len(scan_res) == 7
        assert any(r["outcome"] == "BLOCKED (TCP RST)" for r in scan_res)
        assert sensor.is_blocked("127.0.0.1")

        # UDP :1230 silently drops packets from blocked IP
        udp_blk = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        udp_blk.settimeout(0.3)
        try:
            udp_blk.sendto(b"PING-IOT", ("127.0.0.1", 1230))
            with pytest.raises((socket.timeout, TimeoutError)):
                udp_blk.recvfrom(128)
        finally:
            udp_blk.close()

        # Clear IP and verify Hajime TCP flood triggers immediate TCP RST
        _admin_post(guardian_url, "/api/admin/unblock_ip", {"ip": "127.0.0.1"})
        sensor._sync_blacklist_once()
        assert not sensor.is_blocked("127.0.0.1")

        flood_res = red_box.run_hajime_tcp_flood("127.0.0.1", flood_port=8080, count=4)
        assert len(flood_res) == 4
        assert any(r["outcome"] == "BLOCKED (TCP RST)" for r in flood_res)

        # Blacklist sync race guard: an IP marked blocked mid-GET must not be overwritten
        import blue_team.iot_network_sensor as sensor_mod

        orig_safe_urlopen = sensor_mod.safe_urlopen

        def _race_urlopen(req, timeout=3.0, default_url="", literal_only=False):
            resp = orig_safe_urlopen(req, timeout=timeout, default_url=default_url, literal_only=literal_only)
            sensor._mark_blocked("10.99.99.99")
            return resp

        monkeypatch.setattr(sensor_mod, "safe_urlopen", _race_urlopen)
        sensor._sync_blacklist_once()
        assert sensor.is_blocked("10.99.99.99")
    finally:
        sensor.stop()
        guardian_srv.shutdown()
        guardian_srv.server_close()
        _reset_guardian_state()


def test_red_team_http_console_validation_and_ipv6_url(monkeypatch):
    # /api/launch is gated by RED_CONSOLE_TOKEN (ponytail round-2 #8).
    monkeypatch.setenv("RED_CONSOLE_TOKEN", "pytest-red-console-token")
    # Verify IPv6 private host is bracketed cleanly in URL builder
    captured_urls = []

    class _MockOpener:
        def open(self, req, timeout=2.5):
            captured_urls.append(req.full_url)
            raise urllib.error.URLError("mocked-stop")

    monkeypatch.setattr(red_box.urllib.request, "build_opener", lambda *a, **kw: _MockOpener())
    rec = red_box._http_probe("fd00::1", 8088, "/", "GET", "benign_user")
    assert captured_urls == ["http://[fd00::1]:8088/"]
    assert rec["target"] == "[fd00::1]:8088/"

    monkeypatch.undo()
    # undo() cleared RED_CONSOLE_TOKEN that the server needs for subsequent 400 checks
    monkeypatch.setenv("RED_CONSOLE_TOKEN", "pytest-red-console-token")

    srv = ThreadingHTTPServer(
        ("127.0.0.1", 0),
        red_box._build_handler("127.0.0.1", 8088, 2323, 8080),
    )
    port = int(srv.server_address[1])
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def _post_raw(raw_bytes: bytes, extra_len: int | None = None, token: str | None = "pytest-red-console-token"):
        headers = {"Content-Type": "application/json"}
        if token is not None:
            headers["X-Red-Console-Token"] = token
        req = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/launch",
            data=raw_bytes,
            headers=headers,
            method="POST",
        )
        if extra_len is not None:
            req.add_header("Content-Length", str(extra_len))
        try:
            with opener.open(req, timeout=2.0) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read().decode("utf-8"))

    try:
        # Missing token -> 403 (fail closed); wrong token -> 403.
        st, data = _post_raw(
            json.dumps({"scenario": "verify_isolation", "target_ip": "127.0.0.1"}).encode(),
            token=None,
        )
        assert st == 403
        st, data = _post_raw(
            json.dumps({"scenario": "verify_isolation", "target_ip": "127.0.0.1"}).encode(),
            token="wrong-token",
        )
        assert st == 403

        st, data = _post_raw(b"{not-json")
        assert st == 400

        st, data = _post_raw(json.dumps({"scenario": "verify_isolation", "http_port": None}).encode())
        assert st == 400

        st, data = _post_raw(json.dumps({"scenario": "verify_isolation", "http_port": 99999}).encode())
        assert st == 400

        st, data = _post_raw(json.dumps({"scenario": "verify_isolation", "http_port": -1}).encode())
        assert st == 400

        st, data = _post_raw(json.dumps({"scenario": "verify_isolation", "target_ip": "8.8.8.8"}).encode())
        assert st == 400

        # Oversized Content-Length via raw socket -> HTTP 413
        s = socket.create_connection(("127.0.0.1", port), timeout=2.0)
        try:
            s.sendall(
                b"POST /api/launch HTTP/1.1\r\n"
                b"Host: 127.0.0.1\r\n"
                b"X-Red-Console-Token: pytest-red-console-token\r\n"
                b"Content-Length: 2000000\r\n"
                b"Connection: close\r\n\r\n"
            )
            raw_resp = s.recv(1024).decode("utf-8", errors="replace")
            assert "413" in raw_resp.splitlines()[0]
        finally:
            s.close()

        st, data = _post_raw(
            json.dumps({"scenario": "verify_isolation", "target_ip": "127.0.0.1"}).encode()
        )
        assert st == 200
        assert data["status"] == "ok"
    finally:
        srv.shutdown()
        srv.server_close()


@pytest.mark.skipif(os.name != "nt", reason="Windows cmd.exe batch safety check")
def test_batch_launchers_cmd_safety(tmp_path):
    red_bat = os.path.join(BASE_DIR, "red_team", "start_red_team.bat")
    with open(red_bat, "r", encoding="utf-8") as f:
        red_lines = f.read().splitlines()[:16]
    red_snippet = "\r\n".join("rem" if ln.strip().lower() == "pause" else ln for ln in red_lines) + "\r\n"
    red_test = tmp_path / "test_red.bat"
    red_test.write_text(red_snippet, encoding="utf-8")

    payload = '127.0.0.1"=="127.0.0.1" & echo INJECTED_PWN & rem \r\n'
    res_red = subprocess.run(
        ["cmd", "/c", str(red_test)],
        input=payload,
        text=True,
        capture_output=True,
        timeout=15,
    )
    assert res_red.returncode == 1
    assert "INJECTED_PWN" not in (res_red.stdout + res_red.stderr)

    blue_bat = os.path.join(BASE_DIR, "blue_team", "start_blue_team.bat")
    with open(blue_bat, "r", encoding="utf-8") as f:
        blue_lines = f.read().splitlines()[:20]
    blue_snippet = (
        "\r\n".join(blue_lines)
        + '\r\npowershell -NoProfile -Command "Write-Output (\'LEN=\' + $env:SOC_ADMIN_TOKEN.Length)"\r\n'
    )
    blue_test = tmp_path / "test_blue.bat"
    blue_test.write_text(blue_snippet, encoding="utf-8")

    env = {k: v for k, v in os.environ.items() if k.upper() != "SOC_ADMIN_TOKEN"}
    env["TEMP"] = str(tmp_path)
    env["TMP"] = str(tmp_path)
    res_blue = subprocess.run(
        ["cmd", "/c", str(blue_test)],
        input="\r\n",
        text=True,
        capture_output=True,
        env=env,
        timeout=15,
    )
    assert res_blue.returncode == 0
    assert res_blue.stderr == ""
    assert "LEN=32" in res_blue.stdout
    tok_file = tmp_path / "iot_nids_soc_token.txt"
    assert tok_file.is_file()
    assert len(tok_file.read_text(encoding="ascii").strip()) == 32
