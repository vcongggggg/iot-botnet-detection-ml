# -*- coding: utf-8 -*-
"""
Comprehensive Canonical Consistency Verifier for IoT-NIDS Pipeline (Option B - 23 Scenarios V2.2).

Verifies consistency across:
1. Experimental CSVs & JSON summary (`benchmark_results.csv`, `roc_auc_results.csv`,
   `multiclass_evaluation_results.csv`, `ablation_study_results.csv`,
   `permutation_importance_results.csv`, `ood_evaluation_results.csv`,
   `shap_feature_importance.csv`, `demo_results_summary.json`).
2. Serialized model bundles (`iot_nids_bundle.joblib`, `iot_nids_multiclass_bundle.joblib`).
3. Final DOCX report (`Bao_Cao_Cuoi_Ky_IoT_Botnet_ML_Nhom4.docx`).
4. Final PPTX slide deck (`Slide_Thuyet_Trinh_IoT_Botnet_ML_Nhom4.pptx`).
5. Exported PDFs (`Bao_Cao_Cuoi_Ky_IoT_Botnet_ML_Nhom4.pdf`,
   `Slide_Thuyet_Trinh_IoT_Botnet_ML_Nhom4.pdf`).
6. Markdown documentation and live demo Guardian server
   (`live_demo/ai_nids_guardian_server.py`).
7. Optional Git working tree cleanliness (`--check-git-clean`).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import time
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile
from typing import Iterable, List, Sequence, Tuple

import docx
import joblib
import numpy as np
import pandas as pd
from pptx import Presentation
from pypdf import PdfReader
from sklearn.metrics import f1_score, roc_auc_score

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")


def _require_file(path: str, label: str) -> None:
    if not os.path.isfile(path):
        raise FileNotFoundError(f"Missing required file [{label}]: {path}")


def _find_context_snippet(text: str, start: int, end: int, radius: int = 45) -> str:
    lo = max(0, start - radius)
    hi = min(len(text), end + radius)
    return text[lo:hi].replace("\n", " ").replace("\r", " ")


def _find_banned_tokens(
    text: str,
    banned_tokens: Sequence[str],
    regex_tokens: Sequence[Tuple[str, str]] = (),
) -> List[str]:
    """Return descriptive errors for any banned stale substring or pattern found."""
    hits: List[str] = []
    for token in banned_tokens:
        idx = text.find(token)
        if idx != -1:
            snippet = _find_context_snippet(text, idx, idx + len(token))
            hits.append(f"stale token '{token}' found near: ...{snippet}...")
    for label, pattern in regex_tokens:
        match = re.search(pattern, text)
        if match:
            snippet = _find_context_snippet(text, match.start(), match.end())
            hits.append(f"stale token '{label}' found near: ...{snippet}...")
    return hits


def _assert_all_present(text: str, required_tokens: Iterable[str], source_label: str) -> List[str]:
    errors: List[str] = []
    for token in required_tokens:
        if token not in text:
            errors.append(f"[{source_label}] missing canonical marker: '{token}'")
    return errors


def _assert_any_groups_present(
    text: str,
    marker_groups: Sequence[Tuple[str, ...]],
    source_label: str,
) -> List[str]:
    """Ensure at least one alternative from each marker group appears in text."""
    errors: List[str] = []
    for alternatives in marker_groups:
        if not any(alt in text for alt in alternatives):
            errors.append(f"[{source_label}] missing canonical marker (expected one of {alternatives})")
    return errors


def verify_tables_and_json(base_dir: str) -> List[str]:
    """Check all canonical CSVs and demo_results_summary.json."""
    errors: List[str] = []

    # 1. benchmark_results.csv
    bench_path = os.path.join(base_dir, "benchmark_results.csv")
    _require_file(bench_path, "benchmark_results.csv")
    df_bench = pd.read_csv(bench_path)
    req_bench_cols = {
        "Model",
        "Accuracy",
        "Precision",
        "Recall",
        "F1-Score",
        "Train_Time_s",
        "Inference_Time_s",
    }
    if not req_bench_cols.issubset(df_bench.columns):
        errors.append(f"benchmark_results.csv missing columns: {req_bench_cols - set(df_bench.columns)}")
    else:
        lr_rows = df_bench[df_bench["Model"] == "Logistic Regression"]
        lgbm_rows = df_bench[df_bench["Model"] == "LightGBM"]
        if lr_rows.empty:
            errors.append("benchmark_results.csv missing 'Logistic Regression' row")
        else:
            lr_acc = float(lr_rows.iloc[0]["Accuracy"])
            if not math.isclose(lr_acc, 0.992484, abs_tol=1e-4):
                errors.append(f"benchmark_results.csv LR Accuracy={lr_acc:.6f}, expected ~0.992484 (99.25%)")

        if lgbm_rows.empty:
            errors.append("benchmark_results.csv missing 'LightGBM' row")
        else:
            lgbm_time = float(lgbm_rows.iloc[0]["Train_Time_s"])
            lgbm_f1 = float(lgbm_rows.iloc[0]["F1-Score"])
            if not (40.0 <= lgbm_time <= 50.0):
                errors.append(f"benchmark_results.csv LightGBM Train_Time_s={lgbm_time:.4f}, expected ~45.24s in [40, 50]")
            if not math.isclose(lgbm_f1, 0.9999538, abs_tol=1e-4):
                errors.append(f"benchmark_results.csv LightGBM F1-Score={lgbm_f1:.6f}, expected ~0.999954 (99.9954%)")

    # 2. roc_auc_results.csv
    roc_path = os.path.join(base_dir, "roc_auc_results.csv")
    _require_file(roc_path, "roc_auc_results.csv")
    df_roc = pd.read_csv(roc_path)
    if not {"Model", "ROC_AUC", "PR_AUC"}.issubset(df_roc.columns):
        errors.append("roc_auc_results.csv missing required columns Model/ROC_AUC/PR_AUC")
    else:
        lgbm_roc_rows = df_roc[df_roc["Model"] == "LightGBM"]
        lr_roc_rows = df_roc[df_roc["Model"] == "Logistic Regression"]
        if lgbm_roc_rows.empty:
            errors.append("roc_auc_results.csv missing LightGBM row")
        else:
            lgbm_roc = float(lgbm_roc_rows.iloc[0]["ROC_AUC"])
            lgbm_pr = float(lgbm_roc_rows.iloc[0]["PR_AUC"])
            if not math.isclose(lgbm_roc, 0.999998, abs_tol=5e-5):
                errors.append(f"roc_auc_results.csv LGBM ROC_AUC={lgbm_roc:.6f}, expected ~0.999998")
            if not math.isclose(lgbm_pr, 1.000000, abs_tol=5e-5):
                errors.append(f"roc_auc_results.csv LGBM PR_AUC={lgbm_pr:.6f}, expected ~1.000000")
        if lr_roc_rows.empty:
            errors.append("roc_auc_results.csv missing Logistic Regression row")
        else:
            lr_roc = float(lr_roc_rows.iloc[0]["ROC_AUC"])
            if not math.isclose(lr_roc, 0.962827, abs_tol=1e-4):
                errors.append(f"roc_auc_results.csv LR ROC_AUC={lr_roc:.6f}, expected ~0.962827")

    # 3. multiclass_evaluation_results.csv
    mc_path = os.path.join(base_dir, "multiclass_evaluation_results.csv")
    _require_file(mc_path, "multiclass_evaluation_results.csv")
    df_mc = pd.read_csv(mc_path)
    mc_rows = df_mc[df_mc["Evaluation_Section"] == "Multiclass_Classifier_7_Classes"]
    if len(mc_rows) != 7:
        errors.append(f"multiclass_evaluation_results.csv expected 7 Multiclass rows, got {len(mc_rows)}")
    else:
        macro_f1_pct = float(mc_rows["F1_Score"].astype(float).mean() * 100.0)
        if not math.isclose(macro_f1_pct, 98.59, abs_tol=0.05):
            errors.append(
                f"multiclass_evaluation_results.csv computed Macro Avg F1={macro_f1_pct:.4f}%, expected ~98.59%"
            )
    benign_rows = df_mc[
        (df_mc["Evaluation_Section"] == "Binary_Model_Per_Family")
        & (df_mc["Class_or_Scenario"] == "Benign")
    ]
    if benign_rows.empty:
        errors.append("multiclass_evaluation_results.csv missing Binary_Model_Per_Family Benign row")
    else:
        benign_tnr = float(benign_rows.iloc[0]["Rate_Percent"])
        benign_fpr = 100.0 - benign_tnr
        if not math.isclose(benign_tnr, 99.8616, abs_tol=0.02):
            errors.append(f"multiclass_evaluation_results.csv Benign TNR={benign_tnr:.4f}%, expected ~99.86%")
        if not math.isclose(benign_fpr, 0.1384, abs_tol=0.02):
            errors.append(f"multiclass_evaluation_results.csv Benign FPR={benign_fpr:.4f}%, expected ~0.14%")

    # 4. ablation_study_results.csv
    abl_path = os.path.join(base_dir, "ablation_study_results.csv")
    _require_file(abl_path, "ablation_study_results.csv")
    df_abl = pd.read_csv(abl_path)
    base_rows = df_abl[df_abl["Scenario"].astype(str).str.contains("Baseline", na=False)]
    ports_rows = df_abl[df_abl["Scenario"].astype(str).str.contains("Drop Both Ports", na=False)]
    if base_rows.empty:
        errors.append("ablation_study_results.csv missing Baseline scenario")
    else:
        base_f1 = float(base_rows.iloc[0]["F1_Score"])
        if not math.isclose(base_f1, 0.9999538, abs_tol=1e-4):
            errors.append(f"ablation_study_results.csv Baseline F1={base_f1:.6f}, expected ~0.999954")
    if ports_rows.empty:
        errors.append("ablation_study_results.csv missing 'Drop Both Ports' scenario")
    else:
        ports_f1 = float(ports_rows.iloc[0]["F1_Score"])
        ports_delta = float(ports_rows.iloc[0]["Delta_F1_Percent"])
        if not math.isclose(ports_f1, 0.9967179, abs_tol=1e-4):
            errors.append(f"ablation_study_results.csv Drop Both Ports F1={ports_f1:.6f}, expected ~0.996718")
        if not math.isclose(ports_delta, -0.3236, abs_tol=1e-3):
            errors.append(f"ablation_study_results.csv Drop Both Ports Delta={ports_delta:.4f}%, expected ~-0.3236%")

    # 5. permutation_importance_results.csv
    perm_path = os.path.join(base_dir, "permutation_importance_results.csv")
    _require_file(perm_path, "permutation_importance_results.csv")
    df_perm = pd.read_csv(perm_path)
    if len(df_perm) != 12 or df_perm["Feature"].nunique() != 12:
        errors.append(f"permutation_importance_results.csv expected 12 unique features, got {len(df_perm)}")
    else:
        df_perm_sorted = df_perm.sort_values("Importance_Mean", ascending=False).reset_index(drop=True)
        top_feat = str(df_perm_sorted.iloc[0]["Feature"])
        top_val = float(df_perm_sorted.iloc[0]["Importance_Mean"])
        if top_feat != "id.resp_p":
            errors.append(f"permutation_importance_results.csv top feature='{top_feat}', expected 'id.resp_p'")
        if not math.isclose(top_val, 0.035207, abs_tol=1e-3):
            errors.append(f"permutation_importance_results.csv top Importance_Mean={top_val:.6f}, expected ~0.0352")

    # 6. ood_evaluation_results.csv
    ood_path = os.path.join(base_dir, "ood_evaluation_results.csv")
    _require_file(ood_path, "ood_evaluation_results.csv")
    df_ood = pd.read_csv(ood_path)
    req_ood_cols = {"Scenario", "Train_Samples", "PR_AUC", "FPR", "FNR"}
    if not req_ood_cols.issubset(df_ood.columns):
        errors.append(f"ood_evaluation_results.csv missing columns: {req_ood_cols - set(df_ood.columns)}")
    else:
        expected_scenarios = {
            "LOSO_Hakai",
            "LOSO_Muhstik",
            "LOSO_Mirai-Var",
            "LOSO_Torii",
            "LOSO_Okiru",
            "Deployed_Bundle_on_Torii_Raw",
            "Strict_OOD_on_Torii_Raw",
        }
        present_scenarios = set(df_ood["Scenario"].astype(str))
        missing_ood = sorted(expected_scenarios - present_scenarios)
        if missing_ood:
            errors.append(f"ood_evaluation_results.csv missing scenarios: {missing_ood}")
        if df_ood[list(req_ood_cols)].isna().any().any():
            errors.append("ood_evaluation_results.csv contains NaN in required metric columns")
        # Metric values must be in [0, 1] (ponytail round-2 #17): a degraded
        # or corrupted OOD artifact (e.g. PR_AUC > 1, negative FPR) fails
        # instead of passing on scenario presence alone. Exact OOD values
        # are NOT pinned — they may legitimately shift on retrain.
        for col in ("PR_AUC", "FPR", "FNR", "F1_Score", "ROC_AUC", "Accuracy"):
            if col in df_ood.columns:
                vals = pd.to_numeric(df_ood[col], errors="coerce")
                if vals.isna().any() or ((vals < 0) | (vals > 1)).any():
                    errors.append(f"ood_evaluation_results.csv column {col} out of [0, 1]")

    # 7. shap_feature_importance.csv
    shap_path = os.path.join(base_dir, "shap_feature_importance.csv")
    _require_file(shap_path, "shap_feature_importance.csv")
    df_shap = pd.read_csv(shap_path)
    if len(df_shap) != 12 or df_shap["Feature"].nunique() != 12:
        errors.append(f"shap_feature_importance.csv expected 12 unique features, got {len(df_shap)}")
    else:
        df_shap_sorted = df_shap.sort_values("Mean_Abs_SHAP", ascending=False).reset_index(drop=True)
        r1_feat, r1_val = str(df_shap_sorted.iloc[0]["Feature"]), float(df_shap_sorted.iloc[0]["Mean_Abs_SHAP"])
        r2_feat, r2_val = str(df_shap_sorted.iloc[1]["Feature"]), float(df_shap_sorted.iloc[1]["Mean_Abs_SHAP"])
        if r1_feat != "id.resp_p" or not math.isclose(r1_val, 1.3935, abs_tol=0.01):
            errors.append(f"shap_feature_importance.csv rank1=({r1_feat}, {r1_val:.4f}), expected ('id.resp_p', ~1.3935)")
        if r2_feat != "id.orig_p" or not math.isclose(r2_val, 0.9372, abs_tol=0.01):
            errors.append(f"shap_feature_importance.csv rank2=({r2_feat}, {r2_val:.4f}), expected ('id.orig_p', ~0.9372)")

    # 8. demo_results_summary.json
    demo_path = os.path.join(base_dir, "demo_results_summary.json")
    _require_file(demo_path, "demo_results_summary.json")
    with open(demo_path, "r", encoding="utf-8") as f:
        demo_data = json.load(f)

    lat = demo_data.get("e2e_http_latency_ms")
    if not isinstance(lat, dict) or "mean" not in lat or "p95" not in lat:
        errors.append("demo_results_summary.json missing valid 'e2e_http_latency_ms' dict with mean & p95")
    else:
        try:
            mean_ms = float(lat["mean"])
            p95_ms = float(lat["p95"])
            if not (0.0 < mean_ms <= 20.0 and mean_ms <= p95_ms <= 50.0):
                errors.append(
                    f"demo_results_summary.json HTTP E2E latency out of tight bounds (<=20/<=50 ms): mean={mean_ms}, p95={p95_ms}"
                )
        except (ValueError, TypeError):
            errors.append("demo_results_summary.json non-numeric latency values")

    for mode, expected_blocked in [("ml_only", 27), ("hybrid_l2", 28)]:
        mode_data = demo_data.get(mode)
        if not isinstance(mode_data, dict):
            errors.append(f"demo_results_summary.json missing '{mode}' object")
            continue
        ema_val = mode_data.get("guardian_avg_inference_ms")
        try:
            ema_f = float(ema_val)
            if not (0.0 < ema_f < 1.0):
                errors.append(f"demo_results_summary.json '{mode}' guardian_avg_inference_ms={ema_f} expected in (0, 1.0) ms")
        except (ValueError, TypeError):
            errors.append(f"demo_results_summary.json '{mode}' missing numeric guardian_avg_inference_ms")

        for key in ("ml_direct_detections", "ml_direct_total", "ml_direct_rate_pct"):
            if key not in mode_data or mode_data[key] is None:
                errors.append(f"demo_results_summary.json '{mode}' missing top-level '{key}'")
        if mode_data.get("ml_direct_detections") != 23:
            errors.append(
                f"demo_results_summary.json '{mode}' ml_direct_detections={mode_data.get('ml_direct_detections')}, expected 23"
            )
        if mode_data.get("ml_direct_total") != 28:
            errors.append(
                f"demo_results_summary.json '{mode}' ml_direct_total={mode_data.get('ml_direct_total')}, expected 28"
            )

        runs = mode_data.get("runs", [])
        if len(runs) != 3:
            errors.append(f"demo_results_summary.json '{mode}' expected 3 runs, got {len(runs)}")
        else:
            req_run_keys = (
                "ml_direct_detections",
                "ml_direct_total",
                "l2_only_blocked",
                "gate_reblocked",
                "dashboard_malicious_count",
                "dashboard_blocked_requests",
                "benign_ml_direct_fp",
            )
            for idx, run in enumerate(runs, start=1):
                if run.get("blocked") != expected_blocked or run.get("total") != 28:
                    errors.append(
                        f"demo_results_summary.json '{mode}' run {idx}: blocked={run.get('blocked')}/{run.get('total')}, "
                        f"expected {expected_blocked}/28"
                    )
                if run.get("benign_blocked") != 0:
                    errors.append(
                        f"demo_results_summary.json '{mode}' run {idx}: benign_blocked={run.get('benign_blocked')}, expected 0"
                    )
                missing_keys = [k for k in req_run_keys if k not in run or run[k] is None]
                if missing_keys:
                    errors.append(
                        f"demo_results_summary.json '{mode}' run {idx}: missing keys {missing_keys}"
                    )
                    continue
                if run["ml_direct_total"] != 28:
                    errors.append(
                        f"demo_results_summary.json '{mode}' run {idx}: ml_direct_total={run['ml_direct_total']}, expected 28"
                    )
                if run["benign_ml_direct_fp"] != 0:
                    errors.append(
                        f"demo_results_summary.json '{mode}' run {idx}: benign_ml_direct_fp={run['benign_ml_direct_fp']}, expected 0"
                    )
                expected_ml_direct = run["dashboard_malicious_count"] - run["l2_only_blocked"]
                if run["ml_direct_detections"] != expected_ml_direct:
                    errors.append(
                        f"demo_results_summary.json '{mode}' run {idx}: "
                        f"ml_direct_detections={run['ml_direct_detections']} != "
                        f"dashboard_malicious_count({run['dashboard_malicious_count']}) - l2_only_blocked({run['l2_only_blocked']})"
                    )

        per_scenario = mode_data.get("per_scenario")
        if not isinstance(per_scenario, dict) or not per_scenario:
            errors.append(f"demo_results_summary.json '{mode}' missing non-empty 'per_scenario' dict")
        else:
            for scen_name, scen_data in per_scenario.items():
                if not isinstance(scen_data, dict):
                    errors.append(
                        f"demo_results_summary.json '{mode}' per_scenario['{scen_name}'] is not a dict"
                    )
                    continue
                for key in ("mean_ml_direct_detections", "ml_direct_rate_pct"):
                    if key not in scen_data or scen_data[key] is None:
                        errors.append(
                            f"demo_results_summary.json '{mode}' per_scenario['{scen_name}'] missing '{key}'"
                        )

    return errors


def verify_bundles(base_dir: str) -> List[str]:
    """Check binary and multiclass joblib bundles."""
    errors: List[str] = []
    if base_dir not in sys.path:
        sys.path.insert(0, base_dir)
    if os.path.isfile(os.path.join(base_dir, "nids_encoders.py")):
        import nids_encoders  # noqa: F401

    bin_path = os.path.join(base_dir, "iot_nids_bundle.joblib")
    mc_path = os.path.join(base_dir, "iot_nids_multiclass_bundle.joblib")
    _require_file(bin_path, "iot_nids_bundle.joblib")
    _require_file(mc_path, "iot_nids_multiclass_bundle.joblib")

    bundle = joblib.load(bin_path)
    scaler_shape = getattr(bundle.get("scaler"), "mean_", None)
    if scaler_shape is None or scaler_shape.shape != (9,):
        errors.append(
            f"iot_nids_bundle.joblib scaler.mean_.shape={getattr(scaler_shape, 'shape', None)}, expected (9,)"
        )
    provenance_opt = bundle.get("provenance", {}).get("option")
    if provenance_opt != "B-23s-Hygiene":
        errors.append(f"iot_nids_bundle.joblib provenance['option']={provenance_opt!r}, expected 'B-23s-Hygiene'")

    feats = bundle.get("features", [])
    if len(feats) != 12:
        errors.append(f"iot_nids_bundle.joblib len(features)={len(feats)}, expected 12")
    else:
        fi_map = dict(zip(feats, bundle["model"].feature_importances_))
        resp_imp = int(fi_map.get("id.resp_p", -1))
        if resp_imp != 2201:
            errors.append(f"iot_nids_bundle.joblib feature_importances_['id.resp_p']={resp_imp}, expected 2201")

    mc_bundle = joblib.load(mc_path)
    mc_classes = list(mc_bundle["target_encoder"].classes_)
    if len(mc_classes) != 7:
        errors.append(f"iot_nids_multiclass_bundle.joblib len(target_encoder.classes_)={len(mc_classes)}, expected 7")
    elif set(str(c) for c in mc_bundle.get("class_names", [])) != set(str(c) for c in mc_classes):
        errors.append("iot_nids_multiclass_bundle.joblib class_names set mismatch with target_encoder")

    # Independent metric recomputation from blind 5,000-flow sample & latency check
    from nids_encoders import binary_label, extract_features
    sample_path = os.path.join(base_dir, "sample_test_data", "sample_test_flows_5000.csv")
    _require_file(sample_path, "sample_test_flows_5000.csv")
    df_s = pd.read_csv(sample_path)
    if len(df_s) != 5000:
        errors.append(f"sample_test_flows_5000.csv expected 5000 rows, got {len(df_s)}")
    else:
        y_s = binary_label(df_s["label"]).values
        X_s = extract_features(df_s, bundle["ordinal_encoder"])
        y_prob_s = bundle["model"].predict_proba(X_s)[:, 1]
        y_pred_s = (y_prob_s >= 0.5).astype(int)
        s_f1 = float(f1_score(y_s, y_pred_s, zero_division=0))
        s_auc = float(roc_auc_score(y_s, y_prob_s))
        # FP from the confusion matrix: canonical blind sample is
        # TP=4000, TN=998, FP=2, FN=0 (F1 99.9750%, ROC-AUC 0.999994).
        # Tight bounds (ponytail round-2 #17) so a degraded bundle fails.
        s_fp = int(((y_s == 0) & (y_pred_s == 1)).sum())
        if not (0.999 <= s_f1 <= 1.0) or s_fp > 5 or s_auc < 0.9999:
            errors.append(
                f"Blind sample recomputed metrics too low: F1={s_f1:.6f}, FP={s_fp}, ROC-AUC={s_auc:.6f}"
            )

        booster = bundle["model"].booster_
        row0 = X_s[0:1]
        for _ in range(20):
            _ = booster.predict(row0, num_threads=1)
        t_list = []
        for _ in range(200):
            t0 = time.perf_counter()
            _ = booster.predict(row0, num_threads=1)
            t_list.append((time.perf_counter() - t0) * 1000.0)
        mean_lat = float(np.mean(t_list))
        p95_lat = float(np.percentile(t_list, 95))
        if mean_lat >= 0.5 or p95_lat >= 1.0:
            errors.append(f"Single-flow latency exceeds bounds: mean={mean_lat:.4f} ms (<0.5), p95={p95_lat:.4f} ms (<1.0)")

    return errors


def _extract_docx_text(docx_path: str) -> Tuple[str, bool, bool, int]:
    """Parse DOCX XML & python-docx structure; return (full_text, has_pg_borders, has_toc, media_count)."""
    # Ensure python-docx can also open the archive cleanly
    doc = docx.Document(docx_path)
    doc_parts: List[str] = []
    for p in doc.paragraphs:
        if p.text:
            doc_parts.append(p.text)
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                if cell.text:
                    doc_parts.append(cell.text)

    has_pg_borders = False
    has_toc = False
    media_count = 0
    xml_text_parts: List[str] = []

    with zipfile.ZipFile(docx_path, "r") as zf:
        names = zf.namelist()
        media_files = [n for n in names if n.startswith("word/media/") and not n.endswith("/")]
        media_count = len(media_files)

        doc_xml_bytes = zf.read("word/document.xml")
        root = ET.fromstring(doc_xml_bytes)
        for elem in root.iter():
            local = elem.tag.split("}", 1)[-1]
            if local == "pgBorders":
                has_pg_borders = True
            elif local == "instrText" and elem.text and "TOC" in elem.text:
                has_toc = True
            elif local == "fldSimple":
                for attr_name, attr_val in elem.attrib.items():
                    if attr_name.split("}", 1)[-1] == "instr" and "TOC" in attr_val:
                        has_toc = True
            elif local == "p":
                p_chunks = [
                    t.text for t in elem.iter() if t.tag.split("}", 1)[-1] == "t" and t.text
                ]
                if p_chunks:
                    xml_text_parts.append("".join(p_chunks))

        for extra_name in names:
            if (extra_name.startswith("word/header") or extra_name.startswith("word/footer")) and extra_name.endswith(".xml"):
                extra_root = ET.fromstring(zf.read(extra_name))
                for elem in extra_root.iter():
                    if elem.tag.split("}", 1)[-1] == "p":
                        p_chunks = [
                            t.text for t in elem.iter() if t.tag.split("}", 1)[-1] == "t" and t.text
                        ]
                        if p_chunks:
                            xml_text_parts.append("".join(p_chunks))

    combined = "\n".join(xml_text_parts) + "\n" + "\n".join(doc_parts)
    return combined, has_pg_borders, has_toc, media_count


def verify_docx(base_dir: str) -> List[str]:
    """Verify DOCX structure, borders, TOC, media count, canonical text, and absence of stale strings."""
    errors: List[str] = []
    docx_path = os.path.join(base_dir, "Bao_Cao_Cuoi_Ky_IoT_Botnet_ML_Nhom4.docx")
    _require_file(docx_path, "Bao_Cao_Cuoi_Ky_IoT_Botnet_ML_Nhom4.docx")
    if os.path.getsize(docx_path) < 100 * 1024:
        errors.append("Bao_Cao_Cuoi_Ky_IoT_Botnet_ML_Nhom4.docx size < 100 KB (corrupt/empty deliverable)")

    full_text, has_pg_borders, has_toc, media_count = _extract_docx_text(docx_path)

    if not has_pg_borders:
        errors.append("DOCX word/document.xml missing <w:pgBorders>")
    if not has_toc:
        errors.append("DOCX word/document.xml missing TOC field")
    if media_count < 25:
        errors.append(f"DOCX word/media/ image count={media_count}, expected >= 25")

    canonical_docx = [
        "45,24",
        "99,9954",
        "0,14%",
        "98,59%",
        "2.201",
        "LOSO",
        "SHAP",
        "Hybrid-L2",
        "84,21%",
        "99,6718",
        "OrdinalEncoder",
        "23/28",
        "Okiru",
    ]
    errors.extend(_assert_all_present(full_text, canonical_docx, "DOCX"))
    errors.extend(_assert_any_groups_present(full_text, [("IP-Blacklist", "IP-blacklist")], "DOCX"))

    banned_docx = [
        "15,85s",
        "19,83",
        "0,12%",
        "98,05%",
        "46,67%",
        "0,5296",
        "1.598",
        "Zero-out",
        "LabelEncoder",
        "Legacy",
        "tập cũ",
        "11 kịch bản",
        "21/28",
        "V1",
        "V2",
    ]
    for hit in _find_banned_tokens(full_text, banned_docx, [("bản cũ", r"\bbản cũ\b")]):
        errors.append(f"[Bao_Cao_Cuoi_Ky_IoT_Botnet_ML_Nhom4.docx] {hit}")

    return errors


def _iter_shape_texts(shape) -> Iterable[str]:
    if shape.has_text_frame:
        for para in shape.text_frame.paragraphs:
            txt = "".join(run.text for run in para.runs) or para.text
            if txt:
                yield txt
    if shape.has_table:
        for row in shape.table.rows:
            for cell in row.cells:
                if cell.text:
                    yield cell.text
    if hasattr(shape, "shapes"):
        for sub_shape in shape.shapes:
            yield from _iter_shape_texts(sub_shape)


def _extract_pptx_text(pptx_path: str) -> str:
    prs = Presentation(pptx_path)
    chunks: List[str] = []
    for slide in prs.slides:
        for shape in slide.shapes:
            chunks.extend(_iter_shape_texts(shape))
        if slide.has_notes_slide and slide.notes_slide.notes_text_frame:
            notes_txt = slide.notes_slide.notes_text_frame.text
            if notes_txt:
                chunks.append(notes_txt)
    return "\n".join(chunks)


def verify_pptx(base_dir: str) -> List[str]:
    """Verify PPTX text contains canonical metrics and has no stale numbers."""
    errors: List[str] = []
    pptx_path = os.path.join(base_dir, "Slide_Thuyet_Trinh_IoT_Botnet_ML_Nhom4.pptx")
    _require_file(pptx_path, "Slide_Thuyet_Trinh_IoT_Botnet_ML_Nhom4.pptx")
    if os.path.getsize(pptx_path) < 100 * 1024:
        errors.append("Slide_Thuyet_Trinh_IoT_Botnet_ML_Nhom4.pptx size < 100 KB (corrupt/empty deliverable)")

    pptx_text = _extract_pptx_text(pptx_path)

    canonical_pptx = [
        "45,24",
        "99,9954",
        "0,999998",
        "0,14%",
        "Hybrid-L2",
        "84,21%",
        "OrdinalEncoder",
        "23/28",
        "Okiru",
    ]
    errors.extend(_assert_all_present(pptx_text, canonical_pptx, "PPTX"))
    errors.extend(_assert_any_groups_present(pptx_text, [("IP-Blacklist", "IP-blacklist")], "PPTX"))

    banned_pptx = [
        "683.556",
        "65,5%",
        "0,999981",
        "0,12%",
        "19,83",
        "15,85",
        "LabelEncoder",
        "90,87%",
        "0,08%",
        "20,30",
        "Legacy",
        "tập cũ",
        "11 kịch bản",
        "21/28",
        "V1",
        "V2",
    ]
    regex_banned_pptx = [("756", r"(?<!\d)756(?!\d)"), ("bản cũ", r"\bbản cũ\b")]
    for hit in _find_banned_tokens(pptx_text, banned_pptx, regex_banned_pptx):
        errors.append(f"[Slide_Thuyet_Trinh_IoT_Botnet_ML_Nhom4.pptx] {hit}")

    return errors


def verify_pdfs(base_dir: str) -> List[str]:
    """Verify exported report and slide PDFs exist, exceed 50 KB, and match expected page counts."""
    errors: List[str] = []
    min_bytes = 50 * 1024
    expected_pages = {
        "Bao_Cao_Cuoi_Ky_IoT_Botnet_ML_Nhom4.pdf": 56,
        "Slide_Thuyet_Trinh_IoT_Botnet_ML_Nhom4.pdf": 14,
    }
    for pdf_name, exp_pages in expected_pages.items():
        pdf_path = os.path.join(base_dir, pdf_name)
        _require_file(pdf_path, pdf_name)
        size = os.path.getsize(pdf_path)
        if size <= min_bytes:
            errors.append(f"[{pdf_name}] size={size} bytes, expected > {min_bytes} bytes (50 KB)")
        page_count = len(PdfReader(pdf_path).pages)
        if page_count != exp_pages:
            errors.append(f"[{pdf_name}] page_count={page_count}, expected {exp_pages}")
    return errors


def verify_markdown_and_server(base_dir: str) -> List[str]:
    """Verify live_demo/ai_nids_guardian_server.py and canonical Markdown documentation."""
    errors: List[str] = []

    server_rel = os.path.join("live_demo", "ai_nids_guardian_server.py")
    server_path = os.path.join(base_dir, server_rel)
    _require_file(server_path, server_rel)
    with open(server_path, "r", encoding="utf-8") as f:
        server_text = f.read()

    if "?token=" in server_text:
        errors.append(f"[{server_rel}] contains banned '?token=' query-string auth pattern")
    for marker in ("MODEL_SUMMARY_HTML", 'bundle.get("provenance"', "num_scenarios", "multi_f1_val"):
        if marker not in server_text:
            errors.append(f"[{server_rel}] missing required dynamic provenance marker '{marker}'")

    # Verify formatted provenance text matches V2.2 23-scenario bundles
    bin_b = joblib.load(os.path.join(base_dir, "iot_nids_bundle.joblib"))
    mc_b = joblib.load(os.path.join(base_dir, "iot_nids_multiclass_bundle.joblib"))
    prov = bin_b.get("provenance", {})
    summary_rendered = (
        f"LightGBM Binary (Acc {float(prov['binary_accuracy'])*100:.2f}%) + "
        f"Multiclass {len(mc_b['target_encoder'].classes_)} lớp "
        f"(Acc {float(mc_b['accuracy'])*100:.2f}%, Macro F1 {float(mc_b['macro_f1'])*100:.2f}%)"
        f"</b> | Train: <b>{int(prov['train_rows']):,} luồng IoT-23 ({int(prov['num_scenarios'])} kịch bản)"
    )
    for expected_sub in ("99.99%", "99.98%", "98.59%", "Multiclass 7 lớp", "2,542,956 luồng IoT-23 (23 kịch bản)"):
        if expected_sub not in summary_rendered:
            errors.append(f"[{server_rel}] dynamic MODEL_SUMMARY_HTML rendered '{summary_rendered}', missing '{expected_sub}'")

    md_files = [
        "README.md",
        "HUONG_DAN_DEMO_VA_BAO_VE.md",
        "AUDIT_CHECKLIST.md",
        "BAO_CAO_DANH_GIA_NANG_CAO_OOD_ABLATION.md",
        "KICH_BAN_THUYET_TRINH_IOT_NIDS.md",
        "TONG_QUAN_PROJECT_VA_PIPELINE_IOT_NIDS.md",
        "BAO_CAO_23_KICH_BAN_V2.md",
        os.path.join("figures_slide", "MANIFEST.md"),
    ]
    banned_md = [
        "15.85",
        "19.83",
        "0.12%",
        "120/99,592",
        "98.05%",
        "46.67%",
        "0.5296",
        "1,598",
        "683,556",
        "98.82%",
        "?token=",
    ]

    per_file_canonical: dict[str, Sequence[Tuple[str, ...]]] = {
        "README.md": [
            ("45.24", "45,24"),
            ("0.14%", "0,14%"),
            ("98.59%", "98,59%"),
            ("Hybrid-L2",),
            ("23/28",),
            ("Okiru",),
        ],
        "HUONG_DAN_DEMO_VA_BAO_VE.md": [
            ("45.24", "45,24"),
            ("99.99", "99,99"),
            ("Hybrid-L2",),
            ("23/28",),
            ("Okiru",),
        ],
        "AUDIT_CHECKLIST.md": [
            ("45.24", "45,24"),
            ("0.14%", "0,14%"),
            ("98.59%", "98,59%"),
            ("Okiru",),
        ],
        "BAO_CAO_DANH_GIA_NANG_CAO_OOD_ABLATION.md": [
            ("0.14%", "0,14%"),
            ("98.59%", "98,59%"),
            ("99.6718", "99,6718"),
            ("LOSO",),
            ("23/28",),
            ("Okiru",),
        ],
        "KICH_BAN_THUYET_TRINH_IOT_NIDS.md": [
            ("45,24", "45.24"),
            ("99,9954", "99.9954"),
            ("98,59%", "98.59%"),
            ("23/28",),
            ("Okiru",),
        ],
        "TONG_QUAN_PROJECT_VA_PIPELINE_IOT_NIDS.md": [
            ("45.24", "45,24"),
            ("99.9954", "99,9954"),
            ("98.59%", "98,59%"),
            ("23/28",),
            ("Okiru",),
        ],
        "BAO_CAO_23_KICH_BAN_V2.md": [
            ("274,073", "274.073"),
            ("20.5:1", "20,5:1"),
            ("0/50",),
            ("23/28",),
            ("Okiru",),
        ],
        os.path.join("figures_slide", "MANIFEST.md"): [
            ("45.24", "45,24"),
            ("0.14%", "0,14%"),
            ("Hybrid-L2",),
            ("23/28",),
            ("Okiru",),
        ],
    }

    latex_ban_rule = ("LaTeX syntax", r"\$\$|\\text\{|\\begin\{|\$(?!env:)[^0-9\s]")
    per_file_regex_banned: dict[str, Sequence[Tuple[str, str]]] = {
        "HUONG_DAN_DEMO_VA_BAO_VE.md": [
            ("co y de lot / cố ý để lọt", r"(?i)(?:co y de lot|cố ý để lọt)"),
            latex_ban_rule,
        ],
        **{p: [latex_ban_rule] for p in md_files if p != "HUONG_DAN_DEMO_VA_BAO_VE.md"},
    }

    combined_md_parts: List[str] = []
    for rel_path in md_files:
        abs_path = os.path.join(base_dir, rel_path)
        _require_file(abs_path, rel_path)
        with open(abs_path, "r", encoding="utf-8") as f:
            content = f.read()
        combined_md_parts.append(content)

        for hit in _find_banned_tokens(content, banned_md, per_file_regex_banned.get(rel_path, ())):
            errors.append(f"[{rel_path}] {hit}")

        errors.extend(_assert_any_groups_present(content, per_file_canonical.get(rel_path, ()), rel_path))

    combined_md = "\n".join(combined_md_parts)
    global_md_markers: Sequence[Tuple[str, ...]] = [
        ("45.24", "45,24"),
        ("99.9954", "99,9954"),
        ("0.14%", "0,14%"),
        ("98.59%", "98,59%"),
        ("84.21%", "84,21%"),
        ("Hybrid-L2",),
        ("Okiru",),
    ]
    errors.extend(_assert_any_groups_present(combined_md, global_md_markers, "Markdown Docs"))

    # Validate pytest JUnit XML results file & provenance properties
    xml_path = os.path.join(base_dir, "tests", "pytest_results.xml")
    _require_file(xml_path, "tests/pytest_results.xml")
    try:
        tree = ET.parse(xml_path)
        ts_node = tree.getroot().find(".//testsuite")
        suite = ts_node if ts_node is not None else tree.getroot()
        failures = int(suite.attrib.get("failures", 0))
        errors_cnt = int(suite.attrib.get("errors", 0))
        total_tests = int(suite.attrib.get("tests", 0))
        # 29 = 26 full-suite tests at 578b16e + 3 round-2 regression tests (#18).
        if failures != 0 or errors_cnt != 0 or total_tests < 29:
            errors.append(
                f"tests/pytest_results.xml invalid status: tests={total_tests}, failures={failures}, errors={errors_cnt}"
            )
        props = {p.attrib.get("name"): p.attrib.get("value", "") for p in suite.findall("./properties/property")}
        def _file_sha(path: str) -> str:
            h = hashlib.sha256()
            with open(path, "rb") as fh:
                for chunk in iter(lambda: fh.read(65536), b""):
                    h.update(chunk)
            return h.hexdigest().upper()
        bin_sha = _file_sha(os.path.join(base_dir, "iot_nids_bundle.joblib"))
        mc_sha = _file_sha(os.path.join(base_dir, "iot_nids_multiclass_bundle.joblib"))
        if props.get("binary_bundle_sha256", "").upper() != bin_sha:
            errors.append("tests/pytest_results.xml missing or mismatched binary_bundle_sha256 property")
        if props.get("multiclass_bundle_sha256", "").upper() != mc_sha:
            errors.append("tests/pytest_results.xml missing or mismatched multiclass_bundle_sha256 property")
        git_head = props.get("git_head", "")
        if not git_head or git_head == "unknown" or len(git_head) < 7:
            errors.append("tests/pytest_results.xml missing git_head property")
    except Exception as exc:
        errors.append(f"tests/pytest_results.xml parse error: {exc}")

    return errors


def verify_git_clean(base_dir: str) -> List[str]:
    """Verify `git status --porcelain` returns empty output in base_dir."""
    proc = subprocess.run(
        ["git", "status", "--porcelain"],
        cwd=base_dir,
        capture_output=True,
        text=True,
        check=True,
    )
    dirty = proc.stdout.strip()
    if dirty:
        return [f"Git working tree is NOT clean:\n{dirty}"]
    return []


def verify_all(check_git_clean: bool = False) -> bool:
    """Run all canonical consistency checks and report clear PASS/FAIL results."""
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if base_dir not in sys.path:
        sys.path.insert(0, base_dir)

    print("=" * 80)
    print(" CANONICAL REPORT CONSISTENCY VERIFIER (OPTION B - 23 SCENARIOS V2.2)")
    print("=" * 80)

    checks = [
        ("1. CSVs & JSON summary", lambda: verify_tables_and_json(base_dir)),
        ("2. Joblib bundles", lambda: verify_bundles(base_dir)),
        ("3. DOCX binary & XML", lambda: verify_docx(base_dir)),
        ("4. PPTX binary & text", lambda: verify_pptx(base_dir)),
        ("5. Exported PDFs (>50 KB & page counts)", lambda: verify_pdfs(base_dir)),
        ("6. Markdown docs & Guardian server", lambda: verify_markdown_and_server(base_dir)),
    ]
    if check_git_clean:
        checks.append(("7. Git working tree clean", lambda: verify_git_clean(base_dir)))

    all_errors: List[str] = []
    for label, fn in checks:
        try:
            step_errors = fn()
        except Exception as exc:
            step_errors = [f"{type(exc).__name__}: {exc}"]

        if step_errors:
            print(f"[FAIL] {label} ({len(step_errors)} issue(s))")
            for err in step_errors:
                print(f"       - {err}")
            all_errors.extend(step_errors)
        else:
            print(f"[PASS] {label}")

    print("=" * 80)
    if all_errors:
        print(f" VERIFICATION FAILED: {len(all_errors)} total error(s).")
        print("=" * 80)
        return False

    print(" ALL CANONICAL CONSISTENCY CHECKS PASSED 100%.")
    print("=" * 80)
    return True


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Verify canonical consistency across CSVs, bundles, DOCX, PPTX, PDFs, Markdown docs, and demo server."
    )
    parser.add_argument(
        "--check-git-clean",
        action="store_true",
        help="Also assert that `git status --porcelain` is empty in the project directory.",
    )
    args = parser.parse_args()
    ok = verify_all(check_git_clean=args.check_git_clean)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
