# -*- coding: utf-8 -*-
"""
Script tái tạo 5 biểu đồ cốt lõi ban đầu trong report_assets/ (300 DPI):
- fig1_system_architecture.png
- fig2_class_distribution.png
- fig3_conn_state_analysis.png
- fig7_traffic_asymmetry.png
- fig8_live_soc_simulation.png
Hỗ trợ --dry-run để kiểm chứng nguồn dữ liệu đầu vào mà không ghi đè tệp PNG.
"""

import os
import sys
import json
import argparse
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)
from nids_encoders import binary_label, load_active_split

TRAIN_CSV = os.path.join(BASE_DIR, "train_set.csv")
TEST_CSV = os.path.join(BASE_DIR, "test_set.csv")
DEMO_JSON = os.path.join(BASE_DIR, "demo_results_summary.json")
ASSETS_DIR = os.path.join(BASE_DIR, "report_assets")


def generate_fig1(out_path: str):
    from scripts.generate_diagrams import generate_fig1_architecture
    generate_fig1_architecture(out_path)


def generate_fig2(df: pd.DataFrame, out_path: str):
    y = binary_label(df["label"]).values
    ben = int(np.sum(y == 0))
    mal = int(np.sum(y == 1))
    tot = ben + mal

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.8), dpi=300)
    cats = ["Benign (0)", "Malicious (1)"]
    vals = [ben, mal]
    colors = ["#16a34a", "#dc2626"]
    bars = ax1.bar(cats, vals, color=colors, width=0.52)
    ax1.set_title(f"Số lượng luồng theo Nhãn ({tot:,} bản ghi)", fontsize=11, fontweight="bold", pad=10)
    ax1.set_ylabel("Số lượng luồng mạng", fontweight="bold")
    ax1.set_ylim(0, mal * 1.24)
    ax1.grid(axis="y", linestyle="--", alpha=0.4)
    for b, v in zip(bars, vals):
        ax1.text(b.get_x() + b.get_width() / 2, v + mal * 0.015, f"{v:,}\n({v/tot*100:.2f}%)", ha="center", va="bottom", fontsize=9.5, fontweight="bold")

    ax2.pie(vals, labels=[f"Benign\n{ben/tot*100:.2f}%", f"Malicious\n{mal/tot*100:.2f}%"],
            colors=colors, startangle=90, explode=(0.06, 0), textprops={"fontsize": 10, "fontweight": "bold"})
    ax2.set_title("Tỷ lệ mất cân bằng lớp IoT-23", fontsize=11, fontweight="bold")

    plt.tight_layout()
    plt.savefig(out_path, dpi=300, facecolor="white", bbox_inches="tight")
    plt.close()


def generate_fig3(df: pd.DataFrame, out_path: str):
    y = binary_label(df["label"]).values
    sub = pd.DataFrame({"conn_state": df["conn_state"].fillna("UNKNOWN").astype(str), "y": y})
    top_states = sub["conn_state"].value_counts().head(8).index.tolist()
    agg = sub[sub["conn_state"].isin(top_states)].groupby(["conn_state", "y"]).size().unstack(fill_value=0)
    agg = agg.loc[top_states]

    fig, ax = plt.subplots(figsize=(10.5, 5.2), dpi=300)
    x = np.arange(len(top_states))
    w = 0.38
    ax.bar(x - w / 2, agg.get(0, 0), w, label="Benign (0)", color="#16a34a")
    ax.bar(x + w / 2, agg.get(1, 0), w, label="Malicious (1)", color="#dc2626")
    ax.set_yscale("log")
    ax.set_xticks(x)
    ax.set_xticklabels(top_states, fontweight="bold")
    ax.set_ylabel("Số lượng luồng (thang Log)", fontweight="bold")
    ax.set_title("Phân bố Trạng thái Kết nối Zeek (conn_state) trên Toàn bộ IoT-23", fontsize=11.5, fontweight="bold")
    ax.legend()
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    plt.tight_layout()
    plt.savefig(out_path, dpi=300, facecolor="white", bbox_inches="tight")
    plt.close()


def generate_fig7(df: pd.DataFrame, out_path: str):
    sample = df.sample(n=min(100000, len(df)), random_state=42)
    y = binary_label(sample["label"]).values
    opkts = pd.to_numeric(sample["orig_pkts"], errors="coerce").fillna(0).values
    rpkts = pd.to_numeric(sample["resp_pkts"], errors="coerce").fillna(0).values

    fig, ax = plt.subplots(figsize=(9.5, 5.2), dpi=300)
    ax.scatter(opkts[y == 0] + 1, rpkts[y == 0] + 1, s=8, alpha=0.35, c="#16a34a", label="Benign")
    ax.scatter(opkts[y == 1] + 1, rpkts[y == 1] + 1, s=8, alpha=0.25, c="#dc2626", label="Malicious")
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("orig_pkts + 1 (thang Log)", fontweight="bold")
    ax.set_ylabel("resp_pkts + 1 (thang Log)", fontweight="bold")
    ax.set_title("Bất đối xứng Lưu lượng (orig_pkts vs resp_pkts) trên 100.000 mẫu IoT-23", fontsize=11.5, fontweight="bold")
    ax.legend()
    ax.grid(True, linestyle="--", alpha=0.4)
    plt.tight_layout()
    plt.savefig(out_path, dpi=300, facecolor="white", bbox_inches="tight")
    plt.close()


def generate_fig8(demo_json_path: str, out_path: str):
    with open(demo_json_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    sc_names = list(data["ml_only"]["per_scenario"].keys())
    ml_rates = [data["ml_only"]["per_scenario"][s]["ml_direct_rate_pct"] for s in sc_names]
    blk_rates = [data["ml_only"]["per_scenario"][s]["block_rate_pct"] for s in sc_names]
    l2_rates = [data["hybrid_l2"]["per_scenario"][s]["block_rate_pct"] for s in sc_names]

    fig, ax = plt.subplots(figsize=(10.5, 5.2), dpi=300)
    y = np.arange(len(sc_names))
    h = 0.25
    ax.barh(y + h, ml_rates, h, label="ML Trực tiếp (%)", color="#2563eb")
    ax.barh(y, blk_rates, h, label="ML + IP-Blacklist (%)", color="#f59e0b")
    ax.barh(y - h, l2_rates, h, label="Hybrid-L2 (%)", color="#16a34a")
    ax.set_yticks(y)
    ax.set_yticklabels(sc_names, fontweight="bold")
    ax.set_xlabel("Tỷ lệ chặn / phát hiện (%)", fontweight="bold")
    ax.set_title("Kết quả Thực chiến Live Demo 3 Bên qua 5 Kịch bản (demo_results_summary.json)", fontsize=11.5, fontweight="bold")
    ax.set_xlim(0, 112)
    ax.legend(loc="lower right")
    ax.grid(axis="x", linestyle="--", alpha=0.4)
    plt.tight_layout()
    plt.savefig(out_path, dpi=300, facecolor="white", bbox_inches="tight")
    plt.close()


def main():
    parser = argparse.ArgumentParser(description="Generate core architecture/EDA/demo figures (fig1,2,3,7,8)")
    parser.add_argument("--dry-run", action="store_true", help="Verify input datasets & JSON without overwriting PNGs")
    args = parser.parse_args()

    required = [TRAIN_CSV, TEST_CSV, DEMO_JSON]
    for p in required:
        if not os.path.exists(p):
            raise FileNotFoundError(f"Missing required input: {p}")
        print(f"  [+] Input verified: {os.path.basename(p)} ({os.path.getsize(p) / (1024*1024):.2f} MB)")

    if args.dry_run:
        print("[DRY-RUN] Verified all inputs for fig1, fig2, fig3, fig7, fig8.")
        return

    os.makedirs(ASSETS_DIR, exist_ok=True)
    usecols = ["label", "conn_state", "orig_pkts", "resp_pkts"]
    tr = load_active_split("train", usecols=usecols, base_dir=BASE_DIR)
    te = load_active_split("test", usecols=usecols, base_dir=BASE_DIR)
    df_all = pd.concat([tr, te], ignore_index=True)

    generate_fig1(os.path.join(ASSETS_DIR, "fig1_system_architecture.png"))
    generate_fig2(df_all, os.path.join(ASSETS_DIR, "fig2_class_distribution.png"))
    generate_fig3(df_all, os.path.join(ASSETS_DIR, "fig3_conn_state_analysis.png"))
    generate_fig7(df_all, os.path.join(ASSETS_DIR, "fig7_traffic_asymmetry.png"))
    generate_fig8(DEMO_JSON, os.path.join(ASSETS_DIR, "fig8_live_soc_simulation.png"))
    print(f"[+] Regenerated fig1, fig2, fig3, fig7, fig8 in {ASSETS_DIR}")


if __name__ == "__main__":
    main()
