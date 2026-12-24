# -*- coding: utf-8 -*-
"""
Experiment 4: 3-Way Hygiene Ablation
  - Regime A (No Filter):        Train on raw_train   -> Eval on raw_test, clean_test, Honeypot (Test)
  - Regime B (Filter Train Only):Train on clean_train -> Eval on raw_test, Honeypot (Test)
  - Regime C (Filter Both):      Train on clean_train -> Eval on clean_test, Honeypot (Test)

Uses a SINGLE deterministic stratified 80/20 split (SEED=42) on (scenario_tag, binary_label)
so raw_test and clean_test share exact underlying rows (clean_test = raw_test[~noise]).
Does NOT touch canonical bundles or data_23s/*.parquet.
"""

import json
import os
import sys
import time
from datetime import datetime

import lightgbm as lgb
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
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
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import OrdinalEncoder

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from nids_encoders import (  # noqa: E402
    CATEGORICAL_FEATURES,
    binary_label,
    clean_categorical_frame,
    extract_features,
)

IN_PARQUET = os.path.join(BASE_DIR, "experiments_9_10", "raw_23s_with_ips.parquet")
OUT_JSON = os.path.join(BASE_DIR, "experiments_9_10", "results", "exp4_hygiene_3way.json")
OUT_PNG = os.path.join(BASE_DIR, "experiments_9_10", "results", "fig_exp4_hygiene_3way.png")
SEED = 42

LGB_PARAMS = dict(
    n_estimators=250,
    max_depth=7,
    num_leaves=31,
    learning_rate=0.08,
    colsample_bytree=0.7,
    reg_lambda=5.0,
    random_state=SEED,
    n_jobs=-1,
    verbose=-1,
)


def compute_metrics(y_true, y_pred, y_prob):
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
    fpr = fp / (fp + tn) if (fp + tn) > 0 else 0.0
    tnr = tn / (fp + tn) if (fp + tn) > 0 else 0.0
    return {
        "n_rows": int(len(y_true)),
        "accuracy_pct": round(float(accuracy_score(y_true, y_pred) * 100), 4),
        "precision_pct": round(float(precision_score(y_true, y_pred, zero_division=0) * 100), 4),
        "recall_pct": round(float(recall_score(y_true, y_pred, zero_division=0) * 100), 4),
        "f1_pct": round(float(f1_score(y_true, y_pred, zero_division=0) * 100), 4),
        "roc_auc": round(float(roc_auc_score(y_true, y_prob)), 6),
        "pr_auc": round(float(average_precision_score(y_true, y_prob)), 6),
        "fpr_pct": round(float(fpr * 100), 4),
        "tnr_pct": round(float(tnr * 100), 4),
        "TN": int(tn),
        "FP": int(fp),
        "FN": int(fn),
        "TP": int(tp),
    }


def fit_lgb(train_df):
    cat_df = clean_categorical_frame(train_df)
    oe = OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1)
    oe.fit(cat_df[CATEGORICAL_FEATURES])
    X_tr = extract_features(train_df, oe)
    y_tr = binary_label(train_df["label"]).values
    clf = lgb.LGBMClassifier(**LGB_PARAMS)
    t0 = time.time()
    clf.fit(X_tr, y_tr)
    return clf, oe, round(time.time() - t0, 2)


def eval_lgb(clf, oe, df, hp_mask=None):
    X = extract_features(df, oe)
    y = binary_label(df["label"]).values
    yp = clf.predict(X)
    yprob = clf.predict_proba(X)[:, 1]
    m = compute_metrics(y, yp, yprob)
    if hp_mask is not None and np.sum(hp_mask) > 0:
        m["honeypot_test_n"] = int(np.sum(hp_mask))
        m["honeypot_tn"] = int(np.sum(yp[hp_mask] == 0))
        m["honeypot_tnr_pct"] = round(float(np.mean(yp[hp_mask] == 0) * 100), 2)
    return m


def main():
    t0 = time.time()
    print("=" * 84)
    print("  EXPERIMENT 4: 3-WAY HYGIENE ABLATION (NO FILTER / TRAIN ONLY / BOTH)")
    print("=" * 84)

    df = pd.read_parquet(IN_PARQUET)
    for col in ("proto", "conn_state", "label", "detailed-label", "scenario_tag"):
        if col in df.columns and str(df[col].dtype) == "category":
            df[col] = df[col].astype(str)
    y_all = binary_label(df["label"]).values
    strat_key = df["scenario_tag"].astype(str) + "_" + pd.Series(y_all, index=df.index).astype(str)
    vc = strat_key.value_counts()
    rare = set(vc[vc < 2].index)
    if rare:
        strat_key = strat_key.where(~strat_key.isin(rare), df["scenario_tag"].astype(str))

    raw_train, raw_test = train_test_split(df, test_size=0.20, random_state=SEED, stratify=strat_key)
    raw_train = raw_train.reset_index(drop=True)
    raw_test = raw_test.reset_index(drop=True)

    clean_train = raw_train[~raw_train["is_hygiene_noise"].values].reset_index(drop=True)
    clean_test = raw_test[~raw_test["is_hygiene_noise"].values].reset_index(drop=True)

    hp_raw_mask = raw_test["scenario_tag"].astype(str).str.contains("Honeypot", case=False).values
    hp_clean_mask = clean_test["scenario_tag"].astype(str).str.contains("Honeypot", case=False).values

    print(
        f"[*] Split complete: raw_train={len(raw_train):,} (noise={int(raw_train['is_hygiene_noise'].sum()):,}) | "
        f"raw_test={len(raw_test):,} (noise={int(raw_test['is_hygiene_noise'].sum()):,})"
    )
    print(f"[*] Clean views:    clean_train={len(clean_train):,} | clean_test={len(clean_test):,}")

    # Regime A: Train on raw_train (NO FILTER)
    print("\n[1/2] Training Regime A (No Filter: raw_train)...")
    clf_raw, oe_raw, t_raw = fit_lgb(raw_train)
    res_a_raw = eval_lgb(clf_raw, oe_raw, raw_test, hp_raw_mask)
    res_a_clean = eval_lgb(clf_raw, oe_raw, clean_test, hp_clean_mask)
    print(f"  No Filter -> Raw Test  : Recall={res_a_raw['recall_pct']:.4f}% | FPR={res_a_raw['fpr_pct']:.4f}% | F1={res_a_raw['f1_pct']:.4f}% | HP_TNR={res_a_raw['honeypot_tnr_pct']:.2f}%")
    print(f"  No Filter -> Clean Test: Recall={res_a_clean['recall_pct']:.4f}% | FPR={res_a_clean['fpr_pct']:.4f}% | F1={res_a_clean['f1_pct']:.4f}% | HP_TNR={res_a_clean['honeypot_tnr_pct']:.2f}%")

    # Regimes B & C: Train on clean_train
    print("\n[2/2] Training Regimes B & C (Filter Train: clean_train)...")
    clf_clean, oe_clean, t_clean = fit_lgb(clean_train)
    res_b_raw = eval_lgb(clf_clean, oe_clean, raw_test, hp_raw_mask)
    res_c_clean = eval_lgb(clf_clean, oe_clean, clean_test, hp_clean_mask)
    print(f"  Filter Train -> Raw Test  : Recall={res_b_raw['recall_pct']:.4f}% | FPR={res_b_raw['fpr_pct']:.4f}% | F1={res_b_raw['f1_pct']:.4f}% | HP_TNR={res_b_raw['honeypot_tnr_pct']:.2f}%")
    print(f"  Filter Both  -> Clean Test: Recall={res_c_clean['recall_pct']:.4f}% | FPR={res_c_clean['fpr_pct']:.4f}% | F1={res_c_clean['f1_pct']:.4f}% | HP_TNR={res_c_clean['honeypot_tnr_pct']:.2f}%")

    # Also record noise-subset prediction rates for both models (insight!)
    noise_test = raw_test[raw_test["is_hygiene_noise"].values]
    noise_pred_raw = float(clf_raw.predict(extract_features(noise_test, oe_raw)).mean() * 100)
    noise_pred_clean = float(clf_clean.predict(extract_features(noise_test, oe_clean)).mean() * 100)
    print(f"\n[*] On the {len(noise_test):,} conflict Port-23 S0 Benign test rows:")
    print(f"    - Unfiltered model flags as Malicious: {noise_pred_raw:.2f}%")
    print(f"    - Filtered   model flags as Malicious: {noise_pred_clean:.2f}%")

    out = {
        "timestamp": datetime.now().isoformat(),
        "seed": SEED,
        "lgb_params": LGB_PARAMS,
        "split_sizes": {
            "raw_train": int(len(raw_train)),
            "raw_test": int(len(raw_test)),
            "clean_train": int(len(clean_train)),
            "clean_test": int(len(clean_test)),
            "noise_in_train": int(raw_train["is_hygiene_noise"].sum()),
            "noise_in_test": int(raw_test["is_hygiene_noise"].sum()),
        },
        "train_times_s": {"raw_train": t_raw, "clean_train": t_clean},
        "regimes": {
            "no_filter_eval_raw": res_a_raw,
            "no_filter_eval_clean": res_a_clean,
            "filter_train_only_eval_raw": res_b_raw,
            "filter_both_eval_clean": res_c_clean,
        },
        "conflict_rows_flagged_malicious_pct": {
            "unfiltered_model": round(noise_pred_raw, 2),
            "filtered_model": round(noise_pred_clean, 2),
        },
        "elapsed_s": round(time.time() - t0, 2),
    }
    os.makedirs(os.path.dirname(OUT_JSON), exist_ok=True)
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)

    # Chart: side-by-side Recall, FPR, F1 across the 3 main regimes
    labels = [
        "A. Không lọc\n(Train thô -> Test thô)",
        "A'. Không lọc\n(Train thô -> Test sạch)",
        "B. Chỉ lọc Train\n(Train sạch -> Test thô)",
        "C. Lọc cả hai\n(Train sạch -> Test sạch)",
    ]
    recs = [res_a_raw["recall_pct"], res_a_clean["recall_pct"], res_b_raw["recall_pct"], res_c_clean["recall_pct"]]
    fprs = [res_a_raw["fpr_pct"], res_a_clean["fpr_pct"], res_b_raw["fpr_pct"], res_c_clean["fpr_pct"]]
    f1s = [res_a_raw["f1_pct"], res_a_clean["f1_pct"], res_b_raw["f1_pct"], res_c_clean["f1_pct"]]

    x = np.arange(len(labels))
    w = 0.25
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.8), dpi=300)
    for ax in (ax1, ax2):
        ax.set_facecolor("white")
        ax.grid(axis="y", linestyle="--", alpha=0.35, color="#94a3b8")

    b1 = ax1.bar(x - w/2, recs, w, label="Recall (%)", color="#0f766e", edgecolor="#0f172a", linewidth=0.5)
    b2 = ax1.bar(x + w/2, f1s, w, label="F1-Score (%)", color="#1e3a8a", edgecolor="#0f172a", linewidth=0.5)
    for bars in (b1, b2):
        for bar in bars:
            h = bar.get_height()
            ax1.text(bar.get_x() + bar.get_width()/2, h + 0.35, f"{h:.2f}%", ha="center", va="bottom", fontsize=7.8, fontweight="bold")
    ax1.set_xticks(x)
    ax1.set_xticklabels(labels, fontsize=8.3, fontweight="bold")
    ax1.set_ylim(90, 102.5)
    ax1.set_ylabel("Phần trăm (%)", fontsize=10, fontweight="bold")
    ax1.set_title("Recall & F1-Score theo 3 chế độ lọc nhiễu", fontsize=11, fontweight="bold", pad=10)
    ax1.legend(frameon=False, fontsize=8.8)

    bars_f = ax2.bar(x, fprs, 0.52, color=["#dc2626", "#f59e0b", "#b91c1c", "#10b981"], edgecolor="#0f172a", linewidth=0.5)
    for bar in bars_f:
        h = bar.get_height()
        ax2.text(bar.get_x() + bar.get_width()/2, h + 1.2, f"{h:.2f}%", ha="center", va="bottom", fontsize=8.8, fontweight="bold")
    ax2.set_xticks(x)
    ax2.set_xticklabels(labels, fontsize=8.3, fontweight="bold")
    ax2.set_ylim(0, max(fprs) * 1.18)
    ax2.set_ylabel("FPR (%)", fontsize=10, fontweight="bold")
    ax2.set_title("Tỷ lệ báo động giả (FPR) — khác biệt chính", fontsize=11, fontweight="bold", pad=10)

    fig.suptitle("THÍ NGHIỆM 4: ẢNH HƯỞNG CỦA LỌC NHIỄU CỔNG 23 S0 (274.073 DÒNG)", fontsize=12, fontweight="bold", y=1.02)
    plt.tight_layout()
    plt.savefig(OUT_PNG, dpi=300, facecolor="white", bbox_inches="tight")
    plt.close()
    print(f"[+] Saved JSON: {OUT_JSON}")
    print(f"[+] Saved PNG:  {OUT_PNG}")


if __name__ == "__main__":
    main()
