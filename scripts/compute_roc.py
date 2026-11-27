# -*- coding: utf-8 -*-
"""
Canonical ROC & PR-AUC Evaluation on Full Dataset (Option A)
Script tính toán ROC-AUC và PR-AUC công bằng cho cả 5 mô hình Machine Learning.

Yêu cầu chuẩn hóa:
1. Đánh giá trên toàn bộ 1.139.259 dòng của test_set.csv.
2. In kết quả ROC-AUC và PR-AUC với 6 chữ số thập phân (không làm tròn 1.0).
3. Sử dụng đầu vào nhất quán:
   - Logistic Regression nhận [scaled_9, encoded_3]
   - 4 mô hình cây nhận [raw_9, encoded_3]
4. Xuất kết quả vào roc_auc_results.csv và vẽ 2 panel (ROC Curve & PR Curve) tại report_assets/fig15_roc_curves.png.
"""

import os
import sys
import time
import joblib
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from sklearn.linear_model import LogisticRegression
from sklearn.tree import DecisionTreeClassifier
from sklearn.ensemble import RandomForestClassifier
import xgboost as xgb
from sklearn.metrics import roc_curve, roc_auc_score, precision_recall_curve, average_precision_score

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)
BUNDLE_PATH = os.path.join(BASE_DIR, "iot_nids_bundle.joblib")
TRAIN_SET_CSV = os.path.join(BASE_DIR, "train_set.csv")
TEST_SET_CSV = os.path.join(BASE_DIR, "test_set.csv")
ROC_CSV_OUT = os.path.join(BASE_DIR, "roc_auc_results.csv")
REPORT_ASSETS_DIR = os.path.join(BASE_DIR, "report_assets")
FIG15_PATH = os.path.join(REPORT_ASSETS_DIR, "fig15_roc_curves.png")

NUMERIC_FEATURES = [
    'id.orig_p', 'id.resp_p', 'duration', 'orig_bytes', 'resp_bytes',
    'orig_pkts', 'orig_ip_bytes', 'resp_pkts', 'resp_ip_bytes'
]
CATEGORICAL_FEATURES = ['proto', 'conn_state', 'history']
ALL_FEATURES = NUMERIC_FEATURES + CATEGORICAL_FEATURES


def compute_roc_curves():
    print("=" * 84)
    print("  TÍNH TOÁN ĐƯỜNG CONG ROC VÀ PR-AUC TRÊN TOÀN BỘ 1.139.259 DÒNG TEST")
    print("=" * 84)

    assert os.path.exists(BUNDLE_PATH), f"Không tìm thấy bundle tại: {BUNDLE_PATH}"
    print(f"[*] Nạp mô hình LightGBM từ bundle: {BUNDLE_PATH}...")
    bundle = joblib.load(BUNDLE_PATH)
    lgbm_model = bundle["model"]
    ordinal_encoder = bundle["ordinal_encoder"]
    scaler = bundle["scaler"]

    print(f"[*] Nạp toàn bộ tập Test từ: {TEST_SET_CSV}...")
    t0 = time.time()
    test_df = pd.read_csv(TEST_SET_CSV, low_memory=False)
    print(f"[+] Đã nạp {len(test_df):,} dòng test trong {time.time() - t0:.2f}s.")

    y_test = (test_df["label"].astype(str).str.lower().str.contains("malicious")).astype(int).values

    # Tiền xử lý Test features
    X_te_num_raw = np.zeros((len(test_df), len(NUMERIC_FEATURES)), dtype=np.float32)
    for i, col in enumerate(NUMERIC_FEATURES):
        if col in test_df.columns:
            s_te = test_df[col].replace('-', 0).replace('(empty)', 0)
            X_te_num_raw[:, i] = pd.to_numeric(s_te, errors='coerce').fillna(0.0).values.astype(np.float32)

    X_te_num_scl = scaler.transform(X_te_num_raw).astype(np.float32)

    test_cat_df = pd.DataFrame(index=test_df.index)
    for col in CATEGORICAL_FEATURES:
        test_cat_df[col] = test_df[col].replace('-', 'UNKNOWN').replace('(empty)', 'UNKNOWN').astype(str)

    X_te_cat_enc = ordinal_encoder.transform(test_cat_df[CATEGORICAL_FEATURES]).astype(np.float32)

    X_te_tree = np.hstack([X_te_num_raw, X_te_cat_enc]).astype(np.float32)
    X_te_scl = np.hstack([X_te_num_scl, X_te_cat_enc]).astype(np.float32)

    # Nạp Train để huấn luyện 4 mô hình đối chứng nếu chưa có
    print(f"[*] Nạp dữ liệu Train từ: {TRAIN_SET_CSV}...")
    t1 = time.time()
    train_df = pd.read_csv(TRAIN_SET_CSV, low_memory=False)
    print(f"[+] Đã nạp {len(train_df):,} dòng train trong {time.time() - t1:.2f}s.")

    y_train = (train_df["label"].astype(str).str.lower().str.contains("malicious")).astype(int).values

    X_tr_num_raw = np.zeros((len(train_df), len(NUMERIC_FEATURES)), dtype=np.float32)
    for i, col in enumerate(NUMERIC_FEATURES):
        if col in train_df.columns:
            s_tr = train_df[col].replace('-', 0).replace('(empty)', 0)
            X_tr_num_raw[:, i] = pd.to_numeric(s_tr, errors='coerce').fillna(0.0).values.astype(np.float32)

    X_tr_num_scl = scaler.transform(X_tr_num_raw).astype(np.float32)

    train_cat_df = pd.DataFrame(index=train_df.index)
    for col in CATEGORICAL_FEATURES:
        train_cat_df[col] = train_df[col].replace('-', 'UNKNOWN').replace('(empty)', 'UNKNOWN').astype(str)

    X_tr_cat_enc = ordinal_encoder.transform(train_cat_df[CATEGORICAL_FEATURES]).astype(np.float32)

    X_tr_tree = np.hstack([X_tr_num_raw, X_tr_cat_enc]).astype(np.float32)
    X_tr_scl = np.hstack([X_tr_num_scl, X_tr_cat_enc]).astype(np.float32)

    # Định nghĩa 5 mô hình
    models = {
        "Logistic Regression": {
            "model": LogisticRegression(max_iter=200, random_state=42),
            "X_tr": X_tr_scl,
            "X_te": X_te_scl,
            "color": "#1f77b4"
        },
        "Decision Tree": {
            "model": DecisionTreeClassifier(max_depth=12, random_state=42),
            "X_tr": X_tr_tree,
            "X_te": X_te_tree,
            "color": "#ff7f0e"
        },
        "Random Forest": {
            "model": RandomForestClassifier(n_estimators=25, max_depth=12, n_jobs=-1, random_state=42),
            "X_tr": X_tr_tree,
            "X_te": X_te_tree,
            "color": "#2ca02c"
        },
        "XGBoost": {
            "model": xgb.XGBClassifier(
                n_estimators=100, max_depth=6, learning_rate=0.1,
                eval_metric='logloss', random_state=42, n_jobs=-1, tree_method='hist'
            ),
            "X_tr": X_tr_tree,
            "X_te": X_te_tree,
            "color": "#9467bd"
        },
        "LightGBM": {
            "model": lgbm_model,
            "X_tr": None,
            "X_te": X_te_tree,
            "color": "#d62728"
        }
    }

    results = []
    plot_data = []

    print("\n" + "=" * 84)
    print(f"{'MÔ HÌNH':<22} | {'ROC-AUC (6 chữ số)':<22} | {'PR-AUC (6 chữ số)':<22}")
    print("-" * 84)

    for name, cfg in models.items():
        clf = cfg["model"]
        X_tr = cfg["X_tr"]
        X_te = cfg["X_te"]
        color = cfg["color"]

        if X_tr is not None:
            t_fit = time.time()
            clf.fit(X_tr, y_train)
            print(f"[*] Huấn luyện xong {name} trong {time.time() - t_fit:.2f}s.")

        # Dự đoán xác suất
        y_prob = clf.predict_proba(X_te)[:, 1]

        roc_auc = float(roc_auc_score(y_test, y_prob))
        pr_auc = float(average_precision_score(y_test, y_prob))

        fpr, tpr, _ = roc_curve(y_test, y_prob)
        precision, recall, _ = precision_recall_curve(y_test, y_prob)

        results.append({
            "Model": name,
            "ROC_AUC": f"{roc_auc:.6f}",
            "PR_AUC": f"{pr_auc:.6f}",
            "ROC_AUC_Raw": roc_auc,
            "PR_AUC_Raw": pr_auc
        })
        plot_data.append((name, fpr, tpr, roc_auc, precision, recall, pr_auc, color))

        print(f"{name:<22} | {roc_auc:.6f}                 | {pr_auc:.6f}")

    print("=" * 84)

    # Lưu CSV
    res_df = pd.DataFrame(results)[["Model", "ROC_AUC", "PR_AUC"]]
    res_df.to_csv(ROC_CSV_OUT, index=False)
    print(f"[+] Đã lưu kết quả định lượng vào: {ROC_CSV_OUT}")

    # Vẽ biểu đồ 2 panel
    plt.style.use('seaborn-v0_8-whitegrid' if 'seaborn-v0_8-whitegrid' in plt.style.available else 'default')
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15, 6), dpi=300)

    for name, fpr, tpr, roc_auc, precision, recall, pr_auc, color in plot_data:
        lw = 2.5 if name == "LightGBM" else 1.8
        ls = '-' if name == "LightGBM" else '--'
        ax1.plot(fpr, tpr, label=f"{name} (AUC = {roc_auc:.6f})", color=color, linewidth=lw, linestyle=ls)
        ax2.plot(recall, precision, label=f"{name} (PR-AUC = {pr_auc:.6f})", color=color, linewidth=lw, linestyle=ls)

    ax1.plot([0, 1], [0, 1], 'k:', label="Random Guess (AUC = 0.500000)", alpha=0.6)
    ax1.set_xlabel("False Positive Rate (FPR)", fontsize=11, fontweight='bold')
    ax1.set_ylabel("True Positive Rate (TPR / Recall)", fontsize=11, fontweight='bold')
    ax1.set_title("Receiver Operating Characteristic (ROC)", fontsize=12, fontweight='bold')
    ax1.legend(loc="lower right", fontsize=9.5)
    ax1.grid(True, linestyle="--", alpha=0.5)

    baseline_pr = float(np.sum(y_test == 1)) / len(y_test)
    ax2.axhline(baseline_pr, color='k', linestyle=':', label=f"No Skill Baseline ({baseline_pr:.4f})", alpha=0.6)
    ax2.set_xlabel("Recall", fontsize=11, fontweight='bold')
    ax2.set_ylabel("Precision", fontsize=11, fontweight='bold')
    ax2.set_title("Precision-Recall (PR) Curve", fontsize=12, fontweight='bold')
    ax2.legend(loc="lower left", fontsize=9.5)
    ax2.grid(True, linestyle="--", alpha=0.5)

    plt.suptitle("ĐỐI SÁNH ĐƯỜNG CONG ROC VÀ PRECISION-RECALL TRÊN TOÀN BỘ 1.139.259 DÒNG TEST", fontsize=13, fontweight='bold', y=0.98)
    plt.tight_layout()
    os.makedirs(REPORT_ASSETS_DIR, exist_ok=True)
    plt.savefig(FIG15_PATH, dpi=300, bbox_inches='tight')
    plt.close()
    print(f"[+] Đã xuất biểu đồ 2 panel vào: {FIG15_PATH}")


if __name__ == "__main__":
    compute_roc_curves()
