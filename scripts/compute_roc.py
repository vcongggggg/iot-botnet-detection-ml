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
from sklearn.metrics import roc_curve, roc_auc_score, precision_recall_curve, average_precision_score

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)
from nids_encoders import ALL_FEATURES, binary_label, extract_features, get_binary_model_specs, load_active_split

BUNDLE_PATH = os.path.join(BASE_DIR, "iot_nids_bundle.joblib")
BENCHMARK_CACHE_PATH = os.path.join(BASE_DIR, "models", "binary_benchmark_cache.joblib")
TRAIN_SET_CSV = os.path.join(BASE_DIR, "train_set.csv")
TEST_SET_CSV = os.path.join(BASE_DIR, "test_set.csv")
ROC_CSV_OUT = os.path.join(BASE_DIR, "roc_auc_results.csv")
REPORT_ASSETS_DIR = os.path.join(BASE_DIR, "report_assets")
FIG15_PATH = os.path.join(REPORT_ASSETS_DIR, "fig15_roc_curves.png")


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

    usecols = ALL_FEATURES + ["label"]
    print("[*] Nạp toàn bộ tập Test hiện hành...")
    t0 = time.time()
    test_df = load_active_split("test", usecols=usecols, base_dir=BASE_DIR)
    print(f"[+] Đã nạp {len(test_df):,} dòng test trong {time.time() - t0:.2f}s.")

    y_test = binary_label(test_df["label"]).values
    X_te_tree, X_te_scl = extract_features(test_df, ordinal_encoder, scaler=scaler)

    specs = get_binary_model_specs(n_jobs=-1)
    cached_models = {}
    if os.path.exists(BENCHMARK_CACHE_PATH):
        print(f"[*] Tải cache 5 mô hình nhị phân từ {BENCHMARK_CACHE_PATH} (bỏ qua retrain trùng lặp)...")
        cached_models = joblib.load(BENCHMARK_CACHE_PATH).get("models", {})

    X_tr_tree = X_tr_scl = y_train = None
    if not all(name in cached_models for name in specs if name != "LightGBM"):
        print("[*] Chưa có cache đầy đủ, nạp dữ liệu Train hiện hành...")
        t1 = time.time()
        train_df = load_active_split("train", usecols=usecols, base_dir=BASE_DIR)
        print(f"[+] Đã nạp {len(train_df):,} dòng train trong {time.time() - t1:.2f}s.")
        y_train = binary_label(train_df["label"]).values
        X_tr_tree, X_tr_scl = extract_features(train_df, ordinal_encoder, scaler=scaler)

    models = {}
    for name, spec in specs.items():
        if name == "LightGBM":
            models[name] = {"model": lgbm_model, "X_tr": None, "X_te": X_te_tree, "color": spec["color"]}
        elif name in cached_models:
            models[name] = {
                "model": cached_models[name],
                "X_tr": None,
                "X_te": X_te_scl if spec["scaled"] else X_te_tree,
                "color": spec["color"],
            }
        else:
            models[name] = {
                "model": spec["model"],
                "X_tr": X_tr_scl if spec["scaled"] else X_tr_tree,
                "X_te": X_te_scl if spec["scaled"] else X_te_tree,
                "color": spec["color"],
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

    plt.suptitle(f"ĐỐI SÁNH ĐƯỜNG CONG ROC VÀ PRECISION-RECALL TRÊN TOÀN BỘ {len(y_test):,} DÒNG TEST", fontsize=13, fontweight='bold', y=0.98)
    plt.tight_layout()
    os.makedirs(REPORT_ASSETS_DIR, exist_ok=True)
    plt.savefig(FIG15_PATH, dpi=300, bbox_inches='tight')
    plt.close()
    print(f"[+] Đã xuất biểu đồ 2 panel vào: {FIG15_PATH}")


if __name__ == "__main__":
    compute_roc_curves()
