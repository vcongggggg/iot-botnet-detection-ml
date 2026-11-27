# -*- coding: utf-8 -*-
"""
SHAP Feature Contribution Script using LightGBM Native TreeSHAP (pred_contrib=True)
Lấy mẫu phân tầng ngẫu nhiên 10,000 luồng từ toàn bộ test_set.csv (không lấy nrows đầu file)
và xuất cả biểu đồ fig24_shap_summary.png lẫn tệp shap_feature_importance.csv.
"""

import os
import sys
import joblib
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from sklearn.model_selection import train_test_split

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)
BUNDLE_PATH = os.path.join(BASE_DIR, "iot_nids_bundle.joblib")
TEST_SET_PATH = os.path.join(BASE_DIR, "test_set.csv")
ASSETS_DIR = os.path.join(BASE_DIR, "report_assets")
OUTPUT_FIG = os.path.join(ASSETS_DIR, "fig24_shap_summary.png")
OUTPUT_CSV = os.path.join(BASE_DIR, "shap_feature_importance.csv")

NUMERIC_FEATURES = [
    'id.orig_p', 'id.resp_p', 'duration', 'orig_bytes', 'resp_bytes',
    'orig_pkts', 'orig_ip_bytes', 'resp_pkts', 'resp_ip_bytes'
]
CATEGORICAL_FEATURES = ['proto', 'conn_state', 'history']
ALL_FEATURES = NUMERIC_FEATURES + CATEGORICAL_FEATURES


def run_shap_analysis(sample_size: int = 10000):
    print("=" * 84)
    print("  MỤC 4: NATIVE TREESHAP (STRATIFIED 10,000 SAMPLE FROM FULL TEST_SET)")
    print("=" * 84)

    assert os.path.exists(BUNDLE_PATH), f"Không tìm thấy bundle: {BUNDLE_PATH}"
    bundle = joblib.load(BUNDLE_PATH)
    model = bundle["model"]
    ordinal_encoder = bundle["ordinal_encoder"]
    features = bundle["features"]

    usecols = ALL_FEATURES + ['label']
    print(f"[*] Nạp toàn bộ {TEST_SET_PATH} để lấy mẫu phân tầng {sample_size:,} dòng...")
    full_test_df = pd.read_csv(TEST_SET_PATH, usecols=usecols, low_memory=False)
    y_all = (full_test_df['label'].astype(str).str.lower().str.contains('malicious')).astype(int).values
    _, test_df = train_test_split(
        full_test_df, test_size=min(sample_size, len(full_test_df)),
        random_state=42, stratify=y_all
    )

    num_raw = np.zeros((len(test_df), len(NUMERIC_FEATURES)), dtype=np.float32)
    for i, col in enumerate(NUMERIC_FEATURES):
        if col in test_df.columns:
            s = test_df[col].replace('-', 0).replace('(empty)', 0)
            num_raw[:, i] = pd.to_numeric(s, errors='coerce').fillna(0.0).values.astype(np.float32)

    cat_df = pd.DataFrame(index=test_df.index)
    for col in CATEGORICAL_FEATURES:
        cat_df[col] = test_df[col].replace('-', 'UNKNOWN').replace('(empty)', 'UNKNOWN').astype(str)

    cat_enc = ordinal_encoder.transform(cat_df[CATEGORICAL_FEATURES]).astype(np.float32)
    X_sample = np.hstack([num_raw, cat_enc]).astype(np.float32)

    booster = model.booster_
    print("[*] Đang tính toán TreeSHAP contributions (pred_contrib=True)...")
    contribs = booster.predict(X_sample, pred_contrib=True)
    shap_values = contribs[:, :-1]

    mean_abs_shap = np.mean(np.abs(shap_values), axis=0)
    sorted_idx = np.argsort(mean_abs_shap)[::-1]

    sorted_features = [features[i] for i in sorted_idx]
    sorted_shap = mean_abs_shap[sorted_idx]

    shap_df = pd.DataFrame({
        "Feature": sorted_features,
        "Mean_Abs_SHAP": [float(v) for v in sorted_shap]
    })
    shap_df.to_csv(OUTPUT_CSV, index=False)
    print(f"[+] Đã lưu SHAP values vào: {OUTPUT_CSV}")

    print("\n[+] Xếp hạng đặc trưng theo Mean Absolute SHAP Value:")
    for f, s in zip(sorted_features, sorted_shap):
        print(f"    - {f:<18}: {s:.6f}")

    plt.style.use('default')
    fig, ax = plt.subplots(figsize=(9.5, 6), dpi=300)

    y_pos = np.arange(len(sorted_features))
    colors = plt.cm.Blues(np.linspace(0.4, 0.9, len(sorted_features)))[::-1]

    bars = ax.barh(y_pos, sorted_shap[::-1], align='center', color=colors, edgecolor='#0f172a', linewidth=0.5, height=0.65)
    ax.set_yticks(y_pos)
    ax.set_yticklabels(sorted_features[::-1], fontsize=10, fontweight='bold')
    ax.set_xlabel('Mean Absolute SHAP Value (|SHAP| - Mức độ ảnh hưởng trung bình đến log-odds)', fontsize=10.5, fontweight='bold')
    ax.set_title('GIẢI THÍCH ĐẶC TRƯNG MÔ HÌNH VỚI NATIVE TREESHAP (10.000 MẪU PHÂN TẦNG)', fontsize=11.5, fontweight='bold')
    ax.set_xlim(0, float(max(sorted_shap)) * 1.15)
    ax.grid(axis='x', linestyle='--', alpha=0.45)

    for bar in bars:
        width = bar.get_width()
        ax.annotate(
            f'{width:.4f}',
            xy=(width, bar.get_y() + bar.get_height() / 2),
            xytext=(5, 0), textcoords="offset points",
            ha='left', va='center', fontsize=8.5, fontweight='bold', color='#1e3a8a'
        )

    plt.tight_layout()
    os.makedirs(ASSETS_DIR, exist_ok=True)
    plt.savefig(OUTPUT_FIG, dpi=300, facecolor='white', bbox_inches='tight')
    plt.close()
    print(f"[+] Đã xuất biểu đồ SHAP Summary vào: {OUTPUT_FIG}")


if __name__ == "__main__":
    run_shap_analysis()
