# -*- coding: utf-8 -*-
"""
Canonical 4-Scenario Leave-One-Scenario-Out (LOSO) & Out-of-Distribution (OOD) Evaluation
Học phần: Kiểm thử Xâm nhập (Penetration Testing) - ĐH Bách Khoa, ĐH Đà Nẵng

Quy chuẩn Khoa học (Muse Decision D1 — Zero Contamination):
1. Đọc train_set.csv (4.557.036 dòng) và test_set.csv (1.139.259 dòng) TÁCH BIỆT (không gộp train+test).
2. Cố định Hold-out Benign Pool gồm 50.000 mẫu Benign rút 100% từ test_set.csv (random_state=42,
   loại trừ Torii nếu có) — đảm bảo 0% giao cắt với bất kỳ fold train nào (chỉ rút từ train_set.csv).
3. Mỗi fold LOSO (Hakai, Muhstik, Mirai-Var, Torii):
   - Fold Train = train_set.csv TRỪ kịch bản hold-out.
   - Fresh OrdinalEncoder(handle_unknown='use_encoded_value', unknown_value=-1) FIT CHỈ TRÊN fold Train.
   - Fold Test = toàn bộ mẫu Malicious hold-out + 50.000 Fixed Benign Pool.
4. Báo cáo TRUNG THỰC đầy đủ: Accuracy, Precision, Recall, F1@0.5, ROC_AUC, PR_AUC, FPR, FNR cho cả 4 fold,
   cùng đối chứng Strict OOD Torii Model vs Deployed Bundle trên 6.495 luồng Torii thô (Capture-20-1 & 21-1),
   ghi rõ OOD Overlap Limitation của Deployed Bundle.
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
SLIDE_ASSETS_DIR = os.path.join(BASE_DIR, "figures_slide")
OUTPUT_ROC_PR_FIG = os.path.join(ASSETS_DIR, "figure_ood_pr_roc_curve.png")
OUTPUT_LOSO_FIG = os.path.join(ASSETS_DIR, "fig23_loso_ood_matrix.png")
SLIDE_OOD_FIG = os.path.join(SLIDE_ASSETS_DIR, "ood_results.png")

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


def build_feature_matrix(df: pd.DataFrame, oe: OrdinalEncoder) -> np.ndarray:
    num = np.zeros((len(df), len(NUMERIC_FEATURES)), dtype=np.float32)
    for i, c in enumerate(NUMERIC_FEATURES):
        s = df[c].replace('-', 0).replace('(empty)', 0)
        num[:, i] = pd.to_numeric(s, errors='coerce').fillna(0.0).values.astype(np.float32)
    cat = pd.DataFrame(index=df.index)
    for c in CATEGORICAL_FEATURES:
        cat[c] = df[c].replace('-', 'UNKNOWN').replace('(empty)', 'UNKNOWN').astype(str)
    cat_enc = oe.transform(cat[CATEGORICAL_FEATURES]).astype(np.float32)
    return np.hstack([num, cat_enc]).astype(np.float32)


def compute_metrics_row(name, family, train_count, mal_count, ben_count, y_true, y_pred, y_prob):
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
    acc = accuracy_score(y_true, y_pred)
    prec = precision_score(y_true, y_pred, zero_division=0)
    rec = recall_score(y_true, y_pred, zero_division=0)
    f1 = f1_score(y_true, y_pred, zero_division=0)
    roc_auc = roc_auc_score(y_true, y_prob)
    pr_auc = average_precision_score(y_true, y_prob)
    fpr = fp / (fp + tn) if (fp + tn) > 0 else 0.0
    fnr = fn / (fn + tp) if (fn + tp) > 0 else 0.0
    return {
        "Scenario": name,
        "Held_Out_Family": family,
        "Train_Samples": int(train_count),
        "Malicious_Test_Samples": int(mal_count),
        "Benign_Test_Samples": int(ben_count),
        "TP": int(tp),
        "TN": int(tn),
        "FP": int(fp),
        "FN": int(fn),
        "Accuracy": float(acc),
        "Precision": float(prec),
        "Recall": float(rec),
        "F1_Score": float(f1),
        "ROC_AUC": float(roc_auc),
        "PR_AUC": float(pr_auc),
        "FPR": float(fpr),
        "FNR": float(fnr),
    }


def run_ood_evaluation():
    print("=" * 98)
    print("  MỤC 3: CLEAN 4-SCENARIO LEAVE-ONE-SCENARIO-OUT (LOSO) & TORII OOD (ZERO CONTAMINATION)")
    print("=" * 98)

    assert os.path.exists(BUNDLE_PATH), f"Không tìm thấy bundle: {BUNDLE_PATH}"
    bundle = joblib.load(BUNDLE_PATH)
    deployed_model = bundle["model"]
    deployed_oe = bundle["ordinal_encoder"]

    usecols = ALL_FEATURES + ['label', 'scenario_tag']
    print(f"[*] Nạp tách biệt train_set.csv & test_set.csv (chỉ các cột cần thiết)...")
    t0 = time.time()
    train_df = pd.read_csv(TRAIN_SET_PATH, usecols=usecols, low_memory=False)
    test_df = pd.read_csv(TEST_SET_PATH, usecols=usecols, low_memory=False)
    print(f"[+] Train: {len(train_df):,} dòng | Test: {len(test_df):,} dòng ({time.time() - t0:.2f}s).")

    # Quyết định D1 của Muse: Hold-out Benign Pool cố định 50.000 mẫu CHỈ từ test_set.csv (seed=42)
    is_test_benign = test_df['label'].astype(str).str.lower().str.contains('benign')
    non_torii_benign = test_df[is_test_benign & (~test_df['scenario_tag'].astype(str).str.contains('Torii', case=False, na=False))]
    fixed_benign_pool = non_torii_benign.sample(n=min(50000, len(non_torii_benign)), random_state=42).copy()
    print(f"[+] Đã khóa Fixed Benign Hold-out Pool: {len(fixed_benign_pool):,} dòng rút 100% từ test_set.csv (0% giao cắt tập Train).")

    # Nạp kịch bản Torii Capture 20-1 & 21-1 gốc (.labeled) để test đầy đủ 30 mẫu Torii & 6.465 Benign gốc
    df_torii_20 = load_zeek_labeled(TORII_20_PATH)
    df_torii_21 = load_zeek_labeled(TORII_21_PATH)
    df_torii_raw = pd.concat([df_torii_20, df_torii_21], ignore_index=True)
    y_torii_raw = (df_torii_raw['label'].astype(str).str.lower().str.contains('malicious')).astype(int).values

    loso_targets = [
        ("Hakai", "Hakai"),
        ("Muhstik", "Muhstik"),
        ("Mirai-Var", "Mirai-Var"),
        ("Torii", "Torii")
    ]

    loso_results = []
    strict_torii_model = None
    strict_torii_oe = None

    print("\n" + "=" * 112)
    print(f"{'KỊCH BẢN LOSO':<16} | {'TRAIN':>10} | {'MAL/BEN':>13} | {'ACC':>7} | {'PREC':>7} | {'REC':>7} | {'F1@0.5':>7} | {'ROC-AUC':>8} | {'PR-AUC':>8}")
    print("-" * 112)

    for target_name, match_pattern in loso_targets:
        # Fold train = CHỈ train_set.csv trừ held-out family
        train_held_out_mask = train_df['scenario_tag'].astype(str).str.contains(match_pattern, case=False, na=False)
        fold_train_df = train_df[~train_held_out_mask]

        if target_name == "Torii":
            # Trên test_set.csv chỉ có 2 mẫu Torii; dùng đủ 30 mẫu Torii malicious từ raw Torii captures (0% overlap với fold_train_df)
            torii_mal_mask = df_torii_raw['label'].astype(str).str.lower().str.contains('malicious')
            fold_test_mal = df_torii_raw[torii_mal_mask][ALL_FEATURES + ['label']].copy()
        else:
            test_mal_mask = (
                test_df['scenario_tag'].astype(str).str.contains(match_pattern, case=False, na=False)
                & (~is_test_benign)
            )
            fold_test_mal = test_df[test_mal_mask].copy()

        fold_test_df = pd.concat([fold_test_mal, fixed_benign_pool], ignore_index=True)

        y_tr = (fold_train_df['label'].astype(str).str.lower().str.contains('malicious')).astype(int).values
        y_te = (fold_test_df['label'].astype(str).str.lower().str.contains('malicious')).astype(int).values

        # Fresh OrdinalEncoder fit CHỈ trên fold_train_df (zero vocabulary leakage)
        fold_oe = OrdinalEncoder(handle_unknown='use_encoded_value', unknown_value=-1)
        tr_cat = pd.DataFrame(index=fold_train_df.index)
        for c in CATEGORICAL_FEATURES:
            tr_cat[c] = fold_train_df[c].replace('-', 'UNKNOWN').replace('(empty)', 'UNKNOWN').astype(str)
        fold_oe.fit(tr_cat[CATEGORICAL_FEATURES])

        X_tr = build_feature_matrix(fold_train_df, fold_oe)
        X_te = build_feature_matrix(fold_test_df, fold_oe)

        clf_fold = lgb.LGBMClassifier(
            n_estimators=100, max_depth=6, learning_rate=0.1,
            random_state=42, n_jobs=-1, verbose=-1
        )
        clf_fold.fit(X_tr, y_tr)

        y_pred = clf_fold.predict(X_te)
        y_prob = clf_fold.predict_proba(X_te)[:, 1]

        row = compute_metrics_row(
            f"LOSO_{target_name}", target_name,
            len(fold_train_df), len(fold_test_mal), len(fixed_benign_pool),
            y_te, y_pred, y_prob
        )
        loso_results.append(row)

        if target_name == "Torii":
            strict_torii_model = clf_fold
            strict_torii_oe = fold_oe

        mb_str = f"{len(fold_test_mal):,}/{len(fixed_benign_pool)//1000}k"
        print(
            f"{target_name:<16} | {len(fold_train_df):>10,} | {mb_str:>13} | "
            f"{row['Accuracy']*100:>6.2f}% | {row['Precision']*100:>6.2f}% | {row['Recall']*100:>6.2f}% | "
            f"{row['F1_Score']*100:>6.2f}% | {row['ROC_AUC']:>8.4f} | {row['PR_AUC']:>8.4f}"
        )

    print("=" * 112)

    # Đối chứng trực tiếp trên 6,495 luồng Torii gốc (Capture 20-1 & 21-1: 30 malicious + 6,465 benign)
    X_torii_dep = build_feature_matrix(df_torii_raw, deployed_oe)
    dep_pred = deployed_model.predict(X_torii_dep)
    dep_prob = deployed_model.predict_proba(X_torii_dep)[:, 1]
    row_dep = compute_metrics_row(
        "Deployed_Bundle_on_Torii_Raw",
        "Deployed Bundle on Torii Raw (OOD Overlap Limitation: 28/30 Torii in train_set)",
        4557036, int(np.sum(y_torii_raw == 1)), int(np.sum(y_torii_raw == 0)),
        y_torii_raw, dep_pred, dep_prob
    )
    loso_results.append(row_dep)

    X_torii_strict = build_feature_matrix(df_torii_raw, strict_torii_oe)
    strict_pred = strict_torii_model.predict(X_torii_strict)
    strict_prob = strict_torii_model.predict_proba(X_torii_strict)[:, 1]
    row_strict = compute_metrics_row(
        "Strict_OOD_on_Torii_Raw",
        "Strict OOD Model on Torii Raw (Zero Torii in Train)",
        row["Train_Samples"], int(np.sum(y_torii_raw == 1)), int(np.sum(y_torii_raw == 0)),
        y_torii_raw, strict_pred, strict_prob
    )
    loso_results.append(row_strict)

    print("\n[+] ĐỐI CHỨNG TRÊN TOÀN BỘ 6,495 LUỒNG TORII THÔ (Capture-20-1 & 21-1):")
    print(f"    - Deployed Bundle (Overlap 28/30): Recall={row_dep['TP']}/30 ({row_dep['Recall']*100:.2f}%), F1={row_dep['F1_Score']*100:.2f}%, ROC={row_dep['ROC_AUC']:.4f}, PR-AUC={row_dep['PR_AUC']:.4f}")
    print(f"    - Strict OOD Model (Zero Torii)  : Recall={row_strict['TP']}/30 ({row_strict['Recall']*100:.2f}%), F1={row_strict['F1_Score']*100:.2f}%, ROC={row_strict['ROC_AUC']:.4f}, PR-AUC={row_strict['PR_AUC']:.4f}")

    # Lưu CSV
    res_df = pd.DataFrame(loso_results)
    res_df.to_csv(OUTPUT_CSV, index=False)
    print(f"[+] Đã lưu ood_evaluation_results.csv vào: {OUTPUT_CSV}")

    # Vẽ fig23: Heatmap LOSO Performance Matrix (bao gồm F1@0.5 & PR-AUC)
    plt.style.use('default')
    fig, ax = plt.subplots(figsize=(9.5, 4.8), dpi=300)
    plot_matrix_df = pd.DataFrame([
        {
            "Scenario": r["Held_Out_Family"],
            "Accuracy": r["Accuracy"],
            "Precision": r["Precision"],
            "Recall@0.5": r["Recall"],
            "F1@0.5": r["F1_Score"],
            "ROC-AUC": r["ROC_AUC"],
            "PR-AUC": r["PR_AUC"],
        }
        for r in loso_results if r["Scenario"].startswith("LOSO_")
    ]).set_index("Scenario")

    sns.heatmap(plot_matrix_df, annot=True, fmt=".4f", cmap="YlGnBu", cbar=True, ax=ax, linewidths=0.5, vmin=0.0, vmax=1.0)
    ax.set_title("MA TRẬN 4-SCENARIO LOSO (CLEAN HOLD-OUT BENIGN POOL FROM TEST_SET)\n(Báo cáo trung thực cả F1@0.5 và PR-AUC; chỉ ra độ trôi phân phối khi gặp Zero-Day)", fontsize=10.5, fontweight='bold', pad=12)
    plt.tight_layout()
    os.makedirs(ASSETS_DIR, exist_ok=True)
    plt.savefig(OUTPUT_LOSO_FIG, dpi=300, facecolor='white', bbox_inches='tight')
    plt.close()
    print(f"[+] Đã xuất biểu đồ LOSO Matrix vào: {OUTPUT_LOSO_FIG}")

    # Vẽ figure_ood_pr_roc_curve.png (Đối sánh Deployed Bundle vs Strict OOD Model)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 5.5), dpi=300)
    fig.patch.set_facecolor('white')

    fpr_dep, tpr_dep, _ = roc_curve(y_torii_raw, dep_prob)
    fpr_str, tpr_str, _ = roc_curve(y_torii_raw, strict_prob)
    prec_dep, rec_dep, _ = precision_recall_curve(y_torii_raw, dep_prob)
    prec_str, rec_str, _ = precision_recall_curve(y_torii_raw, strict_prob)

    ax1.plot(fpr_dep, tpr_dep, color='#2563eb', lw=2.3, label=f"Deployed Bundle Overlap ({row_dep['TP']}/30, AUC={row_dep['ROC_AUC']:.4f})")
    ax1.plot(fpr_str, tpr_str, color='#dc2626', lw=2.3, linestyle='--', label=f"Strict OOD Zero-Torii ({row_strict['TP']}/30, AUC={row_strict['ROC_AUC']:.4f})")
    ax1.plot([0, 1], [0, 1], color='#94a3b8', linestyle=':', lw=1.2, label='Random (0.5000)')
    ax1.set_xlabel('False Positive Rate (FPR)', fontsize=10.5, fontweight='bold')
    ax1.set_ylabel('True Positive Rate (Recall)', fontsize=10.5, fontweight='bold')
    ax1.set_title('(A) ROC Curve trên 6,495 luồng Torii thô', fontsize=11.5, fontweight='bold')
    ax1.legend(loc='lower right', fontsize=8.8)
    ax1.grid(True, linestyle='--', alpha=0.35)

    no_skill = float(np.sum(y_torii_raw == 1)) / len(y_torii_raw)
    ax2.axhline(no_skill, color='#94a3b8', linestyle=':', lw=1.2, label=f'Baseline Torii Rate ({no_skill*100:.2f}%)')
    ax2.plot(rec_dep, prec_dep, color='#2563eb', lw=2.3, label=f"Deployed Bundle Overlap (PR-AUC={row_dep['PR_AUC']:.4f})")
    ax2.plot(rec_str, prec_str, color='#dc2626', lw=2.3, linestyle='--', label=f"Strict OOD Zero-Torii (PR-AUC={row_strict['PR_AUC']:.4f})")
    ax2.set_xlabel('Recall (Tỷ lệ phát hiện Torii)', fontsize=10.5, fontweight='bold')
    ax2.set_ylabel('Precision (Độ chuẩn xác)', fontsize=10.5, fontweight='bold')
    ax2.set_title('(B) Precision-Recall Curve: Bộc lộ suy giảm PR-AUC ngoài miền', fontsize=11.5, fontweight='bold')
    ax2.legend(loc='upper right', fontsize=8.8)
    ax2.grid(True, linestyle='--', alpha=0.35)

    plt.suptitle('ĐỐI SÁNH NGOÀI MIỀN TORII BOTNET: DEPLOYED BUNDLE VS STRICT OOD MODEL', fontsize=12.5, fontweight='bold', y=0.99)
    plt.tight_layout()
    plt.savefig(OUTPUT_ROC_PR_FIG, dpi=300, facecolor='white', bbox_inches='tight')
    os.makedirs(SLIDE_ASSETS_DIR, exist_ok=True)
    plt.savefig(SLIDE_OOD_FIG, dpi=300, facecolor='white', bbox_inches='tight')
    plt.close()
    print(f"[+] Đã xuất biểu đồ đối sánh OOD ROC/PR vào: {OUTPUT_ROC_PR_FIG} & {SLIDE_OOD_FIG}")


if __name__ == "__main__":
    run_ood_evaluation()
