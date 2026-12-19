# -*- coding: utf-8 -*-
"""Unit tests for Minh's assigned upgrades: Okiru Red Team scenario, SHAP extensions, and 23s EDA mapping."""

import json
import os
import sys
import threading
import urllib.error
import urllib.request
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from blue_team import iot_network_sensor as blue_sensor
from live_demo import attacker_botnet_console as attacker
from nids_encoders import ALL_FEATURES
from red_team import blackbox_attacker as red_box
from scripts import evaluate_shap, generate_eda_figures

SAMPLE_CSV = os.path.join(BASE_DIR, "sample_test_data", "sample_test_flows_5000.csv")


def test_canonical_scenarios_preserved_and_okiru_registered():
    assert attacker.CANONICAL_SCENARIO_IDS == (
        "mirai_port_scan",
        "mirai_bruteforce",
        "torii_cnc",
        "hajime_ddos",
        "benign_traffic",
    )
    assert "okiru_scan" not in attacker.CANONICAL_SCENARIO_IDS
    assert "okiru_scan" in attacker.SCENARIO_IDS


def test_launch_okiru_scan_emits_expected_iot23_flows(monkeypatch):
    sent = []

    def fake_send(flow, target_guardian_url=None):
        sent.append((flow, target_guardian_url))
        return {
            "time": "00:00:00",
            "src_ip": flow["src_ip"],
            "dst_port": flow["id.resp_p"],
            "conn_state": flow["conn_state"],
            "prediction": "MALICIOUS",
            "behavior": "Okiru",
            "confidence": "99.9%",
            "action": "BLOCK",
        }

    monkeypatch.setattr(attacker, "send_flow_to_target", fake_send)
    monkeypatch.setattr(attacker.time, "sleep", lambda _s: None)

    results = attacker.launch_scenario(
        "okiru_scan", attacker_ip="192.168.1.109", guardian_url="http://127.0.0.1:5000"
    )
    assert len(results) == 6
    assert [f["id.resp_p"] for f, _ in sent] == [23, 2323, 37215, 52869, 80, 8080]
    for flow, target_url in sent:
        assert target_url == "http://127.0.0.1:5000"
        assert flow["proto"] == "tcp"
        assert flow["conn_state"] == "S0"
        assert flow["history"] == "S"
        assert flow["orig_pkts"] == 1
        assert flow["orig_ip_bytes"] in (40, 44, 60)


def test_attacker_web_ui_and_launch_validation(monkeypatch):
    monkeypatch.setattr(
        attacker,
        "launch_scenario",
        lambda sc, attacker_ip="127.0.0.1", guardian_url=None: [
            {"scenario": sc, "src_ip": attacker_ip, "action": "BLOCK"}
        ],
    )
    server = attacker._BoundedThreadingHTTPServer(("127.0.0.1", 0), attacker.AttackerWebHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        html = urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=3).read().decode("utf-8")
        assert "OKIRU" in html
        assert "runAttack('okiru_scan')" in html

        req_ok = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/launch",
            data=json.dumps(
                {
                    "scenario": "okiru_scan",
                    "attacker_ip": "192.168.1.109",
                    "guardian_url": "http://127.0.0.1:5000",
                }
            ).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req_ok, timeout=3) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        assert resp.status == 200
        assert payload["status"] == "ok"
        assert payload["results"][0]["scenario"] == "okiru_scan"

        req_bad = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/launch",
            data=json.dumps({"scenario": "nonexistent_botnet"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with pytest.raises(urllib.error.HTTPError) as exc_info:
            urllib.request.urlopen(req_bad, timeout=3)
        assert exc_info.value.code == 400
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def test_load_shap_sample_csv_and_full_size_edge_case():
    assert os.path.exists(SAMPLE_CSV)
    sub = evaluate_shap.load_shap_sample(sample_size=200, sample_csv=SAMPLE_CSV)
    assert len(sub) == 200
    assert "label" in sub.columns

    full = evaluate_shap.load_shap_sample(sample_size=999999, sample_csv=SAMPLE_CSV)
    assert len(full) == 5000


def test_compute_multiclass_shap_matrix_and_validation():
    rng = np.random.default_rng(7)
    n_samples, n_classes, n_features = 5, 7, 12
    tensor_3d = rng.normal(size=(n_samples, n_classes, n_features + 1))
    flat_2d = tensor_3d.reshape(n_samples, n_classes * (n_features + 1))

    mat_from_2d = evaluate_shap.compute_multiclass_shap_matrix(flat_2d, n_features, n_classes)
    mat_from_3d = evaluate_shap.compute_multiclass_shap_matrix(tensor_3d, n_features, n_classes)
    assert mat_from_2d.shape == (n_classes, n_features)
    assert np.allclose(mat_from_2d, mat_from_3d)
    assert np.allclose(mat_from_2d, np.mean(np.abs(tensor_3d[:, :, :-1]), axis=0))

    with pytest.raises(ValueError):
        evaluate_shap.compute_multiclass_shap_matrix(np.zeros((3, 10)), n_features, n_classes)


def test_shap_beeswarm_and_multiclass_outputs(tmp_path, monkeypatch):
    rng = np.random.default_rng(42)
    sample_df = evaluate_shap.load_shap_sample(sample_size=60, sample_csv=SAMPLE_CSV)
    X_fake = rng.normal(size=(len(sample_df), len(ALL_FEATURES)))
    shap_fake = rng.normal(size=(len(sample_df), len(ALL_FEATURES)))

    beeswarm_png = tmp_path / "fig24b_shap_beeswarm.png"
    evaluate_shap.plot_binary_beeswarm(shap_fake, X_fake, list(ALL_FEATURES), str(beeswarm_png))
    assert beeswarm_png.exists() and beeswarm_png.stat().st_size > 1000

    class FakeBooster:
        def predict(self, X, pred_contrib=False):
            assert pred_contrib is True
            return rng.normal(size=(X.shape[0], 7 * (len(ALL_FEATURES) + 1)))

    fake_bundle = {
        "model": SimpleNamespace(booster_=FakeBooster(), n_classes_=7),
        "ordinal_encoder": object(),
        "features": list(ALL_FEATURES),
        "classes": list(evaluate_shap.DEFAULT_MULTICLASS_LABELS),
    }
    monkeypatch.setattr(evaluate_shap.joblib, "load", lambda _p: fake_bundle)
    monkeypatch.setattr(evaluate_shap, "extract_features", lambda df, _enc: np.zeros((len(df), len(ALL_FEATURES))))
    dummy_bundle_path = tmp_path / "fake_mc.joblib"
    dummy_bundle_path.write_bytes(b"placeholder")

    mc_csv = tmp_path / "shap_multiclass_importance.csv"
    mc_fig = tmp_path / "fig24c_shap_multiclass_heatmap.png"
    df_mc = evaluate_shap.run_multiclass_shap(
        sample_df,
        mc_bundle_path=str(dummy_bundle_path),
        out_csv=str(mc_csv),
        out_fig=str(mc_fig),
    )
    assert df_mc.shape == (7, len(ALL_FEATURES))
    assert mc_csv.exists() and mc_fig.exists() and mc_fig.stat().st_size > 1000


def test_eda_scenario_family_map_covers_all_23_scenarios(tmp_path):
    fmap = generate_eda_figures.load_scenario_family_map()
    inv = pd.read_csv(generate_eda_figures.INVENTORY_23_CSV)
    assert len(inv) == 23
    for tag in inv["Scenario_Tag"]:
        assert tag in fmap, f"Missing mapping for {tag}"
    assert fmap["CTU-IoT-Malware-Capture-36-1"] == "Okiru (Cap-36-1)"
    assert fmap["CTU-Honeypot-Capture-7-1"] == "Benign (Honeypot-7-1)"
    assert fmap["Mirai-48"] == "Mirai (Capture-48)"

    df_eda = generate_eda_figures.load_eda_sample(n_rows=500, input_csv=SAMPLE_CSV)
    assert len(df_eda) == 500
    generate_eda_figures.plot_fig14_botnet_family_breakdown(df_eda, output_dir=str(tmp_path))
    fig14 = tmp_path / "fig14_botnet_family_breakdown.png"
    assert fig14.exists() and fig14.stat().st_size > 1000


def test_red_team_blackbox_okiru_and_blue_team_port_52869(monkeypatch):
    assert 52869 in blue_sensor.DEFAULT_SENSOR_PORTS

    called = []
    monkeypatch.setattr(
        red_box,
        "_tcp_port_scan",
        lambda target_ip, ports, scenario: (called.append((target_ip, tuple(ports), scenario)) or [{"scenario": scenario}]),
    )
    out = red_box.run_scenario("okiru_scan", "127.0.0.1")
    assert out == [{"scenario": "okiru_scan"}]
    assert called == [("127.0.0.1", (2323, 37215, 52869, 8080, 8088), "okiru_scan")]
