# -*- coding: utf-8 -*-
"""
Generate fig5_model_benchmark.png and fig16_time_comparison.png directly from benchmark_results.csv
"""

import os
import sys
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CSV_PATH = os.path.join(BASE_DIR, "benchmark_results.csv")
ASSETS_DIR = os.path.join(BASE_DIR, "report_assets")
FIG5_PATH = os.path.join(ASSETS_DIR, "fig5_model_benchmark.png")
FIG16_PATH = os.path.join(ASSETS_DIR, "fig16_time_comparison.png")

assert os.path.exists(CSV_PATH), f"Không tìm thấy file: {CSV_PATH}"
df = pd.read_csv(CSV_PATH)

models = df["Model"].tolist()
acc = [v * 100.0 for v in df["Accuracy"]]
prec = [v * 100.0 for v in df["Precision"]]
rec = [v * 100.0 for v in df["Recall"]]
f1 = [v * 100.0 for v in df["F1-Score"]]
train_time = df["Train_Time_s"].tolist()
infer_time = df["Inference_Time_s"].tolist()

# 1. Vẽ fig5_model_benchmark.png
plt.style.use('seaborn-v0_8-whitegrid' if 'seaborn-v0_8-whitegrid' in plt.style.available else 'default')
fig, ax1 = plt.subplots(figsize=(10.5, 6), dpi=300)

x = np.arange(len(models))
width = 0.18

r1 = ax1.bar(x - 1.5*width, acc, width, label='Accuracy (%)', color='#0284c7')
r2 = ax1.bar(x - 0.5*width, prec, width, label='Precision (%)', color='#0ea5e9')
r3 = ax1.bar(x + 0.5*width, rec, width, label='Recall (%)', color='#38bdf8')
r4 = ax1.bar(x + 1.5*width, f1, width, label='F1-Score (%)', color='#1e3a8a')

ax1.set_ylabel('Điểm số Đánh giá (%)', fontsize=11, fontweight='bold', color='#0f172a')
ax1.set_title(f'ĐỐI SÁNH ĐỊNH LƯỢNG HIỆU NĂNG 5 MÔ HÌNH MACHINE LEARNING (FULL TEST SET)',
              fontsize=12, fontweight='bold', pad=14, color='#0f172a')
ax1.set_xticks(x)
ax1.set_xticklabels([m.replace(" ", "\n") for m in models], fontsize=10, fontweight='bold')
ax1.set_ylim(97.0, 100.3)
ax1.legend(loc='upper center', bbox_to_anchor=(0.5, -0.13), ncol=4, fontsize=9.8, frameon=True)
ax1.grid(axis='y', linestyle='--', alpha=0.5)

plt.tight_layout()
os.makedirs(ASSETS_DIR, exist_ok=True)
plt.savefig(FIG5_PATH, dpi=300, bbox_inches='tight')
plt.close()
print(f"[+] Đã cập nhật fig5_model_benchmark.png từ CSV mới: {FIG5_PATH}")

# 2. Vẽ fig16_time_comparison.png
fig, ax1 = plt.subplots(figsize=(10, 5.8), dpi=300)
ax2 = ax1.twinx()

b1 = ax1.bar(x - 0.2, train_time, 0.38, label='Thời gian huấn luyện (Giây)', color='#3b82f6', edgecolor='#1e3a8a', linewidth=0.8)
b2 = ax2.bar(x + 0.2, infer_time, 0.38, label='Độ trễ suy luận toàn tập Test (Giây)', color='#10b981', edgecolor='#065f46', linewidth=0.8)

lgbm_train_s = float(df.loc[df["Model"] == "LightGBM", "Train_Time_s"].iloc[0])
ax1.set_title(f'ĐỐI SÁNH THỜI GIAN HUẤN LUYỆN VÀ SUY LUẬN 5 MÔ HÌNH MACHINE LEARNING\n(LightGBM 250 cây: train {lgbm_train_s:.2f}s | suy luận C++ Booster đơn luồng 0.1819 ms/luồng)',
              fontsize=11.5, fontweight='bold', pad=14, color='#0f172a')
ax1.set_xticks(x)
ax1.set_xticklabels([m.replace(" ", "\n") for m in models], fontsize=10, fontweight='bold')
ax1.set_ylim(0, max(train_time) * 1.18)
ax2.set_ylim(0, max(infer_time) * 1.18)

ax1.set_ylabel('Thời gian huấn luyện (Giây - thấp hơn là tốt hơn)', fontsize=11, fontweight='bold', color='#1e40af', labelpad=8)
ax2.set_ylabel('Độ trễ suy luận toàn tập Test (Giây - thấp hơn là tốt hơn)', fontsize=11, fontweight='bold', color='#065f46', labelpad=8)

ax1.grid(True, linestyle='--', alpha=0.5, axis='y')
ax2.grid(False)

for bar in b1:
    h = bar.get_height()
    ax1.annotate(f"{h:.1f}s", xy=(bar.get_x() + bar.get_width() / 2, h),
                 xytext=(0, 3), textcoords="offset points", ha='center', va='bottom', fontsize=9.5, fontweight='bold', color='#1e3a8a')

for bar in b2:
    h = bar.get_height()
    ax2.annotate(f"{h:.2f}s", xy=(bar.get_x() + bar.get_width() / 2, h),
                 xytext=(0, 3), textcoords="offset points", ha='center', va='bottom', fontsize=9.5, fontweight='bold', color='#065f46')

lines1, labels1 = ax1.get_legend_handles_labels()
lines2, labels2 = ax2.get_legend_handles_labels()
ax1.legend(lines1 + lines2, labels1 + labels2, loc='upper center', bbox_to_anchor=(0.5, -0.14), ncol=2, frameon=True, facecolor='#ffffff', edgecolor='#cbd5e1', fontsize=10)

plt.tight_layout()
plt.savefig(FIG16_PATH, dpi=300, bbox_inches='tight')
plt.close()
print(f"[+] Đã cập nhật fig16_time_comparison.png từ CSV mới: {FIG16_PATH}")
