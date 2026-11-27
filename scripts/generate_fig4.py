# -*- coding: utf-8 -*-
"""
Generate fig4_feature_importance.png directly from the canonical iot_nids_bundle.joblib
"""

import os
import sys
import joblib
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

BUNDLE_PATH = os.path.join(BASE_DIR, "iot_nids_bundle.joblib")
OUT_PATH = os.path.join(BASE_DIR, "report_assets", "fig4_feature_importance.png")

bundle = joblib.load(BUNDLE_PATH)
model = bundle["model"]
features = bundle["features"]
importances = model.feature_importances_

sorted_idx = np.argsort(importances)
sorted_features = [features[i] for i in sorted_idx]
sorted_importances = importances[sorted_idx]

plt.style.use('seaborn-v0_8-whitegrid' if 'seaborn-v0_8-whitegrid' in plt.style.available else 'default')
fig, ax = plt.subplots(figsize=(8.5, 6), dpi=300)

colors = plt.cm.Blues(np.linspace(0.4, 0.9, len(sorted_features)))
bars = ax.barh(np.arange(len(sorted_features)), sorted_importances, color=colors, edgecolor='none', height=0.65)

ax.set_yticks(np.arange(len(sorted_features)))
ax.set_yticklabels(sorted_features, fontsize=10, fontweight='bold')
ax.set_xlabel('Số lần đặc trưng được chọn để phân nhánh (Split Count)', fontsize=10.5, fontweight='bold')
ax.set_title('TẦM QUAN TRỌNG ĐẶC TRƯNG MÔ HÌNH LIGHTGBM (CANONICAL BUNDLE)', fontsize=11.5, fontweight='bold', pad=12)

for bar in bars:
    w = bar.get_width()
    ax.annotate(f'{int(w)}',
                xy=(w, bar.get_y() + bar.get_height() / 2),
                xytext=(5, 0), textcoords="offset points",
                ha='left', va='center', fontsize=9, fontweight='bold', color='#1e3a8a')

ax.set_xlim(0, max(sorted_importances) * 1.1)
plt.tight_layout()
os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
plt.savefig(OUT_PATH, dpi=300, bbox_inches='tight')
plt.close()
print(f"[+] Đã cập nhật fig4_feature_importance.png từ bundle mới: {OUT_PATH}")
