# -*- coding: utf-8 -*-
"""
Diff 1 (Mục 3.1): Causal 60-Second Sliding-Window Behavioral Features
Computes strictly causal (past-only [t-60s, t]) per (scenario_tag, id.orig_h):
  - win60_flow_count:       number of flows from id.orig_h in [t-60, t]
  - win60_unique_dst_ports: distinct id.resp_p in [t-60, t]
  - win60_unique_dst_ips:   distinct id.resp_h in [t-60, t]
  - win60_s0_ratio:         fraction of conn_state == 'S0' in [t-60, t]

Evaluates 4 feature configs on BOTH Capture-Disjoint split AND Random 80/20 split:
  - 12_base
  - 16_base_plus_win60
  - 10_drop_both_ports
  - 14_drop_both_ports_plus_win60
Plus runs port-evasion test (id.resp_p -> 443 and 8443) to test reduced port reliance.

Note: large IoT-23 captures were stride-sampled when building raw_23s_with_ips.parquet,
so win60_flow_count reflects the sampled stream rate rather than unstrided Zeek rate.
"""

import json
import os
import sys
import time
from collections import Counter, deque
from datetime import datetime

import lightgbm as lgb
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import OrdinalEncoder

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from nids_encoders import (  # noqa: E402
    CATEGORICAL_FEATURES,
    NUMERIC_FEATURES,
    binary_label,
    clean_categorical_frame,
    clean_numeric_matrix,
)
from scripts.exp_capture_disjoint import TEST_CAPTURES, VAL_CAPTURES  # noqa: E402

IN_PARQUET = os.path.join(BASE_DIR, "experiments_9_10", "raw_23s_with_ips.parquet")
OUT_JSON = os.path.join(BASE_DIR, "experiments_9_10", "results", "exp5_window60_ablation.json")
OUT_PNG = os.path.join(BASE_DIR, "experiments_9_10", "results", "fig_exp5_window60_ports.png")
WINDOW_SEC = 60.0
SEED = 42

WIN_COLS = ["win60_flow_count", "win60_unique_dst_ports", "win60_unique_dst_ips", "win60_s0_ratio"]
CD_LGB_PARAMS = dict(
    n_estimators=250,
    max_depth=7,
    num_leaves=31,
    learning_rate=0.08,
    colsample_bytree=0.5,
    reg_lambda=5.0,
    random_state=SEED,
    n_jobs=-1,
    verbose=-1,
)
RD_LGB_PARAMS = dict(
    n_estimators=250,
    max_depth=7,
    num_leaves=31,
    learning_rate=0.08,
    colsample_bytree=0.7,
    reg_lambda=5.0,
    random_state=SEED,
    n_jobs=-1,
    verbose=-1,
)


def compute_causal_window_features(df: pd.DataFrame, window_sec: float = WINDOW_SEC) -> pd.DataFrame:
    """
    Strictly causal O(N) two-pointer / deque sliding window [t - window_sec, t]
    grouped by (scenario_tag, id.orig_h) ordered by numeric ts.
    No future leakage: row i sees ONLY flows at ts <= ts_i in the same capture & source IP.
    """
    n = len(df)
    w_cnt = np.zeros(n, dtype=np.float32)
    w_ports = np.zeros(n, dtype=np.float32)
    w_ips = np.zeros(n, dtype=np.float32)
    w_s0 = np.zeros(n, dtype=np.float32)

    ts_arr = pd.to_numeric(df["ts"], errors="coerce").fillna(0.0).to_numpy(dtype=np.float64)
    port_arr = pd.to_numeric(df["id.resp_p"], errors="coerce").fillna(-1).to_numpy(dtype=np.int32)
    ip_arr = df["id.resp_h"].astype(str).to_numpy()
    s0_arr = (df["conn_state"].astype(str) == "S0").to_numpy(dtype=np.int8)

    # Sort once by (scenario_tag, id.orig_h, ts) for fast single linear sweep
    sc_codes = pd.Categorical(df["scenario_tag"]).codes
    src_codes = pd.Categorical(df["id.orig_h"]).codes
    # Encode group key as int64
    max_src = int(src_codes.max()) + 1 if n > 0 else 1
    grp_key = sc_codes.astype(np.int64) * max_src + src_codes.astype(np.int64)

    order = np.lexsort((ts_arr, grp_key))
    # Map unique dst IP strings to ints for fast dict counting
    ip_codes = pd.Categorical(ip_arr).codes

    prev_grp = -1
    dq = deque()  # entries: (ts, port, ip_code, is_s0)
    port_cnt = {}
    ip_cnt = {}
    s0_sum = 0

    for idx in order:
        g = grp_key[idx]
        if g != prev_grp:
            dq.clear()
            port_cnt.clear()
            ip_cnt.clear()
            s0_sum = 0
            prev_grp = g

        t = ts_arr[idx]
        p = int(port_arr[idx])
        ip_c = int(ip_codes[idx])
        is_s0 = int(s0_arr[idx])

        cutoff = t - window_sec
        while dq and dq[0][0] < cutoff:
            _, op, oip, os0 = dq.popleft()
            pc = port_cnt[op] - 1
            if pc == 0:
                del port_cnt[op]
            else:
                port_cnt[op] = pc
            ic = ip_cnt[oip] - 1
            if ic == 0:
                del ip_cnt[oip]
            else:
                ip_cnt[oip] = ic
            s0_sum -= os0

        dq.append((t, p, ip_c, is_s0))
        port_cnt[p] = port_cnt.get(p, 0) + 1
        ip_cnt[ip_c] = ip_cnt.get(ip_c, 0) + 1
        s0_sum += is_s0

        total = len(dq)
        w_cnt[idx] = total
        w_ports[idx] = len(port_cnt)
        w_ips[idx] = len(ip_cnt)
        w_s0[idx] = s0_sum / total

    return pd.DataFrame(
        {
            "win60_flow_count": w_cnt,
            "win60_unique_dst_ports": w_ports,
            "win60_unique_dst_ips": w_ips,
            "win60_s0_ratio": w_s0,
        },
        index=df.index,
    )


def eval_bin(y_true, y_prob, tau=0.5):
    yp = (y_prob >= tau).astype(int)
    tn, fp, fn, tp = confusion_matrix(y_true, yp, labels=[0, 1]).ravel()
    fpr = fp / (fp + tn) if (fp + tn) > 0 else 0.0
    rec = recall_score(y_true, yp, zero_division=0)
    return {
        "accuracy_pct": round(float(accuracy_score(y_true, yp) * 100), 4),
        "precision_pct": round(float(precision_score(y_true, yp, zero_division=0) * 100), 4),
        "recall_pct": round(float(rec * 100), 4),
        "f1_pct": round(float(f1_score(y_true, yp, zero_division=0) * 100), 4),
        "roc_auc": round(float(roc_auc_score(y_true, y_prob)), 6) if len(np.unique(y_true)) > 1 else None,
        "pr_auc": round(float(average_precision_score(y_true, y_prob)), 6) if len(np.unique(y_true)) > 1 else None,
        "fpr_pct": round(float(fpr * 100), 4),
        "TN": int(tn), "FP": int(fp), "FN": int(fn), "TP": int(tp),
        "total_errors": int(fp + fn),
    }


def build_feature_matrix(df, oe, win_df, drop_ports=False, use_win=False):
    num_raw = clean_numeric_matrix(df)
    # NUMERIC_FEATURES[0] = id.orig_p, NUMERIC_FEATURES[1] = id.resp_p
    if drop_ports:
        num_part = num_raw[:, 2:]
    else:
        num_part = num_raw
    cat_df = clean_categorical_frame(df)
    cat_enc = oe.transform(cat_df[CATEGORICAL_FEATURES]).astype(np.float32)
    parts = [num_part, cat_enc]
    if use_win:
        parts.append(win_df.to_numpy(dtype=np.float32))
    return np.hstack(parts).astype(np.float32)


def run_split_suite(split_name, df, win_df, tr_idx, te_idx, ev_sample_rel_idx, lgb_params):
    tr_df = df.iloc[tr_idx]
    te_df = df.iloc[te_idx]
    tr_w = win_df.iloc[tr_idx]
    te_w = win_df.iloc[te_idx]

    oe = OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1)
    oe.fit(clean_categorical_frame(tr_df)[CATEGORICAL_FEATURES])
    y_tr = binary_label(tr_df["label"]).values
    y_te = binary_label(te_df["label"]).values

    configs = [
        ("12_base", False, False),
        ("16_base_plus_win60", False, True),
        ("10_drop_both_ports", True, False),
        ("14_drop_both_ports_plus_win60", True, True),
    ]
    res = {}
    ev_out = {}

    # Prepare port-evasion malicious subset from Test
    ev_df = te_df.iloc[ev_sample_rel_idx].copy()
    ev_w = te_w.iloc[ev_sample_rel_idx]
    ev_443 = ev_df.copy(); ev_443["id.resp_p"] = 443
    ev_8443 = ev_df.copy(); ev_8443["id.resp_p"] = 8443

    print(f"\n=== SPLIT: {split_name} (Train={len(tr_df):,}, Test={len(te_df):,}) ===")
    for cname, drop_p, use_w in configs:
        t1 = time.time()
        X_tr = build_feature_matrix(tr_df, oe, tr_w, drop_ports=drop_p, use_win=use_w)
        X_te = build_feature_matrix(te_df, oe, te_w, drop_ports=drop_p, use_win=use_w)
        clf = lgb.LGBMClassifier(**lgb_params)
        clf.fit(X_tr, y_tr)
        prob = clf.predict_proba(X_te)[:, 1]
        m = eval_bin(y_te, prob, tau=0.5)
        m["n_features"] = int(X_tr.shape[1])
        m["train_s"] = round(time.time() - t1, 2)
        res[cname] = m
        print(f"  {cname:<30} ({X_tr.shape[1]:>2}f) | F1={m['f1_pct']:>7.4f}% | Rec={m['recall_pct']:>7.4f}% | FPR={m['fpr_pct']:>7.4f}% | Err={m['total_errors']:>7,} | {m['train_s']}s")

        # Port evasion recall (only relevant to compare 12_base, 16_base_plus_win60, 14_drop_both_ports_plus_win60)
        if cname in ("12_base", "16_base_plus_win60", "14_drop_both_ports_plus_win60"):
            p_base = (clf.predict_proba(build_feature_matrix(ev_df, oe, ev_w, drop_p, use_w))[:, 1] >= 0.5).mean() * 100
            p_443 = (clf.predict_proba(build_feature_matrix(ev_443, oe, ev_w, drop_p, use_w))[:, 1] >= 0.5).mean() * 100
            p_8443 = (clf.predict_proba(build_feature_matrix(ev_8443, oe, ev_w, drop_p, use_w))[:, 1] >= 0.5).mean() * 100
            ev_out[cname] = {
                "n_malicious_sample": int(len(ev_df)),
                "baseline_recall_pct": round(float(p_base), 2),
                "port_443_recall_pct": round(float(p_443), 2),
                "port_8443_recall_pct": round(float(p_8443), 2),
            }
            print(f"      -> Evasion Recall (N={len(ev_df):,}): orig={p_base:.2f}% | dst->443={p_443:.2f}% | dst->8443={p_8443:.2f}%")

    return {"configs": res, "port_evasion": ev_out}


def main():
    t0 = time.time()
    print("=" * 84)
    print("  DIFF 1 (MỤC 3.1): CAUSAL 60-SECOND SLIDING-WINDOW BEHAVIORAL FEATURES")
    print("=" * 84)

    df_raw = pd.read_parquet(IN_PARQUET)
    for col in ("proto", "conn_state", "label", "detailed-label", "scenario_tag"):
        if col in df_raw.columns and str(df_raw[col].dtype) == "category":
            df_raw[col] = df_raw[col].astype(str)
    # Match canonical raw-first stratified 80/20 split BEFORE dropping hygiene noise
    raw_tags = df_raw["scenario_tag"].astype(str)
    raw_y = binary_label(df_raw["label"]).values
    raw_strat = raw_tags + "_" + pd.Series(raw_y, index=df_raw.index).astype(str)
    vc = raw_strat.value_counts()
    rare = set(vc[vc < 2].index)
    if rare:
        raw_strat = raw_strat.where(~raw_strat.isin(rare), raw_tags)
    raw_tr_idx, raw_te_idx = train_test_split(np.arange(len(df_raw)), test_size=0.20, random_state=SEED, stratify=raw_strat)
    is_clean = ~df_raw["is_hygiene_noise"].values
    rd_tr_raw_mask = np.zeros(len(df_raw), dtype=bool); rd_tr_raw_mask[raw_tr_idx] = True
    rd_te_raw_mask = np.zeros(len(df_raw), dtype=bool); rd_te_raw_mask[raw_te_idx] = True
    rd_tr = np.where(rd_tr_raw_mask[is_clean])[0]
    rd_te = np.where(rd_te_raw_mask[is_clean])[0]

    df = df_raw[is_clean].reset_index(drop=True)
    del df_raw

    print(f"[*] Computing causal 60s window features on {len(df):,} clean rows...")
    tw = time.time()
    win_df = compute_causal_window_features(df, window_sec=WINDOW_SEC)
    win_elapsed = round(time.time() - tw, 2)
    print(f"[+] Computed 4 causal win60 features in {win_elapsed:.1f}s")
    print(win_df.describe().round(2).to_string())

    # 1. Capture-Disjoint split (Train 13 captures, Test 6 captures — exact match with exp_capture_disjoint.py)
    all_tags = df["scenario_tag"].astype(str)
    cd_tr = np.where(~all_tags.isin(TEST_CAPTURES + VAL_CAPTURES).values)[0]
    cd_te = np.where(all_tags.isin(TEST_CAPTURES).values)[0]
    cd_y_te = binary_label(df.iloc[cd_te]["label"]).values
    rng = np.random.default_rng(SEED)
    cd_mal_pos = np.where(cd_y_te == 1)[0]
    cd_ev_idx = rng.choice(cd_mal_pos, size=min(10000, len(cd_mal_pos)), replace=False)

    res_cd = run_split_suite("capture_disjoint", df, win_df, cd_tr, cd_te, cd_ev_idx, CD_LGB_PARAMS)

    # 2. Random 80/20 split (exact raw-first split matching exp_hygiene_3way.py / canonical baseline)
    y_all = binary_label(df["label"]).values
    rd_y_te = y_all[rd_te]
    rd_mal_pos = np.where(rd_y_te == 1)[0]
    rd_ev_idx = rng.choice(rd_mal_pos, size=min(10000, len(rd_mal_pos)), replace=False)

    res_rd = run_split_suite("random_80_20", df, win_df, rd_tr, rd_te, rd_ev_idx, RD_LGB_PARAMS)

    out = {
        "timestamp": datetime.now().isoformat(),
        "seed": SEED,
        "window_sec": WINDOW_SEC,
        "win_features": WIN_COLS,
        "window_compute_s": win_elapsed,
        "caveat": "Large IoT-23 captures are stride-sampled; win60_flow_count reflects sampled density rather than unstrided Zeek rate.",
        "cd_lgb_params": CD_LGB_PARAMS,
        "rd_lgb_params": RD_LGB_PARAMS,
        "capture_disjoint": res_cd,
        "random_80_20": res_rd,
        "elapsed_s": round(time.time() - t0, 2),
    }
    os.makedirs(os.path.dirname(OUT_JSON), exist_ok=True)
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)

    # Chart: Left = FPR drop on Random 80/20 & Capture-Disjoint when adding win60 (especially Drop Both Ports)
    #        Right = Port-443/8443 Evasion Recall improvement (12_base vs 16_win60 vs 14_no_ports_win60)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.0, 4.9), dpi=300)
    for ax in (ax1, ax2):
        ax.set_facecolor("white")
        ax.grid(axis="y", linestyle="--", alpha=0.35, color="#94a3b8")

    cfgs = ["12_base", "16_base_plus_win60", "10_drop_both_ports", "14_drop_both_ports_plus_win60"]
    c_names = ["12 gốc", "12 + win60\n(16 cột)", "Bỏ 2 cổng\n(10 cột)", "Bỏ 2 cổng +\nwin60 (14)"]
    fpr_rd = [res_rd["configs"][c]["fpr_pct"] for c in cfgs]
    fpr_cd = [res_cd["configs"][c]["fpr_pct"] for c in cfgs]
    x = np.arange(len(cfgs)); w = 0.36
    b1 = ax1.bar(x - w/2, fpr_rd, w, label="Random 80/20", color="#1e3a8a", edgecolor="#0f172a", linewidth=0.5)
    b2 = ax1.bar(x + w/2, fpr_cd, w, label="Capture-Disjoint", color="#dc2626", edgecolor="#0f172a", linewidth=0.5)
    for bars in (b1, b2):
        for bar in bars:
            h = bar.get_height()
            ax1.text(bar.get_x() + bar.get_width()/2, h + 0.3, f"{h:.2f}%", ha="center", va="bottom", fontsize=7.6, fontweight="bold")
    ax1.set_xticks(x); ax1.set_xticklabels(c_names, fontsize=8.5, fontweight="bold")
    ax1.set_ylim(0, max(fpr_rd + fpr_cd) * 1.25 + 1.0)
    ax1.set_ylabel("FPR (%) [thấp hơn tốt]", fontsize=9.5, fontweight="bold")
    ax1.set_title("FPR khi bỏ 2 cột cổng và thêm win60", fontsize=10.8, fontweight="bold", pad=10)
    ax1.legend(frameon=False, fontsize=8.5)

    ev_cfgs = ["12_base", "16_base_plus_win60", "14_drop_both_ports_plus_win60"]
    ev_names = ["12 gốc", "12 + win60", "Bỏ 2 cổng + win60"]
    e443 = [res_rd["port_evasion"][c]["port_443_recall_pct"] for c in ev_cfgs]
    e8443 = [res_rd["port_evasion"][c]["port_8443_recall_pct"] for c in ev_cfgs]
    xe = np.arange(len(ev_cfgs))
    be1 = ax2.bar(xe - w/2, e443, w, label="Đổi cổng đích -> 443", color="#0f766e", edgecolor="#0f172a", linewidth=0.5)
    be2 = ax2.bar(xe + w/2, e8443, w, label="Đổi cổng đích -> 8443", color="#f59e0b", edgecolor="#0f172a", linewidth=0.5)
    for bars in (be1, be2):
        for bar in bars:
            h = bar.get_height()
            ax2.text(bar.get_x() + bar.get_width()/2, h + 1.0, f"{h:.1f}%", ha="center", va="bottom", fontsize=8.2, fontweight="bold")
    ax2.set_xticks(xe); ax2.set_xticklabels(ev_names, fontsize=9.0, fontweight="bold")
    ax2.set_ylim(0, 112)
    ax2.set_ylabel("Recall né tránh cổng (%)", fontsize=9.5, fontweight="bold")
    ax2.set_title("Khả năng chống đổi cổng 443/8443 (Random 80/20)", fontsize=10.8, fontweight="bold", pad=10)
    ax2.legend(frameon=False, fontsize=8.5, loc="lower right")

    fig.suptitle("HIỆU QUẢ ĐẶC TRƯNG CỬA SỔ THỜI GIAN 60 GIÂY (CAUSAL SLIDING WINDOW)", fontsize=11.5, fontweight="bold", y=1.02)
    plt.tight_layout()
    plt.savefig(OUT_PNG, dpi=300, facecolor="white", bbox_inches="tight")
    plt.close()
    print(f"\n[+] Saved JSON: {OUT_JSON}")
    print(f"[+] Saved PNG:  {OUT_PNG}")


if __name__ == "__main__":
    main()
