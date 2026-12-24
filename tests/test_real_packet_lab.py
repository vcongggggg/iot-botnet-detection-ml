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
    assert "RED_ALLOW_RADMIN_VPN" in ct
    assert "zeek/zeek:latest" in ct
    pt = open(portal_path, encoding="utf-8").read()
    assert "render_iot_portal_html" in pt
    zt = open(zeek_path, encoding="utf-8").read()
    assert "Log::flush(Conn::LOG)" in zt
