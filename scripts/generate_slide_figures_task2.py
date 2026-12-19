# -*- coding: utf-8 -*-
"""
Generate Publication & Slide Figures (300 DPI) for IoT NIDS Presentation (Option A Canonical Sync)
Xuất per_family_recall.png và ablation.png từ các CSV mới nhất (ood_results.png do evaluate_ood.py đồng bộ xuất).
"""

import os
import sys
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)
SLIDE_FIG_DIR = os.path.join(BASE_DIR, "figures_slide")
os.makedirs(SLIDE_FIG_DIR, exist_ok=True)


def plot_per_family_recall():
    csv_path = os.path.join(BASE_DIR, "multiclass_evaluation_results.csv")
    out_fig = os.path.join(SLIDE_FIG_DIR, "per_family_recall.png")
    assert os.path.exists(csv_path), f"Không tìm thấy: {csv_path}"

    df = pd.read_csv(csv_path)
    sub = df[df["Evaluation_Section"] == "Binary_Model_Per_Family"].copy()

    classes = sub["Class_or_Scenario"].tolist()
    rates = [float(r) for r in sub["Rate_Percent"]]
    samples = [int(s) for s in sub["Total_Samples"]]
    metrics = sub["Metric_Type"].tolist()

    plt.figure(figsize=(10.5, 5.5), dpi=300)
    plt.style.use('default')
    ax = plt.gca()
    ax.set_facecolor('white')
    plt.grid(axis='x', linestyle='--', alpha=0.35, color='#94a3b8')

    colors = ['#10b981' if r >= 99.0 else '#f59e0b' if r >= 50.0 else '#ef4444' for r in rates]
    y_pos = np.arange(len(classes))
    bars = plt.barh(y_pos, rates, color=colors, height=0.55, edgecolor='#0f172a', linewidth=0.6)

    plt.yticks(y_pos, classes, fontsize=11, fontweight='bold', color='#1e293b')
    plt.xlabel('Tỷ lệ Phát hiện Recall / Specificity TNR (%)', fontsize=11.5, fontweight='bold', color='#0f172a', labelpad=10)
    plt.xlim(0, 128)
    plt.title('TỶ LỆ PHÁT HIỆN THEO TỪNG HỌ MÃ ĐỘC TRÊN FULL TEST SET (BINARY BUNDLE)\n(Báo cáo trung thực Recall/TNR & Support; điểm mù Torii C&C ở tầng ML đơn -> Hybrid L2 xử lý)',
              fontsize=11.5, fontweight='bold', color='#0f172a', pad=14)
    plt.gca().invert_yaxis()

    for bar, r, s, mt in zip(bars, rates, samples, metrics):
        w = bar.get_width()
        tag = "TNR" if "TNR" in mt else "Recall"
        txt = f"{r:.2f}% {tag} (N={s:,})" if r > 0 else f"0.00% {tag} (Sót! N={s})"
        plt.text(w + 1.5, bar.get_y() + bar.get_height() / 2, txt,
                 va='center', fontsize=9.8, fontweight='bold',
                 color='#ef4444' if r == 0 else '#0f172a')

    plt.tight_layout()
    plt.savefig(out_fig, dpi=300, facecolor='white', bbox_inches='tight')
    plt.close()
    print(f"[+] Đã xuất slide figure: {out_fig}")


def plot_ablation_study():
    csv_path = os.path.join(BASE_DIR, "ablation_study_results.csv")
    out_fig = os.path.join(SLIDE_FIG_DIR, "ablation.png")
    assert os.path.exists(csv_path), f"Không tìm thấy: {csv_path}"

    df = pd.read_csv(csv_path)
    scenarios = [
        str(s).replace(" (6 metrics: bytes & packets)", "")
        .replace(" (proto, conn_state, history)", "")
        .replace(" (id.resp_p & id.orig_p)", "")
        for s in df["Scenario"]
    ]
    f1_scores = [float(f) * 100.0 for f in df["F1_Score"]]
    deltas = [float(d) for d in df["Delta_F1_Percent"]]

    plt.figure(figsize=(10.5, 5.5), dpi=300)
    plt.style.use('default')
    ax = plt.gca()
    ax.set_facecolor('white')
    plt.grid(axis='x', linestyle='--', alpha=0.35, color='#94a3b8')

    colors = ['#2563eb' if i == 0 else '#10b981' if f >= 99.9 else '#f59e0b' for i, f in enumerate(f1_scores)]
    y_pos = np.arange(len(scenarios))
    bars = plt.barh(y_pos, f1_scores, color=colors, height=0.55, edgecolor='#0f172a', linewidth=0.6)

    plt.yticks(y_pos, scenarios, fontsize=10, fontweight='bold', color='#1e293b')
    plt.xlabel('F1-Score trên Full Test Set (%)', fontsize=11.5, fontweight='bold', color='#0f172a', labelpad=10)
    plt.xlim(98.5, 100.65)
    min_f1 = float(min(f1_scores)) if f1_scores else 99.5
    plt.title(f'TRUE RETRAIN ABLATION STUDY (BỎ ĐẶC TRƯNG & HUẤN LUYỆN LẠI LIGHTGBM)\n(Mất cả 2 cổng mạng vẫn đạt F1 = {min_f1:.4f}% nhờ tương quan hành vi luồng & lưu lượng)',
              fontsize=11.5, fontweight='bold', color='#0f172a', pad=14)
    plt.gca().invert_yaxis()

    for bar, f, d in zip(bars, f1_scores, deltas):
        w = bar.get_width()
        d_str = f" ({d:+.4f}%)" if d != 0 else " (Baseline)"
        plt.text(w + 0.03, bar.get_y() + bar.get_height() / 2, f"{f:.4f}%{d_str}",
                 va='center', fontsize=9.2, fontweight='bold', color='#0f172a')

    plt.tight_layout()
    plt.savefig(out_fig, dpi=300, facecolor='white', bbox_inches='tight')
    plt.close()
    print(f"[+] Đã xuất slide figure: {out_fig}")


if __name__ == "__main__":
    print("[*] Đang tái sinh biểu đồ Slide (per_family_recall, ablation)...")
    plot_per_family_recall()
    plot_ablation_study()
    print("[+] Hoàn thành! (ood_results.png đã được đồng bộ trực tiếp bởi scripts/evaluate_ood.py)")
