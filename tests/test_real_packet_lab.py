# -*- coding: utf-8 -*-
"""
Unit tests for real_packet_lab & unified CLI integration in red_team (:9091):
  - red_tool_console target IP validator (RFC1918 + opt-in Radmin 26/8, blocks public/loopback/hostname)
  - red_tool_console command allowlist & shell-injection guardrail
  - victim_portal_server SmartCam light-mode portal integration
  - live_zeek_enforcer IP enforcement boundary checks
  - red_team.blackbox_attacker CLI scenarios allowlist & IP validation
  - docker-compose.yml and live_zeek.zeek structure checks
"""

import os
import sys

import pytest

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from real_packet_lab.live_zeek_enforcer import is_enforceable_lab_ip  # noqa: E402
from real_packet_lab.red_tool_console import (  # noqa: E402
    TARGET_IP,
    TOOL_ACTIONS,
    build_action_steps,
    run_tool_action,
    validate_lab_target_ip,
)
from red_team import blackbox_attacker as red_box  # noqa: E402


def test_red_tool_console_target_ip_guard(monkeypatch):
    monkeypatch.delenv("RED_ALLOW_RADMIN_VPN", raising=False)
    assert validate_lab_target_ip("172.31.99.10") == "172.31.99.10"
    assert validate_lab_target_ip("192.168.1.50") == "192.168.1.50"
    assert validate_lab_target_ip("10.0.0.5") == "10.0.0.5"
    for bad in ("26.42.210.253", "8.8.8.8", "127.0.0.1", "0.0.0.0", "169.254.1.1", "evil.example.com", ""):
        with pytest.raises(ValueError):
            validate_lab_target_ip(bad)

    monkeypatch.setenv("RED_ALLOW_RADMIN_VPN", "1")
    assert validate_lab_target_ip("26.42.210.253") == "26.42.210.253"
    with pytest.raises(ValueError):
        validate_lab_target_ip("8.8.8.8")


def test_red_tool_console_allowlist_and_no_shell():
    assert TARGET_IP == "172.31.99.10"
    expected = {
        "benign_http",
        "benign_dns",
        "nmap_connect",
        "nmap_syn_scan",
        "hping3_syn_flood",
        "hydra_telnet_bf",
        "nc_cnc_beacon",
    }
    assert expected == set(TOOL_ACTIONS.keys())
    for name in expected:
        steps = build_action_steps(name, TARGET_IP, 8088, 2323)
        for argv, _ in steps:
            assert isinstance(argv, list) and len(argv) >= 2
            assert argv[0] not in ("sh", "bash", "cmd", "powershell")
            assert any(TARGET_IP in part for part in argv), f"{name} missing target IP"
            for part in argv:
                assert not any(ch in part for ch in (";", "&&", "||", "|", "`", "$(")), f"Bad token in {name}: {part}"
    assert run_tool_action("arbitrary_shell; rm -rf /")["ok"] is False
    assert run_tool_action("nmap_connect", target_ip="8.8.8.8")["ok"] is False


def test_blackbox_unified_cli_scenarios_guard(monkeypatch):
    expected = {"cli_curl", "cli_nmap_connect", "cli_nmap_syn", "cli_hping3", "cli_hydra_telnet", "cli_nc_cnc"}
    assert expected == set(red_box.CLI_SCENARIOS.keys())
    monkeypatch.delenv("RED_ALLOW_RADMIN_VPN", raising=False)
    with pytest.raises(ValueError):
        red_box.run_cli_tool("cli_nmap_connect", "8.8.8.8")
    with pytest.raises(ValueError):
        red_box.run_cli_tool("cli_unknown", "172.31.99.10")
    monkeypatch.setenv("RED_ALLOW_RADMIN_VPN", "1")
    steps = red_box._cli_steps("cli_nmap_connect", "26.10.20.30", 8088, 2323)
    assert steps[0][0][0] == "nmap" and "-sT" in steps[0][0] and "26.10.20.30" in steps[0][0]


def test_live_zeek_enforcer_ip_guardrail():
    assert is_enforceable_lab_ip("172.31.99.30") is True
    assert is_enforceable_lab_ip("172.31.99.45") is True
    for blocked in (
        "172.31.99.10",
        "172.31.99.1",
        "172.31.99.0",
        "172.31.99.255",
        "127.0.0.1",
        "192.168.1.20",
        "8.8.8.8",
        "not-an-ip",
        "::1",
    ):
        assert is_enforceable_lab_ip(blocked) is False, f"Should reject {blocked}"


def test_real_packet_lab_compose_portal_and_zeek_files():
    compose_path = os.path.join(BASE_DIR, "real_packet_lab", "docker-compose.yml")
    zeek_path = os.path.join(BASE_DIR, "real_packet_lab", "live_zeek.zeek")
    portal_path = os.path.join(BASE_DIR, "real_packet_lab", "victim_portal_server.py")
    assert os.path.exists(compose_path)
    assert os.path.exists(zeek_path)
    assert os.path.exists(portal_path)
    ct = open(compose_path, encoding="utf-8").read()
    assert "internal: true" in ct
    assert "127.0.0.1:9092:9092" in ct
    assert "127.0.0.1:8088:8088" in ct
    assert "RED_ALLOW_RADMIN_VPN=${RED_ALLOW_RADMIN_VPN:-0}" in ct
    assert "zeek/zeek:latest" in ct
    pt = open(portal_path, encoding="utf-8").read()
    assert "render_iot_portal_html" in pt
    for req_key in ("device_name", "firmware", "camera_mode", "temperature", "humidity", "door_lock", "telemetry_sent", "last_update"):
        assert f'"{req_key}"' in pt, f"victim_portal_server.py missing required key {req_key}"
    zt = open(zeek_path, encoding="utf-8").read()
    assert "Log::flush(Conn::LOG)" in zt


def test_cli_curl_targets_protected_root_and_classifies_http_codes(monkeypatch):
    from unittest.mock import MagicMock
    from real_packet_lab import red_tool_console as rtc

    assert "/api/status" not in red_box._cli_steps("cli_curl", "127.0.0.1", 8088, 2323)[0][0][-1]
    assert "/api/status" not in rtc.build_action_steps("benign_http", "172.31.99.10", 8088, 2323)[0][0][-1]

    monkeypatch.setattr(red_box, "_resolve_cli_argv", lambda argv, binary, target_ip="": (list(argv), "native"))
    for raw_hdr, expected_outcome, expected_code in [
        ("HTTP/1.1 200 OK\r\nContent-Length: 2\r\n\r\nok", "ALLOWED", 200),
        ("HTTP/1.1 403 Forbidden\r\n\r\n403 Forbidden", "BLOCKED (HTTP 403)", 403),
        ("HTTP/1.1 503 Service Unavailable\r\n\r\n", "UNAVAILABLE (HTTP 503)", 503),
    ]:
        mock_proc = MagicMock(returncode=0, stdout=raw_hdr, stderr="")
        monkeypatch.setattr(red_box.subprocess, "run", lambda *a, _p=mock_proc, **kw: _p)
        recs, _ = red_box.run_cli_tool("cli_curl", "127.0.0.1", 8088, 2323)
        assert recs[0]["outcome"] == expected_outcome
        assert recs[0]["status_code"] == expected_code


def test_enforcer_unblock_grace_window():
    from real_packet_lab import live_zeek_enforcer as lze

    with lze._unblock_lock:
        lze._unblock_grace_until["172.31.99.30"] = 1004.0
    assert lze.is_in_unblock_grace("172.31.99.30", now_ts=1001.0) is True
    assert lze.is_in_unblock_grace("172.31.99.30", now_ts=1005.0) is False
    assert lze.is_in_unblock_grace("172.31.99.30", now_ts=1002.0) is False


def test_live_demo_victim_host_validation(monkeypatch):
    from live_demo import attacker_botnet_console as abc

    assert abc.validate_victim_host("127.0.0.1") == "127.0.0.1"
    assert abc.validate_victim_host("localhost") == "127.0.0.1"
    assert abc.validate_victim_host("192.168.1.50") == "192.168.1.50"
    assert abc.validate_victim_host("10.0.0.5") == "10.0.0.5"
    assert abc.validate_victim_host("172.31.99.10") == "172.31.99.10"
    for bad in ("8.8.8.8", "0.0.0.0", "169.254.1.1", "224.0.0.1", "26.10.20.30", "evil.example.com", ""):
        with pytest.raises(ValueError):
            abc.validate_victim_host(bad)

    called = {"sock": False}

    def _fail_sock(*_a, **_kw):
        called["sock"] = True
        raise AssertionError("socket.socket should not be called for disallowed VICTIM_HOST")

    monkeypatch.setattr(abc, "VICTIM_HOST", "8.8.8.8")
    monkeypatch.setattr(abc.socket, "socket", _fail_sock)
    with pytest.raises(ValueError):
        abc.send_flow_to_target({"id.resp_p": abc.VICTIM_TELNET_PORT}, target_guardian_url="http://127.0.0.1:5050")
    assert called["sock"] is False
