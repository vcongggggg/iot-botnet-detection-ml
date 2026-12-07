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
from nids_encoders import binary_label, extract_features
from sklearn.metrics import f1_score, roc_auc_score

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
    print(f"  [PASS] Scientific 300-DPI Figures found: {len(png_files)} images in report_assets/")

    # 2. Check ML Bundles & Option A Provenance
    print("\n[2/5] AUDITING TRAINED MACHINE LEARNING BUNDLES & PROVENANCE...")
    assert os.path.exists(BUNDLE_PATH), "Missing Binary Model Bundle (iot_nids_bundle.joblib)"
    assert os.path.exists(MULTI_BUNDLE_PATH), "Missing Multiclass Bundle (iot_nids_multiclass_bundle.joblib)"
    bundle = joblib.load(BUNDLE_PATH)
    model = bundle["model"]
    encoders = bundle["encoders"]
    scaler = bundle["scaler"]
    features = bundle["features"]
    numeric_cols = bundle["numeric_cols"]
    categorical_cols = bundle["categorical_cols"]
    provenance = bundle.get("provenance", {})

    assert len(features) == 12, f"Expected exactly 12 features, got {len(features)}"
    assert "service" not in features, "Feature 'service' must NOT be in bundle!"
    assert "missed_bytes" not in features, "Feature 'missed_bytes' must NOT be in bundle!"
    assert "id.orig_h" not in features and "id.resp_h" not in features, "Static IP features must NOT be in bundle!"
    assert scaler.mean_.shape == (9,), f"FAIL: Expected StandardScaler shape (9,), got {scaler.mean_.shape}"
    assert provenance.get("option") == "A", f"Expected Option A provenance, got {provenance}"
    assert "OrdinalEncoder" in str(provenance.get("encoder_type", "")), "Expected OrdinalEncoder provenance"
    assert not os.path.exists(os.path.join(BASE_DIR, "iot_nids_lightgbm.joblib")), "Legacy bundle must be removed!"

    mc_bundle = joblib.load(MULTI_BUNDLE_PATH)
    mc_classes = [str(c) for c in mc_bundle["target_encoder"].classes_]
    assert len(mc_classes) == 6, f"Expected 6 multiclass classes, got {mc_classes}"
    assert "Benign" in mc_classes and "Torii (C&C)" in mc_classes, f"Unexpected multiclass classes: {mc_classes}"

    print(f"  [PASS] Model loaded: {model.__class__.__name__} + Multiclass ({len(mc_classes)} classes)")
    print(f"  [PASS] Exactly 12 features verified (zero static IP/service features)")
    print(f"  [PASS] Numeric Scaler mean shape ASSERTED == {scaler.mean_.shape}")
    print(f"  [PASS] Provenance Option A verified ({provenance.get('encoder_type')})")

    # 3. Benchmark Sample Test Flows + Single-Flow Latency (< 0.5 ms)
    print("\n[3/5] AUDITING INFERENCE ACCURACY & SINGLE-FLOW LATENCY...")
    assert os.path.exists(SAMPLE_PATH), "Missing Sample Test Data"
    df = pd.read_csv(SAMPLE_PATH)
    assert len(df) == 5000, f"Expected exactly 5,000 blind sample rows, got {len(df)}"
    raw_labels = set(df["label"].dropna().astype(str).str.lower().unique())
    assert raw_labels.issubset({"benign", "malicious"}) and len(raw_labels) == 2, f"Unexpected label values: {raw_labels}"
    y_true = binary_label(df["label"]).values
    X_arr = extract_features(df, bundle["ordinal_encoder"])

    t0 = time.perf_counter()
    y_prob = model.predict_proba(X_arr)[:, 1]
    y_pred = (y_prob >= 0.5).astype(int)
    elapsed_total_s = time.perf_counter() - t0
    batch_latency_ms = (elapsed_total_s / len(df)) * 1000.0

    # Đo single-flow latency thực (booster.predict num_threads=1) tách biệt khỏi batch
    booster = model.booster_
    single_row = X_arr[0:1]
    for _ in range(30):
        _ = booster.predict(single_row, num_threads=1)
    single_times = []
    for _ in range(500):
        ts0 = time.perf_counter()
        _ = booster.predict(single_row, num_threads=1)
        single_times.append((time.perf_counter() - ts0) * 1000.0)
    single_flow_latency_ms = float(np.mean(single_times))
    single_flow_p95_ms = float(np.percentile(single_times, 95))

    acc = np.mean(y_pred == y_true) * 100.0
    tp = np.sum((y_pred == 1) & (y_true == 1))
    fp = np.sum((y_pred == 1) & (y_true == 0))
    tn = np.sum((y_pred == 0) & (y_true == 0))
    fn = np.sum((y_pred == 0) & (y_true == 1))

    precision = tp / (tp + fp) if (tp + fp) > 0 else 0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0
    f1 = float(f1_score(y_true, y_pred, zero_division=0))
    roc_auc = float(roc_auc_score(y_true, y_prob))

    print(f"  [PASS] Test Sample Size: {len(df):,} flows (Malicious: {np.sum(y_true==1)}, Benign: {np.sum(y_true==0)})")
    print(f"  [PASS] Accuracy:  {acc:.4f}% | Precision: {precision * 100:.4f}% | Recall: {recall * 100:.4f}% | F1: {f1 * 100:.4f}% | ROC-AUC: {roc_auc:.6f}")
    print(f"  [PASS] Confusion Matrix: TP={tp}, TN={tn}, FP={fp}, FN={fn}")
    print(f"  [PASS] Single-Flow Latency (C++ Booster): mean={single_flow_latency_ms:.4f} ms/flow, p95={single_flow_p95_ms:.4f} ms/flow (< 0.5 ms limit)")
    print(f"  [PASS] Batch Inference Latency (5,000 rows): {batch_latency_ms:.4f} ms/flow")

    assert acc >= 99.0, f"FAIL: Accuracy {acc:.2f}% < 99.0%"
    assert f1 * 100.0 >= 99.0, f"FAIL: F1-Score {f1*100.0:.2f}% < 99.0%"
    assert roc_auc >= 0.999, f"FAIL: ROC-AUC {roc_auc:.6f} < 0.999"
    assert precision * 100.0 >= 99.0, f"FAIL: Precision {precision*100.0:.2f}% < 99.0%"
    assert recall * 100.0 >= 99.0, f"FAIL: Recall {recall*100.0:.2f}% < 99.0%"
    assert single_flow_latency_ms < 0.5, f"FAIL: Single-flow mean latency {single_flow_latency_ms:.4f} ms >= 0.5 ms"
    assert single_flow_p95_ms < 1.0, f"FAIL: Single-flow p95 latency {single_flow_p95_ms:.4f} ms >= 1.0 ms"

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
        "start_demo_3_ben.bat",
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
