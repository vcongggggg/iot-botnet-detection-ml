# -*- coding: utf-8 -*-
"""
SHAP Feature Contribution Script using LightGBM Native TreeSHAP (pred_contrib=True)
Học phần: Kiểm thử Xâm nhập (Penetration Testing) - ĐH Bách Khoa, ĐH Đà Nẵng
Xuất biểu đồ giải thích mô hình: report_assets/fig24_shap_summary.png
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

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)
BUNDLE_PATH = os.path.join(BASE_DIR, "iot_nids_bundle.joblib")
TEST_SET_PATH = os.path.join(BASE_DIR, "test_set.csv")
ASSETS_DIR = os.path.join(BASE_DIR, "report_assets")
OUTPUT_FIG = os.path.join(ASSETS_DIR, "fig24_shap_summary.png")

NUMERIC_FEATURES = [
    'id.orig_p', 'id.resp_p', 'duration', 'orig_bytes', 'resp_bytes',
    'orig_pkts', 'orig_ip_bytes', 'resp_pkts', 'resp_ip_bytes'
]
CATEGORICAL_FEATURES = ['proto', 'conn_state', 'history']
ALL_FEATURES = NUMERIC_FEATURES + CATEGORICAL_FEATURES


def run_shap_analysis(sample_size: int = 10000):
    print("=" * 84)
    print("  MỤC 4: GIẢI THÍCH MÔ HÌNH VỚI SHAP VALUES (TREESHAP VIA pred_contrib=True)")
    print("=" * 84)

    assert os.path.exists(BUNDLE_PATH), f"Không tìm thấy bundle: {BUNDLE_PATH}"
    bundle = joblib.load(BUNDLE_PATH)
    model = bundle["model"]
    ordinal_encoder = bundle["ordinal_encoder"]
    features = bundle["features"]

    print(f"[*] Nạp mẫu {sample_size:,} luồng kiểm thử từ test_set.csv...")
    test_df = pd.read_csv(TEST_SET_PATH, nrows=sample_size, low_memory=False)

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

    # Tính SHAP values bằng C++ booster.predict(..., pred_contrib=True)
    booster = model.booster_
    print("[*] Đang tính toán TreeSHAP contributions...")
    contribs = booster.predict(X_sample, pred_contrib=True)
    # Cột cuối cùng của contribs là bias term (expected value)
    shap_values = contribs[:, :-1]

    # Tính Mean Absolute SHAP cho từng đặc trưng
    mean_abs_shap = np.mean(np.abs(shap_values), axis=0)
    sorted_idx = np.argsort(mean_abs_shap)[::-1]

    sorted_features = [features[i] for i in sorted_idx]
    sorted_shap = mean_abs_shap[sorted_idx]

    print("\n[+] Xếp hạng đặc trưng theo Mean Absolute SHAP Value:")
    for f, s in zip(sorted_features, sorted_shap):
        print(f"    - {f:<18}: {s:.6f}")

    # Vẽ biểu đồ Bar SHAP Summary 300 DPI
    plt.style.use('seaborn-v0_8-whitegrid' if 'seaborn-v0_8-whitegrid' in plt.style.available else 'default')
    fig, ax = plt.subplots(figsize=(9, 6), dpi=300)

    y_pos = np.arange(len(sorted_features))
    colors = plt.cm.Blues(np.linspace(0.4, 0.9, len(sorted_features)))[::-1]

    bars = ax.barh(y_pos, sorted_shap[::-1], align='center', color=colors, edgecolor='none', height=0.65)
    ax.set_yticks(y_pos)
    ax.set_yticklabels(sorted_features[::-1], fontsize=10, fontweight='bold')
    ax.set_xlabel('Mean Absolute SHAP Value (|SHAP| - Mức độ ảnh hưởng trung bình đến log-odds)', fontsize=10.5, fontweight='bold')
    ax.set_title(f'GIẢI THÍCH ĐẶC TRƯNG MÔ HÌNH VỚI NATIVE TREESHAP (10.000 MẪU KIỂM THỬ)', fontsize=11.5, fontweight='bold')

    for bar in bars:
        width = bar.get_width()
        ax.annotate(f'{width:.4f}',
                    xy=(width, bar.get_y() + bar.get_height() / 2),
                    xytext=(5, 0), textcoords="offset points",
                    ha='left', va='center', fontsize=8.5, fontweight='bold', color='#1e3a8a')

    plt.tight_layout()
    os.makedirs(ASSETS_DIR, exist_ok=True)
    plt.savefig(OUTPUT_FIG, dpi=300, bbox_inches='tight')
    plt.close()
    print(f"[+] Đã xuất biểu đồ SHAP Summary vào: {OUTPUT_FIG}")


if __name__ == "__main__":
    run_shap_analysis()
