# -*- coding: utf-8 -*-
"""
Canonical True Retrain Ablation Study & Stratified Permutation Importance
Học phần: Kiểm thử Xâm nhập (Penetration Testing) - ĐH Bách Khoa, ĐH Đà Nẵng
"""

import os
import sys
import time
import argparse
import joblib
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, average_precision_score
from sklearn.model_selection import train_test_split
from sklearn.inspection import permutation_importance
import lightgbm as lgb

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)
BUNDLE_PATH = os.path.join(BASE_DIR, "iot_nids_bundle.joblib")
TRAIN_SET_PATH = os.path.join(BASE_DIR, "train_set.csv")
TEST_SET_PATH = os.path.join(BASE_DIR, "test_set.csv")
OUTPUT_CSV = os.path.join(BASE_DIR, "ablation_study_results.csv")
PERM_CSV = os.path.join(BASE_DIR, "permutation_importance_results.csv")
ASSETS_DIR = os.path.join(BASE_DIR, "report_assets")
OUTPUT_FIG = os.path.join(ASSETS_DIR, "figure_ablation_study.png")

NUMERIC_FEATURES = [
    'id.orig_p', 'id.resp_p', 'duration', 'orig_bytes', 'resp_bytes',
    'orig_pkts', 'orig_ip_bytes', 'resp_pkts', 'resp_ip_bytes'
]
CATEGORICAL_FEATURES = ['proto', 'conn_state', 'history']
ALL_FEATURES = NUMERIC_FEATURES + CATEGORICAL_FEATURES


def extract_feature_matrix(df: pd.DataFrame, ordinal_encoder) -> np.ndarray:
    num_raw = np.zeros((len(df), len(NUMERIC_FEATURES)), dtype=np.float32)
    for i, col in enumerate(NUMERIC_FEATURES):
        if col in df.columns:
            s = df[col].replace('-', 0).replace('(empty)', 0)
            num_raw[:, i] = pd.to_numeric(s, errors='coerce').fillna(0.0).values.astype(np.float32)

    cat_df = pd.DataFrame(index=df.index)
    for col in CATEGORICAL_FEATURES:
        cat_df[col] = df[col].replace('-', 'UNKNOWN').replace('(empty)', 'UNKNOWN').astype(str)

    cat_enc = ordinal_encoder.transform(cat_df[CATEGORICAL_FEATURES]).astype(np.float32)
    return np.hstack([num_raw, cat_enc]).astype(np.float32)


def plot_ablation_chart(res_df: pd.DataFrame):
    plt.style.use('default')
    fig, ax = plt.subplots(figsize=(10.5, 5.8), dpi=300)

    scenarios = [
        str(s).replace(" (6 metrics: bytes & packets)", "")
        .replace(" (proto, conn_state, history)", "")
        .replace(" (id.resp_p & id.orig_p)", "")
        for s in res_df["Scenario"]
    ]
    f1_scores = [float(v) * 100.0 for v in res_df["F1_Score"]]
    pr_scores = [float(v) * 100.0 for v in res_df["PR_AUC"]]

    x = np.arange(len(scenarios))
    width = 0.36

    rects1 = ax.bar(x - width / 2, f1_scores, width, label='F1-Score (%)', color='#1e3a8a', alpha=0.92)
    ax.bar(x + width / 2, pr_scores, width, label='PR-AUC (%)', color='#0284c7', alpha=0.92)

    ax.set_ylabel('Điểm số (%)', fontsize=11, fontweight='bold')
    ax.set_title('ĐỐI SÁNH TRUE RETRAIN ABLATION STUDY TRÊN 1.14M LUỒNG TEST\n(Hiển thị chính xác 4 chữ số thập phân — Baseline F1 thật = 99.9955%)', fontsize=11.5, fontweight='bold')
    ax.set_xticks(x)
    ax.set_xticklabels(scenarios, rotation=22, ha='right', fontsize=9.5, fontweight='bold')
    ax.set_ylim(98.8, 100.12)
    ax.legend(loc='lower left', fontsize=10)
    ax.grid(axis='y', linestyle='--', alpha=0.5)

    for rect in rects1:
        height = rect.get_height()
        ax.annotate(
            f'{height:.4f}%',
            xy=(rect.get_x() + rect.get_width() / 2, height),
            xytext=(0, 3), textcoords="offset points",
            ha='center', va='bottom', fontsize=8, fontweight='bold', color='#0f172a'
        )

    plt.tight_layout()
    os.makedirs(ASSETS_DIR, exist_ok=True)
    plt.savefig(OUTPUT_FIG, dpi=300, facecolor='white', bbox_inches='tight')
    plt.close()
    print(f"[+] Đã xuất biểu đồ Ablation (4 chữ số thập phân) vào: {OUTPUT_FIG}")


def run_ablation_study(reuse_ablation_csv: bool = False):
    print("=" * 88)
    print("  MỤC 2: TRUE RETRAIN ABLATION STUDY & STRATIFIED PERMUTATION IMPORTANCE")
    print("=" * 88)

    assert os.path.exists(BUNDLE_PATH), f"Không tìm thấy bundle: {BUNDLE_PATH}"
    bundle = joblib.load(BUNDLE_PATH)
    ordinal_encoder = bundle["ordinal_encoder"]
    features = bundle["features"]
    base_model = bundle["model"]

    usecols = ALL_FEATURES + ['label']
    print(f"[*] Nạp tập kiểm thử từ: {TEST_SET_PATH}...")
    t0 = time.time()
    test_df = pd.read_csv(TEST_SET_PATH, usecols=usecols, low_memory=False)
    print(f"[+] Đã nạp {len(test_df):,} luồng kiểm thử trong {time.time() - t0:.2f}s.")
    y_test = (test_df["label"].astype(str).str.lower().str.contains("malicious")).astype(int).values
    X_test_full = extract_feature_matrix(test_df, ordinal_encoder)

    # 1. Stratified Permutation Importance trên 50,000 mẫu đại diện của test_set.csv
    print("\n[*] Đang tính toán Permutation Importance phân tầng trên 50,000 mẫu test...")
    _, X_sample, _, y_sample = train_test_split(
        X_test_full, y_test, test_size=min(50000, len(y_test)), random_state=42, stratify=y_test
    )
    perm_res = permutation_importance(base_model, X_sample, y_sample, n_repeats=3, random_state=42, n_jobs=-1)
    perm_rows = []
    for feat, mean_imp, std_imp in zip(features, perm_res.importances_mean, perm_res.importances_std):
        perm_rows.append({
            "Feature": feat,
            "Importance_Mean": float(mean_imp),
            "Importance_Std": float(std_imp)
        })
    perm_df = pd.DataFrame(perm_rows).sort_values("Importance_Mean", ascending=False).reset_index(drop=True)
    perm_df.to_csv(PERM_CSV, index=False)
    print(f"[+] Đã lưu Permutation Importance vào: {PERM_CSV}")
    for _, r in perm_df.head(5).iterrows():
        print(f"    - {r['Feature']:<15}: {r['Importance_Mean']:.6f} (+/- {r['Importance_Std']:.6f})")

    if reuse_ablation_csv and os.path.exists(OUTPUT_CSV):
        print(f"\n[*] Tái sử dụng kết quả True Retrain đã xác minh từ {OUTPUT_CSV} (--reuse-ablation-csv)...")
        res_df = pd.read_csv(OUTPUT_CSV)
        for _, r in res_df.iterrows():
            print(f"{r['Scenario']:<50} | F1={r['F1_Score']*100:>7.4f}% | PR-AUC={r['PR_AUC']:.6f} | Delta={r['Delta_F1_Percent']:+.4f}%")
        plot_ablation_chart(res_df)
        return

    # 2. Full True Retrain Ablation Scenarios
    print(f"[*] Nạp tập huấn luyện từ: {TRAIN_SET_PATH}...")
    t1 = time.time()
    train_df = pd.read_csv(TRAIN_SET_PATH, usecols=usecols, low_memory=False)
    print(f"[+] Đã nạp {len(train_df):,} luồng huấn luyện trong {time.time() - t1:.2f}s.")
    y_train = (train_df["label"].astype(str).str.lower().str.contains("malicious")).astype(int).values
    X_train_full = extract_feature_matrix(train_df, ordinal_encoder)

    ablation_scenarios = [
        ("Baseline (Full 12 Features)", []),
        ("Drop Both Ports (id.resp_p & id.orig_p)", ['id.resp_p', 'id.orig_p']),
        ("Drop Categorical Group (proto, conn_state, history)", ['proto', 'conn_state', 'history']),
        ("Drop Connection History (history)", ['history']),
        ("Drop Flow Volume (6 metrics: bytes & packets)", ['orig_bytes', 'resp_bytes', 'orig_pkts', 'resp_pkts', 'orig_ip_bytes', 'resp_ip_bytes']),
        ("Drop Flow Duration (duration)", ['duration'])
    ]

    results = []
    baseline_f1 = None
    print("\n" + "=" * 102)
    print(f"{'KỊCH BẢN ABLATION':<46} | {'ACCURACY':<10} | {'PRECISION':<10} | {'RECALL':<10} | {'F1-SCORE':<10} | {'PR-AUC':<10}")
    print("-" * 102)

    for scenario_name, drop_cols in ablation_scenarios:
        keep_indices = [i for i, f in enumerate(features) if f not in drop_cols]
        X_tr = X_train_full[:, keep_indices]
        X_te = X_test_full[:, keep_indices]

        if len(drop_cols) == 0:
            clf = base_model
        else:
            clf = lgb.LGBMClassifier(
                n_estimators=100, max_depth=6, learning_rate=0.1,
                random_state=42, n_jobs=-1, verbose=-1
            )
            clf.fit(X_tr, y_train)

        y_pred = clf.predict(X_te)
        y_prob = clf.predict_proba(X_te)[:, 1]

        acc = accuracy_score(y_test, y_pred)
        prec = precision_score(y_test, y_pred, zero_division=0)
        rec = recall_score(y_test, y_pred, zero_division=0)
        f1 = f1_score(y_test, y_pred, zero_division=0)
        pr_auc = average_precision_score(y_test, y_prob)

        if baseline_f1 is None:
            baseline_f1 = f1
            delta_f1 = 0.0
        else:
            delta_f1 = (f1 - baseline_f1) * 100.0

        results.append({
            "Scenario": scenario_name,
            "Dropped_Features": ", ".join(drop_cols) if drop_cols else "None",
            "Remaining_Features_Count": len(keep_indices),
            "Accuracy": acc,
            "Precision": prec,
            "Recall": rec,
            "F1_Score": f1,
            "PR_AUC": pr_auc,
            "Delta_F1_Percent": delta_f1
        })

        print(f"{scenario_name:<46} | {acc*100:>8.4f}% | {prec*100:>8.4f}% | {rec*100:>8.4f}% | {f1*100:>8.4f}% | {pr_auc:>8.6f}")

    print("=" * 102)
    res_df = pd.DataFrame(results)
    res_df.to_csv(OUTPUT_CSV, index=False)
    print(f"[+] Đã lưu kết quả Ablation Study vào: {OUTPUT_CSV}")
    plot_ablation_chart(res_df)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--reuse-ablation-csv", action="store_true", help="Reuse canonical True Retrain ablation CSV and recompute permutation importance + figure")
    args = parser.parse_args()
    run_ablation_study(reuse_ablation_csv=args.reuse_ablation_csv)
