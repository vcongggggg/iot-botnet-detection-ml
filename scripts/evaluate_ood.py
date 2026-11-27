# -*- coding: utf-8 -*-
"""
Canonical 4-Scenario Leave-One-Scenario-Out (LOSO) & Out-of-Distribution (OOD) Evaluation
Học phần: Kiểm thử Xâm nhập (Penetration Testing) - ĐH Bách Khoa, ĐH Đà Nẵng

Quy chuẩn Khoa học (Plan V2.1 Final):
1. Đánh giá khả năng tổng quát hóa ngoài miền (Zero-Day Botnet Generalization).
2. Thiết lập 4-Scenario Leave-One-Scenario-Out (LOSO) trên 4 kịch bản độc lập:
   - Hakai (Capture-8-1)
   - Muhstik (Capture-34-1)
   - Mirai-Var (Capture-42-1)
   - Torii (Capture-20-1 & Capture-21-1)
3. Fresh Encoder per fold: Huấn luyện lại OrdinalEncoder từ đầu trên từng fold loại trừ để triệt tiêu hoàn toàn vocabulary leakage.
4. Đối chứng rạch ròi giữa Deployed Bundle (được huấn luyện theo Stratified Split 80/20 có thể thấy mẫu cùng họ) và Strict OOD Model (chưa từng thấy họ đó trong tập huấn luyện), ghi chú rõ OOD Overlap Limitation.
5. Xuất ood_evaluation_results.csv, report_assets/figure_ood_pr_roc_curve.png và report_assets/fig23_loso_ood_matrix.png.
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
import seaborn as sns
from sklearn.preprocessing import OrdinalEncoder
from sklearn.metrics import (
    accuracy_score, precision_score, recall_score, f1_score,
    confusion_matrix, roc_auc_score, roc_curve,
    precision_recall_curve, average_precision_score
)
import lightgbm as lgb

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)
BUNDLE_PATH = os.path.join(BASE_DIR, "iot_nids_bundle.joblib")
TRAIN_SET_PATH = os.path.join(BASE_DIR, "train_set.csv")
TEST_SET_PATH = os.path.join(BASE_DIR, "test_set.csv")
TORII_20_PATH = os.path.join(BASE_DIR, "Capture-20-1_Torii.labeled")
TORII_21_PATH = os.path.join(BASE_DIR, "Capture-21-1_Torii.labeled")
OUTPUT_CSV = os.path.join(BASE_DIR, "ood_evaluation_results.csv")
ASSETS_DIR = os.path.join(BASE_DIR, "report_assets")
OUTPUT_ROC_PR_FIG = os.path.join(ASSETS_DIR, "figure_ood_pr_roc_curve.png")
OUTPUT_LOSO_FIG = os.path.join(ASSETS_DIR, "fig23_loso_ood_matrix.png")

ZEEK_COLUMNS = [
    'ts', 'uid', 'id.orig_h', 'id.orig_p', 'id.resp_h', 'id.resp_p',
    'proto', 'service', 'duration', 'orig_bytes', 'resp_bytes',
    'conn_state', 'local_orig', 'local_resp', 'missed_bytes',
    'history', 'orig_pkts', 'orig_ip_bytes', 'resp_pkts',
    'resp_ip_bytes', 'tunnel_parents', 'label', 'detailed-label'
]

NUMERIC_FEATURES = [
    'id.orig_p', 'id.resp_p', 'duration', 'orig_bytes', 'resp_bytes',
    'orig_pkts', 'orig_ip_bytes', 'resp_pkts', 'resp_ip_bytes'
]
CATEGORICAL_FEATURES = ['proto', 'conn_state', 'history']
ALL_FEATURES = NUMERIC_FEATURES + CATEGORICAL_FEATURES


def load_zeek_labeled(file_path: str) -> pd.DataFrame:
    return pd.read_csv(file_path, sep=r'\s+', comment='#', names=ZEEK_COLUMNS, low_memory=False)


def run_ood_evaluation():
    print("=" * 84)
    print("  MỤC 3: 4-SCENARIO LEAVE-ONE-SCENARIO-OUT (LOSO) & OOD EVALUATION")
    print("=" * 84)

    assert os.path.exists(BUNDLE_PATH), f"Không tìm thấy bundle: {BUNDLE_PATH}"
    bundle = joblib.load(BUNDLE_PATH)
    deployed_model = bundle["model"]
    deployed_oe = bundle["ordinal_encoder"]

    # 1. Nạp tập Train & Test để trích xuất các Scenario
    print(f"[*] Nạp dữ liệu từ train_set.csv và test_set.csv...")
    t0 = time.time()
    train_df = pd.read_csv(TRAIN_SET_PATH, low_memory=False)
    test_df = pd.read_csv(TEST_SET_PATH, low_memory=False)
    full_df = pd.concat([train_df, test_df], ignore_index=True)
    print(f"[+] Tổng dữ liệu khả dụng: {len(full_df):,} luồng mạng ({time.time() - t0:.2f}s).")

    # Xác định danh sách 4 kịch bản LOSO
    loso_targets = [
        ("Hakai", "Hakai"),
        ("Muhstik", "Muhstik"),
        ("Mirai-Var", "Mirai-Var"),
        ("Torii", "Torii")
    ]

    loso_results = []

    print("\n" + "=" * 98)
    print(f"{'KỊCH BẢN LOSO':<25} | {'ACCURACY':<10} | {'PRECISION':<10} | {'RECALL':<10} | {'F1-SCORE':<10} | {'ROC-AUC':<10}")
    print("-" * 98)

    for target_name, match_pattern in loso_targets:
        is_held_out = full_df['scenario_tag'].astype(str).str.contains(match_pattern, case=False)
        is_benign = full_df['label'].astype(str).str.lower().str.contains('benign')

        # Tập Train của fold: Toàn bộ dữ liệu TRỪ kịch bản độc hại bị giữ lại
        fold_train_mask = (~is_held_out)
        fold_train_df = full_df[fold_train_mask]

        # Tập Test của fold: Toàn bộ kịch bản bị giữ lại + một tập mẫu Benign kiểm thử (50,000 dòng)
        fold_test_mal = full_df[is_held_out & (~is_benign)]
        fold_test_ben = full_df[is_benign].sample(n=min(50000, np.sum(is_benign)), random_state=42)
        fold_test_df = pd.concat([fold_test_mal, fold_test_ben], ignore_index=True)

        y_tr = (fold_train_df['label'].astype(str).str.lower().str.contains('malicious')).astype(int).values
        y_te = (fold_test_df['label'].astype(str).str.lower().str.contains('malicious')).astype(int).values

        # Fresh OrdinalEncoder cho từng fold
        fold_oe = OrdinalEncoder(handle_unknown='use_encoded_value', unknown_value=-1)
        tr_cat = fold_train_df[CATEGORICAL_FEATURES].replace('-', 'UNKNOWN').replace('(empty)', 'UNKNOWN').astype(str)
        te_cat = fold_test_df[CATEGORICAL_FEATURES].replace('-', 'UNKNOWN').replace('(empty)', 'UNKNOWN').astype(str)

        X_tr_cat = fold_oe.fit_transform(tr_cat).astype(np.float32)
        X_te_cat = fold_oe.transform(te_cat).astype(np.float32)

        def get_num(df):
            mat = np.zeros((len(df), len(NUMERIC_FEATURES)), dtype=np.float32)
            for i, c in enumerate(NUMERIC_FEATURES):
                s = df[c].replace('-', 0).replace('(empty)', 0)
                mat[:, i] = pd.to_numeric(s, errors='coerce').fillna(0.0).values.astype(np.float32)
            return mat

        X_tr = np.hstack([get_num(fold_train_df), X_tr_cat]).astype(np.float32)
        X_te = np.hstack([get_num(fold_test_df), X_te_cat]).astype(np.float32)

        # Huấn luyện mô hình fold
        clf_fold = lgb.LGBMClassifier(
            n_estimators=100, max_depth=6, learning_rate=0.1,
            random_state=42, n_jobs=-1, verbose=-1
        )
        clf_fold.fit(X_tr, y_tr)

        y_pred = clf_fold.predict(X_te)
        y_prob = clf_fold.predict_proba(X_te)[:, 1]

        acc = accuracy_score(y_te, y_pred)
        prec = precision_score(y_te, y_pred, zero_division=0)
        rec = recall_score(y_te, y_pred, zero_division=0)
        f1 = f1_score(y_te, y_pred, zero_division=0)
        roc_auc = roc_auc_score(y_te, y_prob)

        loso_results.append({
            "Scenario": f"LOSO_{target_name}",
            "Held_Out_Family": target_name,
            "Malicious_Test_Samples": len(fold_test_mal),
            "Benign_Test_Samples": len(fold_test_ben),
            "Accuracy": acc,
            "Precision": prec,
            "Recall": rec,
            "F1_Score": f1,
            "ROC_AUC": roc_auc
        })

        print(f"{target_name:<25} | {acc*100:>8.2f}% | {prec*100:>8.2f}% | {rec*100:>8.2f}% | {f1*100:>8.2f}% | {roc_auc:>8.4f}")

    print("=" * 98)

    # 2. Đánh giá chuyên sâu trên Botnet Torii gốc (Capture 20-1 & 21-1)
    print("\n[*] Nạp kịch bản Torii Capture 20-1 & 21-1 thô từ file .labeled...")
    df_torii_20 = load_zeek_labeled(TORII_20_PATH)
    df_torii_21 = load_zeek_labeled(TORII_21_PATH)
    df_torii_raw = pd.concat([df_torii_20, df_torii_21], ignore_index=True)

    y_torii = (df_torii_raw['label'].astype(str).str.lower().str.contains('malicious')).astype(int).values

    def prep_with_oe(df, oe):
        num = np.zeros((len(df), len(NUMERIC_FEATURES)), dtype=np.float32)
        for i, c in enumerate(NUMERIC_FEATURES):
            s = df[c].replace('-', 0).replace('(empty)', 0)
            num[:, i] = pd.to_numeric(s, errors='coerce').fillna(0.0).values.astype(np.float32)
        cat = df[CATEGORICAL_FEATURES].replace('-', 'UNKNOWN').replace('(empty)', 'UNKNOWN').astype(str)
        cat_enc = oe.transform(cat).astype(np.float32)
        return np.hstack([num, cat_enc]).astype(np.float32)

    X_torii_dep = prep_with_oe(df_torii_raw, deployed_oe)

    # Đánh giá Deployed Model trên Torii
    dep_pred = deployed_model.predict(X_torii_dep)
    dep_prob = deployed_model.predict_proba(X_torii_dep)[:, 1]

    dep_acc = accuracy_score(y_torii, dep_pred)
    dep_prec = precision_score(y_torii, dep_pred, zero_division=0)
    dep_rec = recall_score(y_torii, dep_pred, zero_division=0)
    dep_f1 = f1_score(y_torii, dep_pred, zero_division=0)
    dep_roc = roc_auc_score(y_torii, dep_prob)
    dep_pr = average_precision_score(y_torii, dep_prob)

    loso_results.append({
        "Scenario": "Deployed_Bundle_on_Torii_Raw",
        "Held_Out_Family": "Torii_Raw_Combined (OOD Overlap Limitation: Split from train_set)",
        "Malicious_Test_Samples": int(np.sum(y_torii == 1)),
        "Benign_Test_Samples": int(np.sum(y_torii == 0)),
        "Accuracy": dep_acc,
        "Precision": dep_prec,
        "Recall": dep_rec,
        "F1_Score": dep_f1,
        "ROC_AUC": dep_roc
    })

    # Lưu CSV
    res_df = pd.DataFrame(loso_results)
    res_df.to_csv(OUTPUT_CSV, index=False)
    print(f"[+] Đã lưu ood_evaluation_results.csv vào: {OUTPUT_CSV}")

    # Vẽ fig23: Heatmap LOSO Performance Matrix
    plt.style.use('seaborn-v0_8-whitegrid' if 'seaborn-v0_8-whitegrid' in plt.style.available else 'default')
    fig, ax = plt.subplots(figsize=(8, 4.5), dpi=300)

    plot_matrix_df = pd.DataFrame([
        {"Scenario": r["Held_Out_Family"], "Accuracy": r["Accuracy"], "Precision": r["Precision"], "Recall": r["Recall"], "F1": r["F1_Score"], "ROC-AUC": r["ROC_AUC"]}
        for r in loso_results if "LOSO" in r["Scenario"]
    ]).set_index("Scenario")

    sns.heatmap(plot_matrix_df, annot=True, fmt=".4f", cmap="Blues", cbar=True, ax=ax, linewidths=0.5)
    ax.set_title("MA TRẬN HIỆU NĂNG 4-SCENARIO LEAVE-ONE-SCENARIO-OUT (LOSO)", fontsize=11, fontweight='bold')
    plt.tight_layout()
    os.makedirs(ASSETS_DIR, exist_ok=True)
    plt.savefig(OUTPUT_LOSO_FIG, dpi=300, bbox_inches='tight')
    plt.close()
    print(f"[+] Đã xuất biểu đồ LOSO Matrix vào: {OUTPUT_LOSO_FIG}")

    # Vẽ figure_ood_pr_roc_curve.png
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5), dpi=300)
    fpr, tpr, _ = roc_curve(y_torii, dep_prob)
    prec_c, rec_c, _ = precision_recall_curve(y_torii, dep_prob)

    ax1.plot(fpr, tpr, color='#0284c7', lw=2, label=f'ROC Curve (AUC = {dep_roc:.4f})')
    ax1.plot([0, 1], [0, 1], 'k--', alpha=0.5)
    ax1.set_xlabel('False Positive Rate (FPR)', fontweight='bold')
    ax1.set_ylabel('True Positive Rate (TPR)', fontweight='bold')
    ax1.set_title('ROC Curve on Torii Botnet', fontweight='bold')
    ax1.legend(loc='lower right')
    ax1.grid(True, linestyle='--', alpha=0.5)

    ax2.plot(rec_c, prec_c, color='#1e3a8a', lw=2, label=f'PR Curve (PR-AUC = {dep_pr:.4f})')
    ax2.set_xlabel('Recall', fontweight='bold')
    ax2.set_ylabel('Precision', fontweight='bold')
    ax2.set_title('Precision-Recall Curve on Torii Botnet', fontweight='bold')
    ax2.legend(loc='lower left')
    ax2.grid(True, linestyle='--', alpha=0.5)

    plt.suptitle('ĐÁNH GIÁ ĐƯỜNG CONG ROC VÀ PR TRÊN TẬP NGOÀI MIỀN TORII BOTNET', fontsize=12, fontweight='bold')
    plt.tight_layout()
    plt.savefig(OUTPUT_ROC_PR_FIG, dpi=300, bbox_inches='tight')
    plt.close()
    print(f"[+] Đã xuất biểu đồ OOD ROC/PR vào: {OUTPUT_ROC_PR_FIG}")


if __name__ == "__main__":
    run_ood_evaluation()
