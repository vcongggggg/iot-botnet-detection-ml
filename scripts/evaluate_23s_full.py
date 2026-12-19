# -*- coding: utf-8 -*-
"""
Comprehensive Evaluation Suite for 23-Scenario IoT-NIDS Model (Branch feat/iot23-full-23-scenarios)
- Evaluates trained 23s bundle on:
  1. test_23s.parquet (clean 23s test set + 7-class Multiclass -> multiclass_evaluation_results.csv)
  2. test_23s_raw_unfiltered.parquet (unfiltered 20% raw split, transparent dual reporting)
  3. test_set.csv (legacy 11-scenario 1.14M test set, read-only cross-verification)
  4. NEW-12 vs OLD-11 subsets & 3 Honeypot Benign captures (4-1, 5-1, 7-1)
  5. 5-Scenario LOSO OOD (Hakai, Muhstik, Mirai-Var, Torii, Okiru) -> ood_evaluation_results.csv
  6. True Retrain Ablation Study (5 drop scenarios) -> ablation_study_results.csv
  7. Live Demo 32-flow simulation (separate IPs per scenario) & 1,000-iter C++ Booster latency
"""

import gc
import json
import os
import random
import sys
import time
from datetime import datetime

import joblib
import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.preprocessing import OrdinalEncoder

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from nids_encoders import (  # noqa: E402
    ALL_FEATURES,
    CATEGORICAL_FEATURES,
    NUMERIC_FEATURES,
    binary_label,
    clean_categorical_frame,
    clean_numeric_matrix,
    extract_features,
)
from train_pipeline import MULTICLASS_LABELS, vectorize_attack_classes  # noqa: E402

DATA_DIR = os.path.join(BASE_DIR, "data_23s")
TRAIN_PARQUET = os.path.join(DATA_DIR, "train_23s.parquet")
TEST_PARQUET = os.path.join(DATA_DIR, "test_23s.parquet")
TEST_RAW_PARQUET = os.path.join(DATA_DIR, "test_23s_raw_unfiltered.parquet")
SUMMARY_JSON = os.path.join(DATA_DIR, "evaluation_23s_summary.json")

BASELINE_11_TAGS = {
    "CTU-IoT-Malware-Capture-48-1",
    "CTU-IoT-Malware-Capture-1-1",
    "CTU-IoT-Malware-Capture-3-1",
    "CTU-IoT-Malware-Capture-9-1",
    "CTU-IoT-Malware-Capture-20-1",
    "CTU-IoT-Malware-Capture-21-1",
    "CTU-IoT-Malware-Capture-8-1",
    "CTU-IoT-Malware-Capture-34-1",
    "CTU-IoT-Malware-Capture-42-1",
    "CTU-Honeypot-Capture-4-1",
    "CTU-Honeypot-Capture-5-1",
}


def eval_bin(y_true, y_pred, y_prob):
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
    acc = accuracy_score(y_true, y_pred)
    prec = precision_score(y_true, y_pred, zero_division=0)
    rec = recall_score(y_true, y_pred, zero_division=0)
    f1 = f1_score(y_true, y_pred, zero_division=0)
    roc = roc_auc_score(y_true, y_prob) if len(np.unique(y_true)) > 1 else 0.0
    pr = average_precision_score(y_true, y_prob) if len(np.unique(y_true)) > 1 else 0.0
    fpr = fp / (fp + tn) if (fp + tn) > 0 else 0.0
    return {
        "Accuracy": float(acc),
        "Precision": float(prec),
        "Recall": float(rec),
        "F1_Score": float(f1),
        "ROC_AUC": float(roc),
        "PR_AUC": float(pr),
        "FPR": float(fpr),
        "TN": int(tn),
        "FP": int(fp),
        "FN": int(fn),
        "TP": int(tp),
    }


def _demo_flows_and_sim(bin_bundle):
    r = random.Random(2026)
    flows = []
    for p in [443, 123, 53, 8088]:
        flows.append({
            "scenario": "benign_traffic", "is_attack": 0, "src_ip": "192.168.1.20",
            "id.orig_p": r.randint(45000, 60000), "id.resp_p": p,
            "proto": "udp" if p in (53, 123) else "tcp",
            "duration": round(r.uniform(0.15, 2.50), 3),
            "orig_bytes": r.randint(85, 340), "resp_bytes": r.randint(160, 720),
            "orig_pkts": r.randint(3, 8), "orig_ip_bytes": r.randint(165, 520),
            "resp_pkts": r.randint(3, 9), "resp_ip_bytes": r.randint(240, 960),
            "conn_state": "SF", "history": "ShADadFf" if p not in (53, 123) else "Dd",
        })
    for p in [23, 2323, 22, 80, 5555, 8080, 7547, 37215]:
        flows.append({
            "scenario": "Mirai Port Scan (S0)", "is_attack": 1, "src_ip": "192.168.1.105",
            "id.orig_p": r.randint(32000, 61000), "id.resp_p": p,
            "proto": "tcp", "duration": 0.0, "orig_bytes": 0, "resp_bytes": 0,
            "orig_pkts": 1, "orig_ip_bytes": 60, "resp_pkts": 0, "resp_ip_bytes": 0,
            "conn_state": "S0", "history": "S",
        })
    for _ in range(6):
        flows.append({
            "scenario": "Credential Brute-Force", "is_attack": 1, "src_ip": "192.168.1.106",
            "id.orig_p": r.randint(40000, 60000), "id.resp_p": 2323,
            "proto": "tcp", "duration": round(r.uniform(0.08, 0.25), 3),
            "orig_bytes": r.randint(32, 64), "resp_bytes": r.randint(64, 128),
            "orig_pkts": r.randint(4, 7), "orig_ip_bytes": r.randint(200, 320),
            "resp_pkts": r.randint(3, 6), "resp_ip_bytes": r.randint(180, 280),
            "conn_state": "RSTO", "history": "ShADar",
        })
    for p in [4444, 6667, 4444, 8443]:
        ob, rb = r.randint(48, 160), r.randint(32, 96)
        op, rp = r.randint(3, 6), r.randint(2, 5)
        flows.append({
            "scenario": "Torii C&C Reverse Shell", "is_attack": 1, "src_ip": "192.168.1.107",
            "id.orig_p": r.randint(42000, 59000), "id.resp_p": p,
            "proto": "tcp", "duration": round(r.uniform(2.5, 12.0), 3),
            "orig_bytes": ob, "resp_bytes": rb,
            "orig_pkts": op, "orig_ip_bytes": ob + op * 52,
            "resp_pkts": rp, "resp_ip_bytes": rb + rp * 52,
            "conn_state": "SF", "history": "ShADadFf",
        })
    for _ in range(10):
        flows.append({
            "scenario": "Hajime DDoS SYN Flood", "is_attack": 1, "src_ip": "192.168.1.108",
            "id.orig_p": r.randint(10000, 65000), "id.resp_p": 80,
            "proto": "tcp", "duration": 0.0, "orig_bytes": 0, "resp_bytes": 0,
            "orig_pkts": 120, "orig_ip_bytes": 4800, "resp_pkts": 0, "resp_ip_bytes": 0,
            "conn_state": "S0", "history": "S",
        })

    booster = bin_bundle["model"].booster_
    X_arr = extract_features(pd.DataFrame(flows), bin_bundle["ordinal_encoder"])
    probs = booster.predict(X_arr, num_threads=1)
    preds = (probs >= 0.5).astype(int)

    def _sim(hybrid_l2: bool):
        bl = set()
        ip_ports = {}
        ml_atk = blk_atk = fp_ml = fp_blk = 0
        per_sc = {}
        for i, fl in enumerate(flows):
            st = per_sc.setdefault(fl["scenario"], {"total": 0, "ml_det": 0, "blocked": 0})
            st["total"] += 1
            pred = int(preds[i])
            dst_p = int(fl["id.resp_p"])
            src_ip = fl["src_ip"]
            l2 = False
            if hybrid_l2:
                if dst_p in (4444, 6667, 8443):
                    l2 = True
                else:
                    pset = ip_ports.setdefault(src_ip, set())
                    pset.add(dst_p)
                    if len(pset) >= 5:
                        l2 = True
            act = "BLOCK" if (src_ip in bl or pred == 1 or l2) else "ALLOW"
            if act == "BLOCK":
                bl.add(src_ip)
            if fl["is_attack"] == 1:
                if pred == 1:
                    ml_atk += 1
                    st["ml_det"] += 1
                if act == "BLOCK":
                    blk_atk += 1
                    st["blocked"] += 1
            else:
                if pred == 1:
                    fp_ml += 1
                if act == "BLOCK":
                    fp_blk += 1
        return {
            "ml_direct_atk": ml_atk,
            "sys_blocked_atk": blk_atk,
            "benign_fp_ml": fp_ml,
            "benign_blocked": fp_blk,
            "per_scenario": per_sc,
        }

    return {"ml_blacklist": _sim(False), "hybrid_l2": _sim(True)}


def run_ablation_23s(train_df, test_df, oe, X_te_full, y_te, baseline_row):
    print("\n[*] [Ablation] Chay True Retrain Ablation Study (5 kich ban) tren bo 23 kich ban...")
    X_tr_full = extract_features(train_df, oe)
    base_f1 = baseline_row["F1_Score"]

    ab_rows = [{
        "Scenario": "Baseline (Full 12 Features)",
        "Dropped_Features": "None",
        "Remaining_Features_Count": 12,
        "Accuracy": baseline_row["Accuracy"],
        "Precision": baseline_row["Precision"],
        "Recall": baseline_row["Recall"],
        "F1_Score": base_f1,
        "PR_AUC": baseline_row["PR_AUC"],
        "Delta_F1_Percent": 0.0,
    }]
    scenarios = [
        ("Drop Both Ports (id.resp_p & id.orig_p)", ["id.resp_p", "id.orig_p"]),
        ("Drop Categorical Group (proto, conn_state, history)", ["proto", "conn_state", "history"]),
        ("Drop Connection History (history)", ["history"]),
        ("Drop Flow Volume (6 metrics: bytes & packets)", ["orig_bytes", "resp_bytes", "orig_pkts", "resp_pkts", "orig_ip_bytes", "resp_ip_bytes"]),
        ("Drop Flow Duration (duration)", ["duration"]),
    ]
    y_tr = binary_label(train_df["label"]).values
    for sc_name, drop_cols in scenarios:
        keep_idx = [i for i, col in enumerate(ALL_FEATURES) if col not in drop_cols]
        clf = lgb.LGBMClassifier(
            n_estimators=250, max_depth=7, num_leaves=31, learning_rate=0.08,
            colsample_bytree=0.7, reg_lambda=5.0, random_state=42, n_jobs=-1, verbose=-1,
        )
        t0 = time.time()
        clf.fit(X_tr_full[:, keep_idx], y_tr)
        yp = clf.predict(X_te_full[:, keep_idx])
        yprob = clf.predict_proba(X_te_full[:, keep_idx])[:, 1]
        m = eval_bin(y_te, yp, yprob)
        df1 = (m["F1_Score"] - base_f1) * 100.0
        ab_rows.append({
            "Scenario": sc_name,
            "Dropped_Features": ", ".join(drop_cols),
            "Remaining_Features_Count": len(keep_idx),
            "Accuracy": m["Accuracy"],
            "Precision": m["Precision"],
            "Recall": m["Recall"],
            "F1_Score": m["F1_Score"],
            "PR_AUC": m["PR_AUC"],
            "Delta_F1_Percent": df1,
        })
        print(f"    - {sc_name:<52}: F1={m['F1_Score']*100:.4f}% (Delta={df1:+.4f}%) | {time.time()-t0:.1f}s")

    ab_df = pd.DataFrame(ab_rows)
    ab_df.to_csv(os.path.join(BASE_DIR, "ablation_study_results.csv"), index=False)
    del X_tr_full
    gc.collect()
    return ab_rows


def run_loso_5_ood_23s(train_df, test_df):
    print("\n[*] [OOD] Chay 5-Scenario LOSO OOD (Hakai, Muhstik, Mirai-Var, Torii, Okiru) voi Fixed 50k Benign Pool...")
    is_te_ben = ~binary_label(test_df["label"]).astype(bool)
    non_target_ben = test_df[
        is_te_ben
        & (~test_df["scenario_tag"].astype(str).str.contains("Capture-8-1|Capture-3-1|Capture-34-1|Capture-20-1|Capture-21-1", case=False, na=False))
        & (~test_df["detailed-label"].astype(str).str.contains("Okiru", case=False, na=False))
    ]
    fixed_ben_pool = non_target_ben.sample(n=min(50000, len(non_target_ben)), random_state=42).copy()

    def _fit_fold_oe(df_fold):
        oe_f = OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1)
        oe_f.fit(clean_categorical_frame(df_fold)[CATEGORICAL_FEATURES])
        return oe_f

    folds = [
        ("LOSO_Hakai", "Hakai", train_df["scenario_tag"] == "CTU-IoT-Malware-Capture-8-1", test_df["scenario_tag"] == "CTU-IoT-Malware-Capture-8-1"),
        ("LOSO_Muhstik", "Muhstik", train_df["scenario_tag"] == "CTU-IoT-Malware-Capture-3-1", test_df["scenario_tag"] == "CTU-IoT-Malware-Capture-3-1"),
        ("LOSO_Mirai-Var", "Mirai-Var", train_df["scenario_tag"] == "CTU-IoT-Malware-Capture-34-1", test_df["scenario_tag"] == "CTU-IoT-Malware-Capture-34-1"),
        ("LOSO_Torii", "Torii", train_df["scenario_tag"].isin(["CTU-IoT-Malware-Capture-20-1", "CTU-IoT-Malware-Capture-21-1"]), test_df["scenario_tag"].isin(["CTU-IoT-Malware-Capture-20-1", "CTU-IoT-Malware-Capture-21-1"])),
        ("LOSO_Okiru", "Okiru", train_df["detailed-label"].astype(str).str.contains("Okiru", case=False, na=False), test_df["detailed-label"].astype(str).str.contains("Okiru", case=False, na=False)),
    ]

    ood_rows = []
    for name, fam, tr_hold_mask, te_hold_mask in folds:
        fold_tr = train_df[~tr_hold_mask].reset_index(drop=True)
        oe_fold = _fit_fold_oe(fold_tr)
        X_tr_f = extract_features(fold_tr, oe_fold)
        y_tr_f = binary_label(fold_tr["label"]).values

        clf = lgb.LGBMClassifier(n_estimators=250, max_depth=7, num_leaves=31, learning_rate=0.08, colsample_bytree=0.7, reg_lambda=5.0, random_state=42, n_jobs=-1, verbose=-1)
        clf.fit(X_tr_f, y_tr_f)

        te_mal_df = test_df[te_hold_mask & (binary_label(test_df["label"]) == 1)]
        te_comb = pd.concat([te_mal_df, fixed_ben_pool], ignore_index=True)
        X_te_f = extract_features(te_comb, oe_fold)
        y_te_f = binary_label(te_comb["label"]).values
        yp = clf.predict(X_te_f)
        yprob = clf.predict_proba(X_te_f)[:, 1]
        m = eval_bin(y_te_f, yp, yprob)
        row = {
            "Scenario": name,
            "Held_Out_Family": fam,
            "Train_Samples": int(len(fold_tr)),
            "Malicious_Test_Samples": int(len(te_mal_df)),
            "Benign_Test_Samples": int(len(fixed_ben_pool)),
            "TP": m["TP"], "TN": m["TN"], "FP": m["FP"], "FN": m["FN"],
            "Accuracy": m["Accuracy"], "Precision": m["Precision"], "Recall": m["Recall"],
            "F1_Score": m["F1_Score"], "ROC_AUC": m["ROC_AUC"], "PR_AUC": m["PR_AUC"],
            "FPR": m["FPR"], "FNR": 1.0 - m["Recall"],
        }
        ood_rows.append(row)
        print(f"    - {name:<16} | Mal={len(te_mal_df):>7,} | Acc={m['Accuracy']*100:>6.2f}% | F1@0.5={m['F1_Score']*100:>6.2f}% | ROC={m['ROC_AUC']:.4f} | PR={m['PR_AUC']:.4f}")
        del fold_tr, X_tr_f, X_te_f
        gc.collect()

    pd.DataFrame(ood_rows).to_csv(os.path.join(BASE_DIR, "ood_evaluation_results.csv"), index=False)
    return ood_rows


def main():
    t_start = time.time()
    print("=" * 90)
    print("  FULL EVALUATION SUITE — 23 SCENARIOS (FEAT BRANCH)")
    print("=" * 90)

    bin_bundle = joblib.load(os.path.join(BASE_DIR, "iot_nids_bundle.joblib"))
    multi_bundle = joblib.load(os.path.join(BASE_DIR, "iot_nids_multiclass_bundle.joblib"))
    bin_model = bin_bundle["model"]
    oe = bin_bundle["ordinal_encoder"]
    multi_model = multi_bundle["model"]
    target_enc = multi_bundle["target_encoder"]

    train_df = pd.read_parquet(TRAIN_PARQUET)
    test_df = pd.read_parquet(TEST_PARQUET)
    test_raw_df = pd.read_parquet(TEST_RAW_PARQUET)

    # 1. Evaluate on clean test_23s
    X_te = extract_features(test_df, oe)
    y_te = binary_label(test_df["label"]).values
    yp_te = bin_model.predict(X_te)
    yprob_te = bin_model.predict_proba(X_te)[:, 1]
    clean_metrics = eval_bin(y_te, yp_te, yprob_te)
    print(f"\n[1] Clean Test 23s ({len(test_df):,}): Acc={clean_metrics['Accuracy']*100:.4f}% | F1={clean_metrics['F1_Score']*100:.4f}% | ROC={clean_metrics['ROC_AUC']:.6f} | FPR={clean_metrics['FPR']*100:.4f}% (FP={clean_metrics['FP']}, FN={clean_metrics['FN']})")

    # Subsets: OLD-11 vs NEW-12 vs Honeypots
    old11_m = test_df["scenario_tag"].isin(BASELINE_11_TAGS).values
    new12_m = ~old11_m
    hp_m = test_df["scenario_tag"].str.contains("Honeypot", case=False).values
    m_old11 = eval_bin(y_te[old11_m], yp_te[old11_m], yprob_te[old11_m])
    m_new12 = eval_bin(y_te[new12_m], yp_te[new12_m], yprob_te[new12_m])
    honeypot_tnr = float(np.mean(yp_te[hp_m] == 0) * 100.0) if np.sum(hp_m) > 0 else 0.0
    print(f"    - Subset OLD-11 ({np.sum(old11_m):,}): Acc={m_old11['Accuracy']*100:.4f}% | F1={m_old11['F1_Score']*100:.4f}% | FPR={m_old11['FPR']*100:.4f}%")
    print(f"    - Subset NEW-12 ({np.sum(new12_m):,}): Acc={m_new12['Accuracy']*100:.4f}% | F1={m_new12['F1_Score']*100:.4f}% | FPR={m_new12['FPR']*100:.4f}%")
    print(f"    - 3 Honeypots Benign ({np.sum(hp_m):,} samples across 4-1/5-1/7-1): TNR={honeypot_tnr:.2f}%")

    # 2. Evaluate on raw unfiltered test_23s_raw_unfiltered
    X_te_raw = extract_features(test_raw_df, oe)
    y_te_raw = binary_label(test_raw_df["label"]).values
    yp_raw = bin_model.predict(X_te_raw)
    yprob_raw = bin_model.predict_proba(X_te_raw)[:, 1]
    raw_metrics = eval_bin(y_te_raw, yp_raw, yprob_raw)
    print(f"[2] Raw Unfiltered Test 23s ({len(test_raw_df):,}): Acc={raw_metrics['Accuracy']*100:.4f}% | F1={raw_metrics['F1_Score']*100:.4f}% | FPR={raw_metrics['FPR']*100:.2f}% (FP={raw_metrics['FP']:,}, FN={raw_metrics['FN']:,})")
    del test_raw_df, X_te_raw
    gc.collect()

    # 3. Evaluate on canonical legacy test_set.csv (1.14M)
    orig_test_path = os.path.join(BASE_DIR, "test_set.csv")
    orig_df = pd.read_csv(orig_test_path, usecols=ALL_FEATURES + ["label"], low_memory=False)
    X_orig = extract_features(orig_df, oe)
    y_orig = binary_label(orig_df["label"]).values
    yp_orig = bin_model.predict(X_orig)
    yprob_orig = bin_model.predict_proba(X_orig)[:, 1]
    orig_metrics = eval_bin(y_orig, yp_orig, yprob_orig)
    print(f"[3] Legacy test_set.csv 11s ({len(orig_df):,}): Acc={orig_metrics['Accuracy']*100:.4f}% | F1={orig_metrics['F1_Score']*100:.4f}% | ROC={orig_metrics['ROC_AUC']:.6f} | FPR={orig_metrics['FPR']*100:.4f}% (FP={orig_metrics['FP']}, FN={orig_metrics['FN']})")
    del orig_df, X_orig
    gc.collect()

    # 4. Multiclass 7-class CSV update
    te_cls = vectorize_attack_classes(test_df, default="Other_Malicious")
    multi_rows = []
    for cls_name in MULTICLASS_LABELS:
        sub = test_df[te_cls == cls_name]
        if len(sub) == 0:
            continue
        idx_sub = sub.index.values
        if cls_name == "Benign":
            corr = int(np.sum(yp_te[idx_sub] == 0))
            mt = "Specificity (TNR)"
        else:
            corr = int(np.sum(yp_te[idx_sub] == 1))
            mt = "Recall (Detection Rate)"
        multi_rows.append({
            "Evaluation_Section": "Binary_Model_Per_Family",
            "Class_or_Scenario": cls_name,
            "Total_Samples": int(len(sub)),
            "Correct_Predictions": corr,
            "Metric_Type": mt,
            "Rate_Percent": corr / len(sub) * 100.0,
            "Precision": None,
            "Recall": corr / len(sub),
            "F1_Score": None,
        })

    te_mask = (te_cls != "Other_Malicious").values
    ym_true = target_enc.transform(te_cls[te_mask])
    ym_pred = multi_model.predict(X_te[te_mask])
    for cname in target_enc.classes_:
        idx_c = int(target_enc.transform([cname])[0])
        mt_c = (ym_true == idx_c)
        mp_c = (ym_pred == idx_c)
        tp = int(np.sum(mt_c & mp_c))
        fp = int(np.sum((~mt_c) & mp_c))
        fn = int(np.sum(mt_c & (~mp_c)))
        sup = int(np.sum(mt_c))
        pr = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        rc = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1_c = (2 * pr * rc / (pr + rc)) if (pr + rc) > 0 else 0.0
        multi_rows.append({
            "Evaluation_Section": f"Multiclass_Classifier_{len(target_enc.classes_)}_Classes",
            "Class_or_Scenario": str(cname),
            "Total_Samples": sup,
            "Correct_Predictions": tp,
            "Metric_Type": "Multiclass Class Metrics",
            "Rate_Percent": rc * 100.0,
            "Precision": pr,
            "Recall": rc,
            "F1_Score": f1_c,
        })
    pd.DataFrame(multi_rows).to_csv(os.path.join(BASE_DIR, "multiclass_evaluation_results.csv"), index=False)

    # 5. Latency (1,000 iters)
    booster = bin_model.booster_
    sample_row = X_te[0:1]
    for _ in range(50):
        booster.predict(sample_row, num_threads=1)
    lats = []
    for _ in range(1000):
        t0 = time.perf_counter()
        booster.predict(sample_row, num_threads=1)
        lats.append((time.perf_counter() - t0) * 1000.0)
    lat_summary = {"mean_ms": round(float(np.mean(lats)), 4), "p95_ms": round(float(np.percentile(lats, 95)), 4)}
    print(f"[4] C++ Booster Latency (1,000 iters): mean={lat_summary['mean_ms']} ms | p95={lat_summary['p95_ms']} ms")

    # 6. Live Demo 32 flows
    demo_res = _demo_flows_and_sim(bin_bundle)
    print(f"[5] Live Demo 32 luong: ML={demo_res['ml_blacklist']['ml_direct_atk']}/28 | ML+BL={demo_res['ml_blacklist']['sys_blocked_atk']}/28 | Hybrid-L2={demo_res['hybrid_l2']['sys_blocked_atk']}/28 | FP={demo_res['hybrid_l2']['benign_blocked']}/4")

    # 7. Ablation + 5-LOSO OOD
    ab_rows = run_ablation_23s(train_df, test_df, oe, X_te, y_te, clean_metrics)
    ood_rows = run_loso_5_ood_23s(train_df, test_df)

    summary = {
        "timestamp": datetime.now().isoformat(),
        "elapsed_s": round(time.time() - t_start, 1),
        "clean_test_23s": clean_metrics,
        "subset_old11_clean": m_old11,
        "subset_new12_clean": m_new12,
        "honeypot_3_tnr_pct": round(honeypot_tnr, 2),
        "raw_unfiltered_test_23s": raw_metrics,
        "legacy_test_set_1_14M": orig_metrics,
        "latency_ms": lat_summary,
        "live_demo_32_flows": demo_res,
        "ablation_study": ab_rows,
        "loso_5_ood": ood_rows,
    }
    with open(SUMMARY_JSON, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)
    print(f"\n[+] HOAN THANH FULL EVALUATION SUITE 23s trong {time.time()-t_start:.1f}s -> {SUMMARY_JSON}")


if __name__ == "__main__":
    main()
