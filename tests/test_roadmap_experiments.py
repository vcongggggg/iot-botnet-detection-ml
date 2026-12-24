# -*- coding: utf-8 -*-
"""
Verification tests for Roadmap 9-10 experiments:
  - Schema & consistency checks for exp1..exp7 JSON outputs
  - Causal 60s sliding-window function check (strictly past-only, zero future leakage)
  - Spoofed-IP Self-DoS mitigation policy check (3-strike + TTL expiry + allowlist)
"""

import json
import os
import sys

import pandas as pd

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

RES_DIR = os.path.join(BASE_DIR, "experiments_9_10", "results")


def _load(name):
    p = os.path.join(RES_DIR, name)
    assert os.path.exists(p), f"Missing experiment result: {p}"
    with open(p, "r", encoding="utf-8") as f:
        return json.load(f)


def test_causal_window60_no_future_leakage():
    from scripts.exp_window60_features import compute_causal_window_features

    df = pd.DataFrame([
        {"scenario_tag": "S1", "id.orig_h": "10.0.0.1", "id.resp_h": "10.0.0.2", "id.resp_p": 80, "ts": 100.0, "conn_state": "S0"},
        {"scenario_tag": "S1", "id.orig_h": "10.0.0.1", "id.resp_h": "10.0.0.2", "id.resp_p": 23, "ts": 110.0, "conn_state": "S0"},
        {"scenario_tag": "S1", "id.orig_h": "10.0.0.1", "id.resp_h": "10.0.0.3", "id.resp_p": 443, "ts": 120.0, "conn_state": "SF"},
        # Beyond 60s from ts=100, ts=110; inside 60s from ts=120
        {"scenario_tag": "S1", "id.orig_h": "10.0.0.1", "id.resp_h": "10.0.0.4", "id.resp_p": 8080, "ts": 175.0, "conn_state": "SF"},
        # Different scenario must NOT leak into S1
        {"scenario_tag": "S2", "id.orig_h": "10.0.0.1", "id.resp_h": "10.0.0.9", "id.resp_p": 22, "ts": 105.0, "conn_state": "S0"},
    ])
    w = compute_causal_window_features(df, window_sec=60.0)
    assert list(w["win60_flow_count"]) == [1.0, 2.0, 3.0, 2.0, 1.0]
    assert list(w["win60_unique_dst_ports"]) == [1.0, 2.0, 3.0, 2.0, 1.0]
    assert list(w["win60_unique_dst_ips"]) == [1.0, 1.0, 2.0, 2.0, 1.0]
    assert abs(float(w.loc[0, "win60_s0_ratio"]) - 1.0) < 1e-6
    assert abs(float(w.loc[2, "win60_s0_ratio"]) - (2.0 / 3.0)) < 1e-5
    assert abs(float(w.loc[3, "win60_s0_ratio"]) - 0.0) < 1e-6


def test_mitigated_ban_policy_prevents_1packet_self_dos():
    from scripts.exp_evasion_and_threat_model import MitigatedBanPolicy

    pol = MitigatedBanPolicy(strike_threshold=3, window_sec=60.0, ttl_sec=300.0, allowlist=["192.168.1.99"])
    # Single spoofed S0 packet drops ONLY that flow, does not ban camera
    assert pol.decide("192.168.1.20", True, "S0", 100.0) == "DROP_FLOW_ONLY"
    assert pol.decide("192.168.1.20", False, "SF", 101.0) == "ALLOW"
    # Real attacker hitting 3 S0 strikes in 60s gets quarantined, then released after TTL
    assert pol.decide("10.0.0.5", True, "S0", 200.0) == "DROP_FLOW_ONLY"
    assert pol.decide("10.0.0.5", True, "S0", 205.0) == "DROP_FLOW_ONLY"
    assert pol.decide("10.0.0.5", True, "S0", 210.0) == "BLOCK_AND_QUARANTINE"
    assert pol.decide("10.0.0.5", False, "SF", 250.0) == "BLOCK_BANNED"
    assert pol.decide("10.0.0.5", False, "SF", 511.0) == "ALLOW"
    # Allowlisted local device is never persistently banned
    for i in range(5):
        assert pol.decide("192.168.1.99", True, "SF", 300.0 + i) == "DROP_FLOW_ONLY"
    assert pol.decide("192.168.1.99", False, "SF", 310.0) == "ALLOW"


def test_all_roadmap_json_artifacts_valid():
    pcap_path = os.path.join(BASE_DIR, "experiments_9_10", "lab_pcap", "iot_lab_real.pcap")
    zeek_log = os.path.join(BASE_DIR, "experiments_9_10", "lab_pcap", "conn.log")
    eve_json = os.path.join(BASE_DIR, "experiments_9_10", "lab_pcap", "suricata_out", "eve.json")
    assert os.path.exists(pcap_path) and os.path.getsize(pcap_path) > 100_000
    assert os.path.exists(zeek_log) and os.path.getsize(zeek_log) > 10_000
    assert os.path.exists(eve_json)

    e1 = _load("exp1_real_pcap_zeek.json")
    assert e1["n_benign"] >= 2000 and e1["n_attack"] >= 150

    e2 = _load("exp2_lab_evasion_matrix.json")
    assert len(e2["matrix"]) == 8

    e3 = _load("exp3_capture_disjoint.json")
    tr_s = set(e3["split_captures"]["train"])
    va_s = set(e3["split_captures"]["validation"])
    te_s = set(e3["split_captures"]["test"])
    assert tr_s.isdisjoint(va_s) and tr_s.isdisjoint(te_s) and va_s.isdisjoint(te_s)
    assert len(tr_s) + len(va_s) + len(te_s) == 23

    e4 = _load("exp4_hygiene_3way.json")
    assert set(e4["regimes"].keys()) >= {"no_filter_eval_raw", "filter_train_only_eval_raw", "filter_both_eval_clean"}

    e5 = _load("exp5_window60_ablation.json")
    assert "capture_disjoint" in e5 and "random_80_20" in e5

    e6 = _load("exp6_suricata_vs_ml.json")
    assert "suricata_et_open" in e6

    e7 = _load("exp7_threat_model_self_dos.json")
    assert e7["deployed_in_live_demo_guardian"] is False
    assert e7["current_guardian_1strike"]["collateral_dos_pct"] == 100
    assert e7["naive_3strike_l2_poisoned"]["collateral_dos_pct"] == 100
    assert e7["mitigated_3strike_ttl_no_allowlist"]["single_spoof_collateral_dos_pct"] == 0
    assert e7["mitigated_3strike_ttl_no_allowlist"]["three_spoofs_collateral_dos_pct"] == 100
    assert e7["mitigated_3strike_ttl_no_allowlist"]["three_spoofs_after_ttl_305s"] == "ALLOW"
    assert e7["mitigated_3strike_ttl_with_allowlist"]["three_spoofs_collateral_dos_pct"] == 0
