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
from sklearn.metrics import confusion_matrix, precision_recall_fscore_support

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)
from nids_encoders import ALL_FEATURES, binary_label, extract_features
from train_pipeline import MULTICLASS_LABELS, vectorize_attack_classes

BINARY_BUNDLE_PATH = os.path.join(BASE_DIR, "iot_nids_bundle.joblib")
MULTI_BUNDLE_PATH = os.path.join(BASE_DIR, "iot_nids_multiclass_bundle.joblib")
TEST_SET_PATH = os.path.join(BASE_DIR, "test_set.csv")
OUTPUT_CSV = os.path.join(BASE_DIR, "multiclass_evaluation_results.csv")
ASSETS_DIR = os.path.join(BASE_DIR, "report_assets")
OUTPUT_CM_FIG = os.path.join(ASSETS_DIR, "figure_multiclass_confusion_matrix.png")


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

    use_cols = list(dict.fromkeys(ALL_FEATURES + ['label', 'detailed-label', 'scenario_tag']))
    print(f"[*] Nạp tập kiểm thử từ: {TEST_SET_PATH}...")
    t0 = time.time()
    test_df = pd.read_csv(TEST_SET_PATH, usecols=lambda c: c in set(use_cols), low_memory=False)
    print(f"[+] Đã nạp {len(test_df):,} luồng kiểm thử trong {time.time() - t0:.2f}s.")

    test_df['attack_class'] = vectorize_attack_classes(test_df, default='Other_Malicious', log_counts=True)
    default_cnt = int((test_df['attack_class'] == 'Other_Malicious').sum())
    if default_cnt > 0:
        print(f"[!] Loại {default_cnt:,} dòng rơi vào bucket Other_Malicious trước bước transform/đánh giá đa lớp.")
    X_test_tree = extract_features(test_df, ordinal_encoder)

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

    # Đánh giá theo từng kịch bản (Scenario Tag) - tách riêng Malicious Recall & Benign TNR
    print("\n[+] ĐÁNH GIÁ THEO KỊCH BẢN THỰC THI (SCENARIO TAG):")
    for tag_name, grp in test_df.groupby('scenario_tag'):
        is_mal = binary_label(grp['label']).values.astype(bool)
        is_ben = ~is_mal
        total_mal = int(np.sum(is_mal))
        total_ben = int(np.sum(is_ben))
        if total_mal > 0:
            correct_mal = int(np.sum(is_mal & (grp['pred_binary'].values == 1)))
            r_mal = correct_mal / total_mal * 100.0
            warn = " [CANH BAO: MAU NHO <100]" if total_mal < 100 else ""
            print(f"  - {tag_name:<22}: Malicious {correct_mal:>8,} / {total_mal:>8,} ({r_mal:>6.2f}%){warn}")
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
        if total_ben > 0:
            correct_ben = int(np.sum(is_ben & (grp['pred_binary'].values == 0)))
            r_ben = correct_ben / total_ben * 100.0
            warn = " [CANH BAO: MAU NHO <100]" if total_ben < 100 else ""
            sec_name = "Binary_Model_Per_Scenario" if total_mal == 0 else "Binary_Model_Per_Scenario_Benign"
            print(f"  - {tag_name:<22}: Benign TNR {correct_ben:>7,} / {total_ben:>8,} ({r_ben:>6.2f}%){warn}")
            results_rows.append({
                "Evaluation_Section": sec_name,
                "Class_or_Scenario": tag_name,
                "Total_Samples": total_ben,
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
    valid_mask = (test_df['attack_class'] != 'Other_Malicious').values
    y_test_multi_true = target_encoder.transform(test_df.loc[valid_mask, 'attack_class'])
    y_test_multi_pred = multi_model.predict(X_test_tree[valid_mask])

    class_names = list(target_encoder.classes_)
    prec, rec, f1, sup = precision_recall_fscore_support(y_test_multi_true, y_test_multi_pred, labels=range(len(class_names)), zero_division=0)

    print("-" * 80)
    print(f"{'LỚP HÀNH VI':<25} | {'PRECISION':<12} | {'RECALL':<12} | {'F1-SCORE':<12} | {'SUPPORT':<12}")
    print("-" * 80)

    for i, cname in enumerate(class_names):
        warn = " [CANH BAO: MAU NHO <100]" if sup[i] < 100 else ""
        print(f"{cname:<25} | {prec[i]*100:>10.2f}% | {rec[i]*100:>10.2f}% | {f1[i]*100:>10.2f}% | {sup[i]:>10,}{warn}")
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
