# -*- coding: utf-8 -*-
"""
Unit tests for real_packet_lab (zero Docker required):
  - red_tool_console allowlist & strict target IP guardrail
  - live_zeek_enforcer IP enforcement boundary checks
  - docker-compose.yml and live_zeek.zeek structure checks
"""

import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from real_packet_lab.live_zeek_enforcer import is_enforceable_lab_ip  # noqa: E402
from real_packet_lab.red_tool_console import TARGET_IP, TOOL_ACTIONS, run_tool_action  # noqa: E402


def test_red_tool_console_allowlist_and_target_lock():
    assert TARGET_IP == "172.31.99.10"
    expected = {"benign_http", "benign_dns", "nmap_syn_scan", "hping3_syn_flood", "hydra_telnet_bf", "nc_cnc_beacon"}
    assert expected == set(TOOL_ACTIONS.keys())
    for name, spec in TOOL_ACTIONS.items():
        for argv, _ in spec["steps"]:
            assert isinstance(argv, list) and len(argv) >= 2
            # Must never invoke a shell wrapper
            assert argv[0] not in ("sh", "bash", "cmd", "powershell")
            assert any(TARGET_IP in part for part in argv), f"{name} missing locked target IP"
            # No shell injection metacharacters in static commands
            for part in argv:
                assert not any(ch in part for ch in (";", "&&", "||", "|", "`", "$(")), f"Bad token in {name}: {part}"
    bad = run_tool_action("arbitrary_shell; rm -rf /")
    assert bad["ok"] is False


def test_live_zeek_enforcer_ip_guardrail():
    assert is_enforceable_lab_ip("172.31.99.30") is True
    assert is_enforceable_lab_ip("172.31.99.45") is True
    # Must never block victim, gateway, broadcast, network, loopback, or public IPs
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


def test_real_packet_lab_compose_and_zeek_files():
    compose_path = os.path.join(BASE_DIR, "real_packet_lab", "docker-compose.yml")
    zeek_path = os.path.join(BASE_DIR, "real_packet_lab", "live_zeek.zeek")
    assert os.path.exists(compose_path)
    assert os.path.exists(zeek_path)
    ct = open(compose_path, encoding="utf-8").read()
    assert "internal: true" in ct
    assert "127.0.0.1:9092:9092" in ct
    assert "zeek/zeek:latest" in ct
    zt = open(zeek_path, encoding="utf-8").read()
    assert "Log::flush(Conn::LOG)" in zt
