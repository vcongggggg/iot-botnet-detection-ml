# -*- coding: utf-8 -*-
"""
Evasion Testing Suite on canonical iot_nids_bundle.joblib (LightGBM binary)
Tests real attacker evasion mutations on:
  A) Real Malicious test flows from data_23s/test_23s.parquet (stratified sample + all 6 Torii)
  B) The 28 simulated attack flows from live_demo (evaluate_23s_full._demo_flows_and_sim logic)
Saves real results to data_23s/evasion_results.json and chart to scratch/v5_figs/evasion_results.png
"""

import json
import os
import random
import sys
import joblib
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

BASE = r"c:\Study\HocKy6\IoT_NIDS_Pipeline"
os.chdir(BASE)
sys.path.insert(0, BASE)
from nids_encoders import extract_features  # noqa: E402

OUT_JSON = os.path.join(BASE, "data_23s", "evasion_results.json")
FIG_DIR = r"C:\Users\ADMIN\.gemini\antigravity\brain\395afbff-fda9-4af6-ad4d-f168a1a44e09\scratch\v5_figs"
os.makedirs(FIG_DIR, exist_ok=True)
OUT_PNG = os.path.join(FIG_DIR, "evasion_results.png")

bundle = joblib.load(os.path.join(BASE, "iot_nids_bundle.joblib"))
model = bundle["model"]
booster = model.booster_
oe = bundle["ordinal_encoder"]
sc = bundle["scaler"]
features = bundle["features"]

# Load real Test set (clean 23s)
te = pd.read_parquet(os.path.join(BASE, "data_23s", "test_23s.parquet"))
mal = te[te["label"].astype(str).str.lower().str.contains("malicious")].copy()

# Build deterministic stratified sample: up to 10,000 rows across detailed-label + ALL 6 Torii rows
rng = np.random.default_rng(42)
torii = mal[mal["detailed-label"].astype(str).str.contains("Torii", case=False)]
other = mal[~mal["detailed-label"].astype(str).str.contains("Torii", case=False)]
sample_other = other.sample(n=10000 - len(torii), random_state=42)
eval_df = pd.concat([sample_other, torii], ignore_index=True)

# Also record group breakdown in sample
def group_label(row):
    dl = str(row["detailed-label"]).lower()
    if "torii" in dl:
        return "Torii C&C"
    if "okiru" in dl:
        return "Okiru"
    if "ddos" in dl:
        return "DDoS"
    if "portscan" in dl:
        return "PortScan"
    if "attack" in dl:
        return "Attack/BruteForce"
    return "C&C Generic"

eval_df["_grp"] = [group_label(r) for _, r in eval_df.iterrows()]
print("Sample size:", len(eval_df))
print(eval_df["_grp"].value_counts().to_string())

def predict_df(df):
    X_raw, _ = extract_features(df, oe, sc)
    # Match exact LightGBM booster API used in Guardian (num_threads=1)
    probs = booster.predict(X_raw, num_threads=1)
    return (probs >= 0.5).astype(int), probs

def mutate_dst_port(df, new_port):
    out = df.copy()
    out["id.resp_p"] = new_port
    return out

def mutate_src_port(df):
    out = df.copy()
    r = np.random.default_rng(42)
    out["id.orig_p"] = r.integers(49152, 65536, size=len(out))
    return out

def mutate_padding(df, pad_bytes=512):
    out = df.copy()
    for col in ("orig_bytes", "orig_ip_bytes", "orig_pkts"):
        out[col] = pd.to_numeric(out[col], errors="coerce").fillna(0)
    out["orig_bytes"] = out["orig_bytes"] + pad_bytes
    out["orig_ip_bytes"] = out["orig_ip_bytes"] + pad_bytes + 40
    out["orig_pkts"] = out["orig_pkts"] + 1
    return out

def mutate_handshake(df):
    out = df.copy()
    out["conn_state"] = "SF"
    out["history"] = "ShADadFf"
    return out

def mutate_slow_duration(df):
    out = df.copy()
    out["duration"] = pd.to_numeric(out["duration"], errors="coerce").fillna(0) + 15.0
    return out

def mutate_combined(df):
    out = mutate_dst_port(df, 443)
    out = mutate_padding(out, 512)
    out = mutate_handshake(out)
    out = mutate_slow_duration(out)
    return out

scenarios = [
    ("Baseline (gốc, chưa biến đổi)", lambda d: d),
    ("Đổi cổng nguồn ngẫu nhiên (49152–65535)", mutate_src_port),
    ("Chèn byte đệm (+512 B, +1 gói)", lambda d: mutate_padding(d, 512)),
    ("Kéo dài thời lượng phiên (+15 s)", mutate_slow_duration),
    ("Đổi cổng đích -> 8443", lambda d: mutate_dst_port(d, 8443)),
    ("Đổi cổng đích -> 443", lambda d: mutate_dst_port(d, 443)),
    ("Giả lập bắt tay đầy đủ (SF / ShADadFf)", mutate_handshake),
    ("Kết hợp (443 + 512 B + SF + 15 s)", mutate_combined),
]

results_real = []
print("\n=== A) EVASION ON 10,000 REAL MALICIOUS TEST FLOWS (incl. 6 Torii) ===")
for name, fn in scenarios:
    mdf = fn(eval_df)
    preds, probs = predict_df(mdf)
    det = int(preds.sum())
    tot = len(preds)
    rate = det / tot * 100.0
    evaded = tot - det
    ev_rate = 100.0 - rate
    by_grp = {}
    for g in ["PortScan", "Okiru", "DDoS", "C&C Generic", "Attack/BruteForce", "Torii C&C"]:
        m = (eval_df["_grp"] == g).values
        if m.sum() > 0:
            by_grp[g] = {"detected": int(preds[m].sum()), "total": int(m.sum()), "recall_pct": round(float(preds[m].mean() * 100.0), 2)}
    print(f"  {name:<42}: det={det:>5}/{tot} ({rate:>6.2f}%) | bypass={ev_rate:>6.2f}% | Torii={by_grp['Torii C&C']['detected']}/6 | PortScan={by_grp['PortScan']['recall_pct']:>6.2f}%")
    results_real.append({
        "mutation": name,
        "detected": det,
        "total": tot,
        "recall_pct": round(rate, 2),
        "bypass_count": evaded,
        "bypass_pct": round(ev_rate, 2),
        "mean_prob": round(float(probs.mean()), 4),
        "per_group": by_grp,
    })

# B) Check exact 28 attack flows from demo script (ml_only, no IP-Blacklist, no L2)
r = random.Random(2026)
demo_atks = []
for p in [23, 2323, 22, 80, 5555, 8080, 7547, 37215]:
    demo_atks.append({"scenario": "Mirai Port Scan", "id.orig_p": r.randint(32000, 61000), "id.resp_p": p, "proto": "tcp", "duration": 0.0, "orig_bytes": 0, "resp_bytes": 0, "orig_pkts": 1, "orig_ip_bytes": 60, "resp_pkts": 0, "resp_ip_bytes": 0, "conn_state": "S0", "history": "S"})
for _ in range(6):
    demo_atks.append({"scenario": "Brute-Force", "id.orig_p": r.randint(38000, 60000), "id.resp_p": 2323, "proto": "tcp", "duration": round(r.uniform(0.3, 1.8), 3), "orig_bytes": r.randint(80, 180), "resp_bytes": r.randint(40, 120), "orig_pkts": r.randint(3, 6), "orig_ip_bytes": r.randint(200, 320), "resp_pkts": r.randint(2, 5), "resp_ip_bytes": r.randint(120, 260), "conn_state": "RSTO", "history": "ShADar"})
for p in [4444, 6667, 4444, 8443]:
    ob = r.randint(48, 160); rb = r.randint(32, 96); op = r.randint(3, 6); rp = r.randint(2, 5)
    demo_atks.append({"scenario": "C&C mô phỏng", "id.orig_p": r.randint(42000, 59000), "id.resp_p": p, "proto": "tcp", "duration": round(r.uniform(2.5, 12.0), 3), "orig_bytes": ob, "resp_bytes": rb, "orig_pkts": op, "orig_ip_bytes": ob + op * 52, "resp_pkts": rp, "resp_ip_bytes": rb + rp * 52, "conn_state": "SF", "history": "ShADadFf"})
for _ in range(10):
    demo_atks.append({"scenario": "SYN Flood mô phỏng", "id.orig_p": r.randint(1024, 65000), "id.resp_p": 80, "proto": "tcp", "duration": 0.0, "orig_bytes": 0, "resp_bytes": 0, "orig_pkts": 80, "orig_ip_bytes": 4800, "resp_pkts": 0, "resp_ip_bytes": 0, "conn_state": "S0", "history": "S"})
demo_df = pd.DataFrame(demo_atks)

results_demo = []
print("\n=== B) EVASION ON 28 SIMULATED ATTACK FLOWS (ML ONLY, NO BLACKLIST/L2) ===")
for name, fn in scenarios:
    mdf = fn(demo_df)
    preds, _ = predict_df(mdf)
    det = int(preds.sum())
    tot = len(preds)
    rate = det / tot * 100.0
    print(f"  {name:<42}: det={det:>2}/{tot} ({rate:>6.2f}%) | bypass={tot-det:>2}/{tot}")
    results_demo.append({"mutation": name, "detected": det, "total": tot, "recall_pct": round(rate, 2), "bypass_count": tot - det})

payload = {
    "seed": 42,
    "model_file": "iot_nids_bundle.joblib",
    "test_sample_size": len(eval_df),
    "test_sample_groups": eval_df["_grp"].value_counts().to_dict(),
    "real_test_evasion": results_real,
    "demo_28_evasion_ml_only": results_demo,
}
with open(OUT_JSON, "w", encoding="utf-8") as f:
    json.dump(payload, f, ensure_ascii=False, indent=2)
print(f"\n[+] Saved JSON: {OUT_JSON}")

# Also measure real LightGBM vs XGBoost sklearn batch vs Booster check? No, keep benchmark_results.csv untouched.

# Plot crisp horizontal bar chart (Recall % after each evasion mutation)
labels = [x["mutation"] for x in results_real]
r_real = [x["recall_pct"] for x in results_real]
r_demo = [x["recall_pct"] for x in results_demo]

y = np.arange(len(labels))
h = 0.36
fig, ax = plt.subplots(figsize=(10.5, 5.4), dpi=300)
ax.set_facecolor("white")
ax.grid(axis="x", linestyle="--", alpha=0.35, color="#94a3b8")

b1 = ax.barh(y - h/2, r_real, h, label="10.000 luồng độc hại Test thực (gồm 6 Torii)", color="#1e3a8a", edgecolor="#0f172a", linewidth=0.5)
b2 = ax.barh(y + h/2, r_demo, h, label="28 luồng tấn công mô phỏng (chỉ ML)", color="#0d9488", edgecolor="#0f172a", linewidth=0.5)

for bars in (b1, b2):
    for bar in bars:
        w = bar.get_width()
        if w >= 22:
            ax.text(w - 1.5, bar.get_y() + bar.get_height()/2, f"{w:.1f}%", va="center", ha="right", fontsize=8.5, fontweight="bold", color="white")
        else:
            ax.text(w + 1.2, bar.get_y() + bar.get_height()/2, f"{w:.1f}%", va="center", ha="left", fontsize=8.5, fontweight="bold", color="#0f172a")

ax.set_yticks(y)
ax.set_yticklabels(labels, fontsize=9.8, fontweight="bold", color="#1e293b")
ax.invert_yaxis()
ax.set_xlim(0, 108)
ax.set_xlabel("Tỷ lệ phát hiện còn giữ được — Recall (%) [thấp hơn = né tránh hiệu quả hơn]", fontsize=10.5, fontweight="bold", color="#0f172a", labelpad=8)
ax.set_title("THỬ NGHIỆM NÉ TRÁNH PHÁT HIỆN (EVASION) TRÊN MÔ HÌNH LIGHTGBM NHỊ PHÂN", fontsize=11.5, fontweight="bold", color="#0f172a", pad=12)
ax.legend(loc="lower center", bbox_to_anchor=(0.5, -0.22), ncol=2, frameon=False, fontsize=9.5)
plt.tight_layout()
plt.savefig(OUT_PNG, dpi=300, facecolor="white", bbox_inches="tight")
plt.close()
print(f"[+] Saved chart: {OUT_PNG} ({os.path.getsize(OUT_PNG):,} bytes)")
