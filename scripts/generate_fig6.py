# -*- coding: utf-8 -*-
"""
Regenerate report_assets/fig6_confusion_matrix.png directly from the canonical test set predictions
of iot_nids_bundle.joblib (1,139,259 rows).
"""

import os
import sys
import joblib
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import seaborn as sns
from sklearn.metrics import confusion_matrix, accuracy_score, precision_score, recall_score, f1_score

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)
BUNDLE_PATH = os.path.join(BASE_DIR, "iot_nids_bundle.joblib")
TEST_CSV = os.path.join(BASE_DIR, "test_set.csv")
OUT_FIG = os.path.join(BASE_DIR, "report_assets", "fig6_confusion_matrix.png")

NUMERIC_FEATURES = [
    'id.orig_p', 'id.resp_p', 'duration', 'orig_bytes', 'resp_bytes',
    'orig_pkts', 'orig_ip_bytes', 'resp_pkts', 'resp_ip_bytes'
]
CATEGORICAL_FEATURES = ['proto', 'conn_state', 'history']
ALL_FEATURES = NUMERIC_FEATURES + CATEGORICAL_FEATURES


def generate_fig6():
    bundle = joblib.load(BUNDLE_PATH)
    model = bundle["model"]
    oe = bundle["ordinal_encoder"]

    test_df = pd.read_csv(TEST_CSV, usecols=ALL_FEATURES + ['label'], low_memory=False)
    y_true = (test_df['label'].astype(str).str.lower().str.contains('malicious')).astype(int).values

    num = np.zeros((len(test_df), len(NUMERIC_FEATURES)), dtype=np.float32)
    for i, c in enumerate(NUMERIC_FEATURES):
        s = test_df[c].replace('-', 0).replace('(empty)', 0)
        num[:, i] = pd.to_numeric(s, errors='coerce').fillna(0.0).values.astype(np.float32)
    cat = pd.DataFrame(index=test_df.index)
    for c in CATEGORICAL_FEATURES:
        cat[c] = test_df[c].replace('-', 'UNKNOWN').replace('(empty)', 'UNKNOWN').astype(str)
    X_test = np.hstack([num, oe.transform(cat[CATEGORICAL_FEATURES]).astype(np.float32)]).astype(np.float32)

    y_pred = model.predict(X_test)
    cm = confusion_matrix(y_true, y_pred, labels=[0, 1])
    tn, fp, fn, tp = cm.ravel()
    acc = accuracy_score(y_true, y_pred) * 100.0
    prec = precision_score(y_true, y_pred) * 100.0
    rec = recall_score(y_true, y_pred) * 100.0
    f1 = f1_score(y_true, y_pred) * 100.0
    fpr = fp / (fp + tn) * 100.0

    print(f"[+] Canonical CM on 1,139,259 test flows: TN={tn:,}, FP={fp:,} (FPR={fpr:.2f}%), FN={fn:,}, TP={tp:,}, Acc={acc:.4f}%, F1={f1:.4f}%")

    labels = np.array([
        [f"TN = {tn:,}\n({tn/(tn+fp)*100:.2f}%)", f"FP = {fp:,}\n(FPR = {fpr:.2f}%)"],
        [f"FN = {fn:,}\n(FNR = {fn/(fn+tp)*100:.4f}%)", f"TP = {tp:,}\n(Recall = {rec:.4f}%)"]
    ])

    plt.style.use('default')
    fig, ax = plt.subplots(figsize=(8.2, 6.2), dpi=300)
    sns.heatmap(
        cm, annot=labels, fmt='', cmap='Blues', cbar=True, ax=ax,
        xticklabels=['Benign (0)', 'Malicious (1)'],
        yticklabels=['Benign (0)', 'Malicious (1)'],
        annot_kws={"size": 11, "weight": "bold"},
        linewidths=1.0, linecolor='#1e293b'
    )
    ax.set_xlabel('Nhãn Dự đoán (Predicted Label)', fontsize=11, fontweight='bold', labelpad=10)
    ax.set_ylabel('Nhãn Thực tế (True Label)', fontsize=11, fontweight='bold', labelpad=10)
    ax.set_title(
        f"MA TRẬN NHẦM LẪN LIGHTGBM CANONICAL TRÊN 1.139.259 LUỒNG TEST\n"
        f"(Acc = {acc:.2f}% | Precision = {prec:.2f}% | Recall = {rec:.4f}% | F1 = {f1:.4f}% | FPR = {fpr:.2f}%)",
        fontsize=11, fontweight='bold', pad=14, color='#0f172a'
    )
    plt.tight_layout()
    plt.savefig(OUT_FIG, dpi=300, facecolor='white', bbox_inches='tight')
    plt.close()
    print(f"[+] Đã xuất: {OUT_FIG}")


if __name__ == "__main__":
    generate_fig6()
