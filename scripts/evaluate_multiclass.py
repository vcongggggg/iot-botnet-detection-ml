# -*- coding: utf-8 -*-
"""
Multiclass & Per-Family Evaluation Script for IoT Botnet NIDS Project (Plan V2.1 Final)
Học phần: Kiểm thử Xâm nhập (Penetration Testing) - ĐH Bách Khoa, ĐH Đà Nẵng

Quy chuẩn Khoa học:
1. Đánh giá Deployed Binary Model theo từng họ/kịch bản:
   - Loại bỏ công thức giả định Precision=1.0 / F1=1.0.
   - Báo cáo chuẩn xác và trung thực các chỉ số đơn lớp: Recall (Detection Rate) cho các lớp độc hại, Specificity (TNR) cho lớp Benign, và Support (số mẫu thật).
2. Đánh giá Multiclass Model (6 lớp hành vi):
   - Nạp trực tiếp từ iot_nids_multiclass_bundle.joblib đã huấn luyện chuẩn.
   - Đo lường đầy đủ: Precision, Recall, F1-Score, Support cho từng lớp và Macro/Weighted Average.
   - Vẽ Ma trận nhầm lẫn chuẩn (Normalized Confusion Matrix) tại report_assets/figure_multiclass_confusion_matrix.png.
3. Xuất toàn bộ kết quả vào multiclass_evaluation_results.csv.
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
from sklearn.metrics import classification_report, confusion_matrix, precision_recall_fscore_support
from sklearn.preprocessing import OrdinalEncoder

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)
BINARY_BUNDLE_PATH = os.path.join(BASE_DIR, "iot_nids_bundle.joblib")
MULTI_BUNDLE_PATH = os.path.join(BASE_DIR, "iot_nids_multiclass_bundle.joblib")
TEST_SET_PATH = os.path.join(BASE_DIR, "test_set.csv")
OUTPUT_CSV = os.path.join(BASE_DIR, "multiclass_evaluation_results.csv")
ASSETS_DIR = os.path.join(BASE_DIR, "report_assets")
OUTPUT_CM_FIG = os.path.join(ASSETS_DIR, "figure_multiclass_confusion_matrix.png")

NUMERIC_FEATURES = [
    'id.orig_p', 'id.resp_p', 'duration', 'orig_bytes', 'resp_bytes',
    'orig_pkts', 'orig_ip_bytes', 'resp_pkts', 'resp_ip_bytes'
]
CATEGORICAL_FEATURES = ['proto', 'conn_state', 'history']
ALL_FEATURES = NUMERIC_FEATURES + CATEGORICAL_FEATURES
MULTICLASS_LABELS = ['Benign', 'PortScan', 'DDoS', 'C&C (Generic)', 'Attack/BruteForce', 'Torii (C&C)']


def vectorize_attack_classes(df: pd.DataFrame) -> pd.Series:
    """Phân nhóm 6 lớp hành vi mạng chuẩn xác từ label, detailed-label và scenario_tag."""
    lbl = df['label'].astype(str).str.lower()
    det = df['detailed-label'].astype(str) if 'detailed-label' in df.columns else pd.Series('', index=df.index)
    tag = df['scenario_tag'].astype(str) if 'scenario_tag' in df.columns else pd.Series('', index=df.index)

    is_benign = lbl.str.contains('benign') | (det == '-')
    is_torii = (~is_benign) & (tag.str.contains('Torii', case=False) | det.str.contains('Torii', case=False))
    is_cnc = (~is_benign) & (~is_torii) & (det.str.contains('C&C', case=False) | tag.str.contains('C&C', case=False))
    is_ddos = (~is_benign) & (~is_torii) & (~is_cnc) & det.str.contains('DDoS', case=False)
    is_portscan = (~is_benign) & (~is_torii) & (~is_cnc) & (~is_ddos) & det.str.contains('PortScan', case=False)
    is_attack = (~is_benign) & (~is_torii) & (~is_cnc) & (~is_ddos) & (~is_portscan) & det.str.contains('Attack', case=False)

    conditions = [is_benign, is_torii, is_cnc, is_ddos, is_portscan, is_attack]
    choices = ['Benign', 'Torii (C&C)', 'C&C (Generic)', 'DDoS', 'PortScan', 'Attack/BruteForce']
    return pd.Series(np.select(conditions, choices, default='Other_Malicious'), index=df.index)


def run_multiclass_evaluation():
    print("=" * 84)
    print("  MỤC 1: ĐÁNH GIÁ PER-FAMILY RECALL & MULTICLASS LIGHTGBM (6 LỚP)")
    print("=" * 84)

    assert os.path.exists(BINARY_BUNDLE_PATH), f"Không tìm thấy binary bundle: {BINARY_BUNDLE_PATH}"
    assert os.path.exists(MULTI_BUNDLE_PATH), f"Không tìm thấy multiclass bundle: {MULTI_BUNDLE_PATH}"

    bin_bundle = joblib.load(BINARY_BUNDLE_PATH)
    bin_model = bin_bundle["model"]
    ordinal_encoder = bin_bundle["ordinal_encoder"]

    multi_bundle = joblib.load(MULTI_BUNDLE_PATH)
    multi_model = multi_bundle["model"]
    target_encoder = multi_bundle["target_encoder"]

    print(f"[*] Nạp tập kiểm thử từ: {TEST_SET_PATH}...")
    t0 = time.time()
    test_df = pd.read_csv(TEST_SET_PATH, low_memory=False)
    print(f"[+] Đã nạp {len(test_df):,} luồng kiểm thử trong {time.time() - t0:.2f}s.")

    test_df['attack_class'] = vectorize_attack_classes(test_df)

    # Tiền xử lý test features
    num_raw = np.zeros((len(test_df), len(NUMERIC_FEATURES)), dtype=np.float32)
    for i, col in enumerate(NUMERIC_FEATURES):
        if col in test_df.columns:
            s = test_df[col].replace('-', 0).replace('(empty)', 0)
            num_raw[:, i] = pd.to_numeric(s, errors='coerce').fillna(0.0).values.astype(np.float32)

    cat_df = pd.DataFrame(index=test_df.index)
    for col in CATEGORICAL_FEATURES:
        cat_df[col] = test_df[col].replace('-', 'UNKNOWN').replace('(empty)', 'UNKNOWN').astype(str)

    cat_enc = ordinal_encoder.transform(cat_df[CATEGORICAL_FEATURES]).astype(np.float32)
    X_test_tree = np.hstack([num_raw, cat_enc]).astype(np.float32)

    # =========================================================================
    # PHẦN 1: ĐÁNH GIÁ DEPLOYED BINARY MODEL THEO TỪNG HỌ / HÀNH VI
    # =========================================================================
    print("\n[BƯỚC 1/2] ĐÁNH GIÁ RECALL / TNR CỦA DEPLOYED BINARY MODEL THEO TỪNG HỌ MÃ ĐỘC:")
    y_bin_pred = bin_model.predict(X_test_tree)
    test_df['pred_binary'] = y_bin_pred

    results_rows = []

    print("-" * 80)
    print(f"{'HỌ MÃ ĐỘC / HÀNH VI':<25} | {'SỐ MẪU':<10} | {'ĐOÁN ĐÚNG':<10} | {'TỶ LỆ (RECALL / TNR)':<25}")
    print("-" * 80)

    for cls_name in MULTICLASS_LABELS:
        sub = test_df[test_df['attack_class'] == cls_name]
        total = len(sub)
        if total == 0:
            continue
        if cls_name == 'Benign':
            correct = int(np.sum(sub['pred_binary'] == 0))
            metric_type = "Specificity (TNR)"
        else:
            correct = int(np.sum(sub['pred_binary'] == 1))
            metric_type = "Recall (Detection Rate)"
        rate = (correct / total) * 100.0 if total > 0 else 0.0

        results_rows.append({
            "Evaluation_Section": "Binary_Model_Per_Family",
            "Class_or_Scenario": cls_name,
            "Total_Samples": total,
            "Correct_Predictions": correct,
            "Metric_Type": metric_type,
            "Rate_Percent": rate,
            "Precision": None,
            "Recall": correct / total if total > 0 else 0.0,
            "F1_Score": None
        })
        print(f"{cls_name:<25} | {total:>10,} | {correct:>10,} | {rate:>7.2f}% ({metric_type})")

    print("-" * 80)

    # Đánh giá theo từng kịch bản (Scenario Tag)
    print("\n[+] ĐÁNH GIÁ THEO KỊCH BẢN THỰC THI (SCENARIO TAG):")
    for tag_name, grp in test_df.groupby('scenario_tag'):
        is_mal = grp['label'].astype(str).str.lower().str.contains('malicious')
        total_mal = int(np.sum(is_mal))
        if total_mal > 0:
            correct_mal = int(np.sum(is_mal & (grp['pred_binary'] == 1)))
            r_mal = correct_mal / total_mal * 100.0
            print(f"  - {tag_name:<22}: Phát hiện {correct_mal:>8,} / {total_mal:>8,} ({r_mal:>6.2f}%)")
            results_rows.append({
                "Evaluation_Section": "Binary_Model_Per_Scenario",
                "Class_or_Scenario": tag_name,
                "Total_Samples": total_mal,
                "Correct_Predictions": correct_mal,
                "Metric_Type": "Recall (Detection Rate)",
                "Rate_Percent": r_mal,
                "Precision": None,
                "Recall": correct_mal / total_mal,
                "F1_Score": None
            })
        else:
            correct_ben = int(np.sum(grp['pred_binary'] == 0))
            r_ben = correct_ben / len(grp) * 100.0
            print(f"  - {tag_name:<22}: Nhận diện sạch {correct_ben:>8,} / {len(grp):>8,} ({r_ben:>6.2f}%)")
            results_rows.append({
                "Evaluation_Section": "Binary_Model_Per_Scenario",
                "Class_or_Scenario": tag_name,
                "Total_Samples": len(grp),
                "Correct_Predictions": correct_ben,
                "Metric_Type": "Specificity (TNR)",
                "Rate_Percent": r_ben,
                "Precision": None,
                "Recall": None,
                "F1_Score": None
            })

    # =========================================================================
    # PHẦN 2: ĐÁNH GIÁ MULTICLASS MODEL (6 LỚP HÀNH VI)
    # =========================================================================
    print("\n[BƯỚC 2/2] ĐÁNH GIÁ MÔ HÌNH PHÂN LOẠI ĐA LỚP MULTICLASS LIGHTGBM (6 LỚP):")
    y_test_multi_true = target_encoder.transform(test_df['attack_class'])
    y_test_multi_pred = multi_model.predict(X_test_tree)

    class_names = list(target_encoder.classes_)
    prec, rec, f1, sup = precision_recall_fscore_support(y_test_multi_true, y_test_multi_pred, labels=range(len(class_names)), zero_division=0)

    print("-" * 80)
    print(f"{'LỚP HÀNH VI':<25} | {'PRECISION':<12} | {'RECALL':<12} | {'F1-SCORE':<12} | {'SUPPORT':<12}")
    print("-" * 80)

    for i, cname in enumerate(class_names):
        print(f"{cname:<25} | {prec[i]*100:>10.2f}% | {rec[i]*100:>10.2f}% | {f1[i]*100:>10.2f}% | {sup[i]:>10,}")
        results_rows.append({
            "Evaluation_Section": "Multiclass_Classifier_6_Classes",
            "Class_or_Scenario": cname,
            "Total_Samples": int(sup[i]),
            "Correct_Predictions": int(np.sum((y_test_multi_true == i) & (y_test_multi_pred == i))),
            "Metric_Type": "Multiclass Class Metrics",
            "Rate_Percent": rec[i] * 100.0,
            "Precision": prec[i],
            "Recall": rec[i],
            "F1_Score": f1[i]
        })

    print("-" * 80)

    # Lưu CSV
    out_df = pd.DataFrame(results_rows)
    out_df.to_csv(OUTPUT_CSV, index=False)
    print(f"[+] Đã lưu multiclass_evaluation_results.csv vào: {OUTPUT_CSV}")

    # Vẽ Normalized Confusion Matrix
    cm = confusion_matrix(y_test_multi_true, y_test_multi_pred, normalize='true')
    plt.style.use('seaborn-v0_8-whitegrid' if 'seaborn-v0_8-whitegrid' in plt.style.available else 'default')
    fig, ax = plt.subplots(figsize=(8.5, 7), dpi=300)

    sns.heatmap(cm, annot=True, fmt='.3f', cmap='Blues',
                xticklabels=class_names, yticklabels=class_names, ax=ax, cbar=True)

    ax.set_title('MA TRẬN NHẦM LẪN CHUẨN HÓA MÔ HÌNH ĐA LỚP MULTICLASS LIGHTGBM (6 LỚP)', fontsize=11, fontweight='bold', pad=12)
    ax.set_xlabel('Nhãn Dự đoán (Predicted Label)', fontsize=10.5, fontweight='bold')
    ax.set_ylabel('Nhãn Thực tế (True Label)', fontsize=10.5, fontweight='bold')
    plt.xticks(rotation=25, ha='right', fontsize=9.5)
    plt.yticks(rotation=0, fontsize=9.5)
    plt.tight_layout()

    os.makedirs(ASSETS_DIR, exist_ok=True)
    plt.savefig(OUTPUT_CM_FIG, dpi=300, bbox_inches='tight')
    plt.close()
    print(f"[+] Đã xuất ma trận nhầm lẫn đa lớp vào: {OUTPUT_CM_FIG}")


if __name__ == "__main__":
    run_multiclass_evaluation()
