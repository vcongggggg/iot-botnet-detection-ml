# -*- coding: utf-8 -*-
"""
Experiment 3: 100% Capture-Disjoint Split + Dedicated Validation Split
Partition (zero shared captures between Train, Validation, and Test):
  - Test Captures (6): Honeypot-4-1, Capture-20-1 (Torii), Capture-34-1 (DDoS+C&C),
                       Capture-7-1 (Okiru+DDoS), Capture-48-1 (PortScan+Attack),
                       Capture-42-1 (C&C/FileDownload + 4,420 Benign)
  - Val  Captures (4): Honeypot-7-1, Capture-33-1 (PortScan+Okiru+Benign),
                       Capture-35-1 (DDoS), Capture-8-1 (C&C+Benign)
  - Train Captures(13): remaining 13 captures

Tunes LightGBM hyperparameters & threshold strictly on VALIDATION,
then freezes (best_params, best_tau) and evaluates ONCE on held-out TEST captures.
Also trains & evaluates 7-class Multiclass LightGBM on the exact same capture-disjoint split.
"""

import json
import os
import sys
import time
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
from sklearn.preprocessing import LabelEncoder, OrdinalEncoder

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from nids_encoders import (  # noqa: E402
    ALL_FEATURES,
    CATEGORICAL_FEATURES,
    binary_label,
    clean_categorical_frame,
    clean_numeric_matrix,
    extract_features,
)
from train_pipeline import MULTICLASS_LABELS, vectorize_attack_classes  # noqa: E402

IN_PARQUET = os.path.join(BASE_DIR, "experiments_9_10", "raw_23s_with_ips.parquet")
OUT_JSON = os.path.join(BASE_DIR, "experiments_9_10", "results", "exp3_capture_disjoint.json")
OUT_PNG = os.path.join(BASE_DIR, "experiments_9_10", "results", "fig_exp3_capture_disjoint.png")
SEED = 42

TEST_CAPTURES = [
    "CTU-Honeypot-Capture-4-1",
    "CTU-IoT-Malware-Capture-20-1",
    "CTU-IoT-Malware-Capture-34-1",
    "CTU-IoT-Malware-Capture-7-1",
    "CTU-IoT-Malware-Capture-48-1",
    "CTU-IoT-Malware-Capture-42-1",
]
VAL_CAPTURES = [
    "CTU-Honeypot-Capture-7-1",
    "CTU-IoT-Malware-Capture-33-1",
    "CTU-IoT-Malware-Capture-35-1",
    "CTU-IoT-Malware-Capture-8-1",
]


def bin_metrics(y_true, y_prob, tau=0.5):
    yp = (y_prob >= tau).astype(int)
    tn, fp, fn, tp = confusion_matrix(y_true, yp, labels=[0, 1]).ravel()
    prec = precision_score(y_true, yp, zero_division=0)
    rec = recall_score(y_true, yp, zero_division=0)
    f1 = f1_score(y_true, yp, zero_division=0)
    fpr = fp / (fp + tn) if (fp + tn) > 0 else 0.0
    tnr = tn / (fp + tn) if (fp + tn) > 0 else 0.0
    macro_f1 = f1_score(y_true, yp, average="macro", zero_division=0)
    return {
        "tau": float(tau),
        "accuracy_pct": round(float(accuracy_score(y_true, yp) * 100), 4),
        "precision_pct": round(float(prec * 100), 4),
        "recall_pct": round(float(rec * 100), 4),
        "f1_pct": round(float(f1 * 100), 4),
        "macro_f1_pct": round(float(macro_f1 * 100), 4),
        "balanced_acc_pct": round(float(0.5 * (rec + tnr) * 100), 4),
        "roc_auc": round(float(roc_auc_score(y_true, y_prob)), 6) if len(np.unique(y_true)) > 1 else None,
        "pr_auc": round(float(average_precision_score(y_true, y_prob)), 6) if len(np.unique(y_true)) > 1 else None,
        "fpr_pct": round(float(fpr * 100), 4),
        "tnr_pct": round(float(tnr * 100), 4),
        "TN": int(tn), "FP": int(fp), "FN": int(fn), "TP": int(tp),
    }


def compute_exact_overlap(train_df, test_df, cols):
    tr_num = clean_numeric_matrix(train_df)
    te_num = clean_numeric_matrix(test_df)
    tr_cat = clean_categorical_frame(train_df).to_numpy(dtype=str)
    te_cat = clean_categorical_frame(test_df).to_numpy(dtype=str)
    # Use pandas MultiIndex or tuple strings safely
    tr_keys = set(
        pd.util.hash_pandas_object(
            pd.concat([
                pd.DataFrame(tr_num, columns=[f"n{i}" for i in range(tr_num.shape[1])]),
                pd.DataFrame(tr_cat, columns=[f"c{i}" for i in range(tr_cat.shape[1])]),
            ], axis=1),
            index=False,
        ).values
    )
    te_hashes = pd.util.hash_pandas_object(
        pd.concat([
            pd.DataFrame(te_num, columns=[f"n{i}" for i in range(te_num.shape[1])]),
            pd.DataFrame(te_cat, columns=[f"c{i}" for i in range(te_cat.shape[1])]),
        ], axis=1),
        index=False,
    ).values
    hits = int(np.isin(te_hashes, list(tr_keys)).sum())
    return hits, len(te_hashes), round(hits / len(te_hashes) * 100, 2)


def main():
    t0 = time.time()
    print("=" * 84)
    print("  EXPERIMENT 3: CAPTURE-DISJOINT SPLIT + DEDICATED VALIDATION TUNING")
    print("=" * 84)

    df_raw = pd.read_parquet(IN_PARQUET)
    for col in ("proto", "conn_state", "label", "detailed-label", "scenario_tag"):
        if col in df_raw.columns and str(df_raw[col].dtype) == "category":
            df_raw[col] = df_raw[col].astype(str)
    all_tags = sorted(df_raw["scenario_tag"].astype(str).unique())
    train_tags = [t for t in all_tags if t not in TEST_CAPTURES and t not in VAL_CAPTURES]
    assert len(train_tags) == 13 and len(VAL_CAPTURES) == 4 and len(TEST_CAPTURES) == 6
    assert set(train_tags).isdisjoint(VAL_CAPTURES)
    assert set(train_tags).isdisjoint(TEST_CAPTURES)
    assert set(VAL_CAPTURES).isdisjoint(TEST_CAPTURES)

    df = df_raw[~df_raw["is_hygiene_noise"].values].reset_index(drop=True)
    tr_df = df[df["scenario_tag"].astype(str).isin(train_tags)].reset_index(drop=True)
    va_df = df[df["scenario_tag"].astype(str).isin(VAL_CAPTURES)].reset_index(drop=True)
    te_df = df[df["scenario_tag"].astype(str).isin(TEST_CAPTURES)].reset_index(drop=True)

    print(f"[*] Train (13 captures): {len(tr_df):,} rows (Mal={int(binary_label(tr_df['label']).sum()):,}, Ben={int((binary_label(tr_df['label'])==0).sum()):,})")
    print(f"[*] Val   ( 4 captures): {len(va_df):,} rows (Mal={int(binary_label(va_df['label']).sum()):,}, Ben={int((binary_label(va_df['label'])==0).sum()):,})")
    print(f"[*] Test  ( 6 captures): {len(te_df):,} rows (Mal={int(binary_label(te_df['label']).sum()):,}, Ben={int((binary_label(te_df['label'])==0).sum()):,})")

    # Fit encoder strictly on Train captures
    oe = OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1)
    oe.fit(clean_categorical_frame(tr_df)[CATEGORICAL_FEATURES])

    X_tr = extract_features(tr_df, oe)
    y_tr = binary_label(tr_df["label"]).values
    X_va = extract_features(va_df, oe)
    y_va = binary_label(va_df["label"]).values
    X_te = extract_features(te_df, oe)
    y_te = binary_label(te_df["label"]).values

    # Check exact 12-feature overlap (fast hash-based)
    ov_hits, ov_tot, ov_pct = compute_exact_overlap(tr_df, te_df, ALL_FEATURES)
    print(f"[*] Capture-Disjoint 12-feature overlap (Test in Train): {ov_hits:,}/{ov_tot:,} ({ov_pct:.2f}%)  [vs 83.89% random split]")

    # Validation hyperparameter & threshold sweep
    grid = []
    for max_depth in (5, 7):
        for col in (0.5, 0.7):
            for reg_l2 in (5.0, 20.0):
                grid.append({"max_depth": max_depth, "colsample_bytree": col, "reg_lambda": reg_l2})
    taus = [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9]

    sweep_rows = []
    best_entry = None
    best_clf = None
    print("\n[*] Sweeping LightGBM grid strictly on VALIDATION captures...")
    for params in grid:
        clf = lgb.LGBMClassifier(
            n_estimators=250,
            num_leaves=min(31, 2 ** params["max_depth"] - 1),
            learning_rate=0.08,
            max_depth=params["max_depth"],
            colsample_bytree=params["colsample_bytree"],
            reg_lambda=params["reg_lambda"],
            random_state=SEED,
            n_jobs=-1,
            verbose=-1,
        )
        clf.fit(X_tr, y_tr)
        va_prob = clf.predict_proba(X_va)[:, 1]
        va_roc = round(float(roc_auc_score(y_va, va_prob)), 6)
        va_pr = round(float(average_precision_score(y_va, va_prob)), 6)

        best_tau_for_p = None
        for tau in taus:
            m = bin_metrics(y_va, va_prob, tau=tau)
            row = {**params, "tau": tau, "val_roc_auc": va_roc, "val_pr_auc": va_pr,
                   "val_recall_pct": m["recall_pct"], "val_tnr_pct": m["tnr_pct"],
                   "val_fpr_pct": m["fpr_pct"], "val_f1_pct": m["f1_pct"],
                   "val_balanced_acc_pct": m["balanced_acc_pct"]}
            sweep_rows.append(row)
            # Criterion: maximize balanced accuracy subject to val FPR <= 5.0%
            eligible = m["fpr_pct"] <= 5.0
            key = (1 if eligible else 0, m["balanced_acc_pct"], m["f1_pct"])
            if best_tau_for_p is None or key > best_tau_for_p[0]:
                best_tau_for_p = (key, row)
            if best_entry is None or key > best_entry[0]:
                best_entry = (key, row)
                best_clf = clf
        r_b = best_tau_for_p[1]
        print(f"  depth={params['max_depth']} col={params['colsample_bytree']} L2={params['reg_lambda']:<4} -> best tau={r_b['tau']} | Val BalAcc={r_b['val_balanced_acc_pct']:.2f}% | Rec={r_b['val_recall_pct']:.2f}% | FPR={r_b['val_fpr_pct']:.2f}% | ROC={va_roc:.4f}")

    best_cfg = best_entry[1]
    best_tau = best_cfg["tau"]
    print(f"\n[+] FROZEN from Validation: depth={best_cfg['max_depth']}, col={best_cfg['colsample_bytree']}, L2={best_cfg['reg_lambda']}, tau*={best_tau} (Val BalAcc={best_cfg['val_balanced_acc_pct']:.2f}%, Val FPR={best_cfg['val_fpr_pct']:.2f}%)")

    # Evaluate ONCE on frozen held-out Test captures
    te_prob = best_clf.predict_proba(X_te)[:, 1]
    te_at_05 = bin_metrics(y_te, te_prob, tau=0.5)
    te_at_star = bin_metrics(y_te, te_prob, tau=best_tau)
    print("\n=== HELD-OUT TEST CAPTURES (6 CAPTURES, ZERO OVERLAP) ===")
    print(f"  At default tau=0.50: Acc={te_at_05['accuracy_pct']:.2f}% | F1={te_at_05['f1_pct']:.2f}% | Rec={te_at_05['recall_pct']:.2f}% | FPR={te_at_05['fpr_pct']:.2f}% | TNR={te_at_05['tnr_pct']:.2f}% | ROC={te_at_05['roc_auc']:.4f} | PR={te_at_05['pr_auc']:.4f}")
    print(f"  At tuned   tau={best_tau:.2f}: Acc={te_at_star['accuracy_pct']:.2f}% | F1={te_at_star['f1_pct']:.2f}% | Rec={te_at_star['recall_pct']:.2f}% | FPR={te_at_star['fpr_pct']:.2f}% | TNR={te_at_star['tnr_pct']:.2f}% | ROC={te_at_star['roc_auc']:.4f} | PR={te_at_star['pr_auc']:.4f}")

    # Per-class binary Recall/TNR on Test captures
    te_cls = vectorize_attack_classes(te_df, default="Other_Malicious")
    per_class_bin = []
    for cname in MULTICLASS_LABELS:
        m = (te_cls == cname).values
        n = int(m.sum())
        if n == 0:
            continue
        p05 = (te_prob[m] >= 0.5).astype(int)
        ps = (te_prob[m] >= best_tau).astype(int)
        if cname == "Benign":
            r05 = float((p05 == 0).mean() * 100)
            rs = float((ps == 0).mean() * 100)
            mtype = "TNR"
            ok05, oks = int((p05 == 0).sum()), int((ps == 0).sum())
        else:
            r05 = float((p05 == 1).mean() * 100)
            rs = float((ps == 1).mean() * 100)
            mtype = "Recall"
            ok05, oks = int((p05 == 1).sum()), int((ps == 1).sum())
        per_class_bin.append({
            "class": cname, "metric": mtype, "n_test": n,
            "correct_05": ok05, "rate_05_pct": round(r05, 2),
            "correct_tuned": oks, "rate_tuned_pct": round(rs, 2),
        })
        print(f"    {cname:<18} (N={n:>7,}) | {mtype} @0.50: {r05:>6.2f}% | @tau*: {rs:>6.2f}%")

    # Also evaluate per-capture on Test
    per_capture = []
    for cap in TEST_CAPTURES:
        m = (te_df["scenario_tag"].astype(str) == cap).values
        yt = y_te[m]
        yp05 = (te_prob[m] >= 0.5).astype(int)
        yps = (te_prob[m] >= best_tau).astype(int)
        tn05, fp05, fn05, tp05 = confusion_matrix(yt, yp05, labels=[0, 1]).ravel()
        tns, fps, fns, tps = confusion_matrix(yt, yps, labels=[0, 1]).ravel()
        per_capture.append({
            "capture": cap, "n": int(m.sum()),
            "mal": int((yt == 1).sum()), "ben": int((yt == 0).sum()),
            "rec_05_pct": round(float(tp05 / (tp05 + fn05) * 100), 2) if (tp05 + fn05) else None,
            "fpr_05_pct": round(float(fp05 / (fp05 + tn05) * 100), 2) if (fp05 + tn05) else None,
            "rec_tuned_pct": round(float(tps / (tps + fns) * 100), 2) if (tps + fns) else None,
            "fpr_tuned_pct": round(float(fps / (fps + tns) * 100), 2) if (fps + tns) else None,
        })

    # 7-class Multiclass LightGBM on the exact same capture-disjoint split
    print("\n[*] Training 7-class Multiclass LightGBM on Capture-Disjoint split...")
    tr_cls = vectorize_attack_classes(tr_df, default="Other_Malicious")
    tr_m = (tr_cls != "Other_Malicious").values
    te_m = (te_cls != "Other_Malicious").values
    le = LabelEncoder().fit(MULTICLASS_LABELS)
    ym_tr = le.transform(tr_cls[tr_m])
    ym_te = le.transform(te_cls[te_m])
    cc = pd.Series(ym_tr).value_counts().to_dict()
    sw = np.array([len(ym_tr) / (len(MULTICLASS_LABELS) * cc[y]) for y in ym_tr], dtype=np.float32)
    clf_m = lgb.LGBMClassifier(
        n_estimators=100, max_depth=6, learning_rate=0.1,
        random_state=SEED, n_jobs=-1, verbose=-1,
        objective="multiclass", num_class=len(MULTICLASS_LABELS),
    )
    clf_m.fit(X_tr[tr_m], ym_tr, sample_weight=sw)
    ym_pred = clf_m.predict(X_te[te_m])
    m_acc = round(float(accuracy_score(ym_te, ym_pred) * 100), 2)
    m_macro = round(float(f1_score(ym_te, ym_pred, average="macro", zero_division=0) * 100), 2)
    m_per_cls = {}
    for cname in MULTICLASS_LABELS:
        idx = int(le.transform([cname])[0])
        mask_c = (ym_te == idx)
        if mask_c.sum() > 0:
            rec_c = float((ym_pred[mask_c] == idx).mean() * 100)
            f1_c = float(f1_score(ym_te == idx, ym_pred == idx, zero_division=0) * 100)
            m_per_cls[cname] = {"n_test": int(mask_c.sum()), "recall_pct": round(rec_c, 2), "f1_pct": round(f1_c, 2)}
    print(f"  Multiclass 7-class Capture-Disjoint: Acc={m_acc:.2f}% | Macro F1={m_macro:.2f}%")

    # Also test canonical random-split model? We record the known canonical random 80/20 metrics for comparison.
    out = {
        "timestamp": datetime.now().isoformat(),
        "seed": SEED,
        "split_captures": {"train": train_tags, "validation": VAL_CAPTURES, "test": TEST_CAPTURES},
        "split_sizes": {"train": int(len(tr_df)), "validation": int(len(va_df)), "test": int(len(te_df))},
        "exact_12feat_overlap_test_in_train": {"hits": ov_hits, "total": ov_tot, "pct": ov_pct},
        "validation_selected_config": best_cfg,
        "validation_sweep_count": len(sweep_rows),
        "validation_sweep_top10": sorted(sweep_rows, key=lambda r: (1 if r["val_fpr_pct"] <= 5.0 else 0, r["val_balanced_acc_pct"], r["val_f1_pct"]), reverse=True)[:10],
        "test_binary_at_050": te_at_05,
        "test_binary_at_tuned_tau": te_at_star,
        "test_per_class_binary": per_class_bin,
        "test_per_capture": per_capture,
        "test_multiclass_7": {"accuracy_pct": m_acc, "macro_f1_pct": m_macro, "per_class": m_per_cls},
        "random_80_20_reference": {
            "overlap_12feat_pct": 83.89,
            "accuracy_pct": 99.99,
            "f1_pct": 99.9954,
            "fpr_pct": 0.14,
            "multiclass_macro_f1_pct": 98.59,
        },
        "elapsed_s": round(time.time() - t0, 2),
    }
    os.makedirs(os.path.dirname(OUT_JSON), exist_ok=True)
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)

    # Chart: Left = Per-class Capture-Disjoint Recall/TNR (@0.50 vs @tau*); Right = Overall Random 80/20 vs Capture-Disjoint
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.8, 5.0), dpi=300)
    for ax in (ax1, ax2):
        ax.set_facecolor("white")
        ax.grid(axis="x", linestyle="--", alpha=0.35, color="#94a3b8")

    c_labels = [f"{r['class']}\n(N={r['n_test']:,})" for r in per_class_bin]
    r05 = [r["rate_05_pct"] for r in per_class_bin]
    rst = [r["rate_tuned_pct"] for r in per_class_bin]
    y = np.arange(len(c_labels))
    h = 0.36
    b1 = ax1.barh(y - h/2, r05, h, label="Ngưỡng 0,50", color="#1e3a8a", edgecolor="#0f172a", linewidth=0.5)
    b2 = ax1.barh(y + h/2, rst, h, label=f"Ngưỡng tau*={best_tau}", color="#0d9488", edgecolor="#0f172a", linewidth=0.5)
    for bars in (b1, b2):
        for bar in bars:
            w = bar.get_width()
            ax1.text(w + 1.2 if w < 85 else w - 1.5, bar.get_y() + bar.get_height()/2, f"{w:.1f}%",
                     va="center", ha="left" if w < 85 else "right", fontsize=7.8, fontweight="bold",
                     color="#0f172a" if w < 85 else "white")
    ax1.set_yticks(y); ax1.set_yticklabels(c_labels, fontsize=8.5, fontweight="bold")
    ax1.invert_yaxis(); ax1.set_xlim(0, 112)
    ax1.set_xlabel("Recall / TNR trên 6 capture Test độc lập (%)", fontsize=9.5, fontweight="bold")
    ax1.set_title("Kết quả từng lớp (Capture-Disjoint)", fontsize=10.8, fontweight="bold", pad=10)
    ax1.legend(frameon=False, fontsize=8.5, loc="lower right")

    cmp_labels = ["Trùng 12 cột\n(Train ∩ Test)", "Accuracy\nnhị phân", "F1-Score\nnhị phân", "FPR\n(thấp hơn tốt)", "Macro F1\n(7 lớp)"]
    rand_vals = [83.89, 99.99, 99.995, 0.14, 98.59]
    disj_vals = [ov_pct, te_at_star["accuracy_pct"], te_at_star["f1_pct"], te_at_star["fpr_pct"], m_macro]
    yc = np.arange(len(cmp_labels))
    bc1 = ax2.barh(yc - h/2, rand_vals, h, label="Chia ngẫu nhiên 80/20", color="#94a3b8", edgecolor="#0f172a", linewidth=0.5)
    bc2 = ax2.barh(yc + h/2, disj_vals, h, label=f"Capture-Disjoint (tau*={best_tau})", color="#dc2626", edgecolor="#0f172a", linewidth=0.5)
    for bars in (bc1, bc2):
        for bar in bars:
            w = bar.get_width()
            ax2.text(w + 1.2 if w < 85 else w - 1.5, bar.get_y() + bar.get_height()/2, f"{w:.2f}%",
                     va="center", ha="left" if w < 85 else "right", fontsize=7.8, fontweight="bold",
                     color="#0f172a" if w < 85 else "white")
    ax2.set_yticks(yc); ax2.set_yticklabels(cmp_labels, fontsize=8.8, fontweight="bold")
    ax2.invert_yaxis(); ax2.set_xlim(0, 114)
    ax2.set_xlabel("Phần trăm (%)", fontsize=9.5, fontweight="bold")
    ax2.set_title("So sánh Random 80/20 vs Capture-Disjoint", fontsize=10.8, fontweight="bold", pad=10)
    ax2.legend(frameon=False, fontsize=8.5, loc="lower right")

    fig.suptitle("THÍ NGHIỆM 3: CHIA CAPTURE-DISJOINT (13 TRAIN / 4 VAL / 6 TEST) + CHỈNH THAM SỐ TRÊN VALIDATION", fontsize=11.2, fontweight="bold", y=1.02)
    plt.tight_layout()
    plt.savefig(OUT_PNG, dpi=300, facecolor="white", bbox_inches="tight")
    plt.close()
    print(f"[+] Saved JSON: {OUT_JSON}")
    print(f"[+] Saved PNG:  {OUT_PNG}")


if __name__ == "__main__":
    main()
