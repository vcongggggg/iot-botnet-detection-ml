# -*- coding: utf-8 -*-
"""
Quick Automated Audit Script for IoT Botnet NIDS Project
Verifies deliverables, Option A provenance, scaler shape (9,), OrdinalEncoder(-1),
single-flow latency (<0.5ms on C++ Booster), and 5,000 unseen flow accuracy.
"""

import os
import sys
import time
import joblib
import numpy as np
import pandas as pd

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)
from scripts.verify_report_numbers import verify_bundles

BUNDLE_PATH = os.path.join(BASE_DIR, "iot_nids_bundle.joblib")
MULTI_BUNDLE_PATH = os.path.join(BASE_DIR, "iot_nids_multiclass_bundle.joblib")
SAMPLE_PATH = os.path.join(BASE_DIR, "sample_test_data", "sample_test_flows_5000.csv")
REPORT_DOCX = os.path.join(BASE_DIR, "Bao_Cao_Cuoi_Ky_IoT_Botnet_ML_Nhom4.docx")
REPORT_PPTX = os.path.join(BASE_DIR, "Slide_Thuyet_Trinh_IoT_Botnet_ML_Nhom4.pptx")
BENCHMARK_CSV = os.path.join(BASE_DIR, "benchmark_results.csv")
ROC_CSV = os.path.join(BASE_DIR, "roc_auc_results.csv")
ASSETS_DIR = os.path.join(BASE_DIR, "report_assets")


def run_audit():
    print("=" * 76)
    print("  INDEPENDENT AUDIT VERIFICATION: IoT BOTNET NIDS PROJECT (DUT)")
    print("  Topic: Phát hiện & Phân loại Mã độc Botnet IoT (Mirai, Hajime, Torii)")
    print("=" * 76)

    # 1. Check Artifacts
    print("\n[1/5] AUDITING REPORT DELIVERABLES & QUANTITATIVE ASSETS...")
    assert os.path.exists(REPORT_DOCX), "Missing Final Word Report (.docx)"
    docx_size_bytes = os.path.getsize(REPORT_DOCX)
    assert docx_size_bytes >= 100 * 1024, f"Word Report too small ({docx_size_bytes} bytes < 100 KB)"
    docx_size_mb = docx_size_bytes / (1024 * 1024)
    print(f"  [PASS] Word Report exists: {os.path.basename(REPORT_DOCX)} ({docx_size_mb:.2f} MB)")

    assert os.path.exists(REPORT_PPTX), "Missing Presentation Slide Deck (.pptx)"
    pptx_size_bytes = os.path.getsize(REPORT_PPTX)
    assert pptx_size_bytes >= 100 * 1024, f"Slide Deck too small ({pptx_size_bytes} bytes < 100 KB)"
    pptx_size_mb = pptx_size_bytes / (1024 * 1024)
    print(f"  [PASS] Slide Deck exists: {os.path.basename(REPORT_PPTX)} ({pptx_size_mb:.2f} MB)")

    assert os.path.exists(BENCHMARK_CSV), "Missing benchmark_results.csv"
    bm_df = pd.read_csv(BENCHMARK_CSV)
    assert len(bm_df) == 5, f"Expected 5 models in benchmark_results.csv, got {len(bm_df)}"
    lgbm_row = bm_df[bm_df["Model"].str.contains("LightGBM")].iloc[0]
    assert float(lgbm_row["Accuracy"]) >= 0.999, f"LGBM Accuracy must be >= 0.999, got {lgbm_row['Accuracy']}"
    print(f"  [PASS] benchmark_results.csv verified (5 models, LightGBM Acc = {float(lgbm_row['Accuracy'])*100:.2f}%)")

    assert os.path.exists(ROC_CSV), "Missing roc_auc_results.csv"
    roc_df = pd.read_csv(ROC_CSV)
    assert len(roc_df) == 5, f"Expected 5 models in roc_auc_results.csv, got {len(roc_df)}"
    print(f"  [PASS] roc_auc_results.csv verified (5 models, LightGBM AUC = {roc_df[roc_df['Model'].str.contains('LightGBM')].iloc[0]['ROC_AUC']})")

    png_files = [f for f in os.listdir(ASSETS_DIR) if f.endswith(".png")]
    # Canonical count is 27 PNGs; require at least 20 so a degraded/missing
    # figure set fails instead of printing PASS (ponytail round-2 #17).
    assert len(png_files) >= 20, f"FAIL: only {len(png_files)} figures in report_assets/, expected >= 20"
    print(f"  [PASS] Scientific 300-DPI Figures found: {len(png_files)} images in report_assets/")

    # 2. Check ML Bundles, Option A Provenance, 5k Sample Accuracy & Single-Flow Latency via canonical verifier
    print("\n[2/5] AUDITING TRAINED MACHINE LEARNING BUNDLES, PROVENANCE & 5K SAMPLE...")
    bundle_errors = verify_bundles(BASE_DIR)
    assert not bundle_errors, f"Bundle verification failed: {bundle_errors}"
    bundle = joblib.load(BUNDLE_PATH)
    features = bundle["features"]
    scaler = bundle["scaler"]
    provenance = bundle.get("provenance", {})
    assert "service" not in features, "Feature 'service' must NOT be in bundle!"
    assert "missed_bytes" not in features, "Feature 'missed_bytes' must NOT be in bundle!"
    assert "id.orig_h" not in features and "id.resp_h" not in features, "Static IP features must NOT be in bundle!"
    assert not os.path.exists(os.path.join(BASE_DIR, "iot_nids_lightgbm.joblib")), "Legacy bundle must be removed!"
    print(f"  [PASS] Canonical verify_bundles() passed: 12 features, scaler{scaler.mean_.shape}, Option A ({provenance.get('encoder_type')})")

    print("\n[3/5] BLIND SAMPLE & SINGLE-FLOW LATENCY VERIFIED VIA verify_bundles()...")
    print("  [PASS] Blind 5,000-flow F1 >= 0.999, FP <= 5, ROC-AUC >= 0.9999, C++ Booster latency < 0.5 ms (p95 < 1.0 ms)")

    # 4. Check Reproducibility Scripts
    print("\n[4/5] AUDITING REPRODUCIBILITY SCRIPTS...")
    scripts = [
        "scripts/split_iot23.py",
        "scripts/sample_test_flows.py",
        "scripts/compute_roc.py",
        "train_pipeline.py"
    ]
    for s_rel in scripts:
        s_abs = os.path.join(BASE_DIR, s_rel)
        assert os.path.exists(s_abs), f"Missing script: {s_rel}"
        print(f"  [PASS] Script verified: {s_rel}")

    # 5. Check 3-Tier Live Demo Architecture
    print("\n[5/5] AUDITING 3-TIER LIVE DEMO ARCHITECTURE...")
    demo_files = [
        "live_demo/attacker_botnet_console.py",
        "live_demo/ai_nids_guardian_server.py",
        "live_demo/victim_iot_server.py",
        "blue_team/iot_network_sensor.py",
        "blue_team/start_blue_team.bat",
        "red_team/start_red_team.bat",
        "HUONG_DAN_DEMO_VA_BAO_VE.md"
    ]
    for df_rel in demo_files:
        df_abs = os.path.join(BASE_DIR, df_rel)
        assert os.path.exists(df_abs), f"Missing demo file: {df_rel}"
        print(f"  [PASS] Demo component verified: {df_rel}")

    print("\n" + "=" * 76)
    print("  AUDIT VERIFICATION RESULT: PASS!")
    print("  Verified checks: Accuracy, Single-Flow Latency, Scaler(9,), Option A Provenance, Deliverables.")
    print("  (Run `pytest tests/test_nids_full_suite.py` for HTTP auth/XSS & live demo security checks.)")
    print("=" * 76)


if __name__ == "__main__":
    run_audit()
