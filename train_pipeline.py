# -*- coding: utf-8 -*-
"""
Canonical Machine Learning Training Pipeline for IoT Botnet NIDS
Dataset: Stratosphere IoT-23 (Zeek conn.log format)
Option A: Canonical Retrain with 100% Anti-Leakage Pipeline

Design Principles:
1. Zero Data Leakage:
   - OrdinalEncoder(handle_unknown='use_encoded_value', unknown_value=-1) fit ONLY on Train (4,557,036 flows).
   - StandardScaler fit ONLY on the 9 numeric features of Train (scaler.mean_.shape == (9,)).
   - No fitting on Test set (1,139,259 flows).
2. Input Formats:
   - Logistic Regression receives [scaled_9, encoded_3] as np.float32.
   - Tree-based models (DT, RF, XGBoost, LightGBM) receive [raw_9, encoded_3] as np.float32.
3. Dual Production Bundles:
   - iot_nids_bundle.joblib (Binary Classifier)
   - iot_nids_multiclass_bundle.joblib (Multiclass 6-class Classifier with balanced sample_weights)
4. Full Provenance Metadata embedded in both bundles.
"""

import os
import sys
import time
import argparse
import subprocess
from datetime import datetime
import joblib
import numpy as np
import pandas as pd
from sklearn.preprocessing import OrdinalEncoder, StandardScaler, LabelEncoder
from sklearn.metrics import (
    accuracy_score, precision_score, recall_score, f1_score,
    roc_auc_score, average_precision_score, confusion_matrix,
)
import lightgbm as lgb
from nids_encoders import (
    SingleColOrdinalWrapper, NUMERIC_FEATURES, CATEGORICAL_FEATURES, ALL_FEATURES,
    binary_label, clean_numeric_matrix, clean_categorical_frame,
    extract_features, get_binary_model_specs,
)

MULTICLASS_LABELS = ['Benign', 'PortScan', 'DDoS', 'Okiru', 'C&C (Generic)', 'Attack/BruteForce', 'Torii (C&C)']


def vectorize_attack_classes(df: pd.DataFrame, default: str = 'Other_Malicious', log_counts: bool = False) -> pd.Series:
    """Gán 7 lớp hành vi mạng chuẩn xác từ label, detailed-label và scenario_tag."""
    lbl = df['label'].fillna('').astype(str).str.lower()
    det = df['detailed-label'].fillna('').astype(str) if 'detailed-label' in df.columns else pd.Series('', index=df.index)
    tag = df['scenario_tag'].fillna('').astype(str) if 'scenario_tag' in df.columns else pd.Series('', index=df.index)

    is_benign = (~lbl.str.contains('malicious', regex=False)) & (lbl.str.contains('benign', regex=False) | (det == '-'))
    is_torii = (~is_benign) & (tag.str.contains('Torii|Capture-20-1|Capture-21-1', case=False) | det.str.contains('Torii', case=False))
    is_okiru = (~is_benign) & (~is_torii) & det.str.contains('Okiru', case=False)
    is_cnc = (~is_benign) & (~is_torii) & (~is_okiru) & (
        det.str.contains('C&C', case=False)
        | det.str.contains('FileDownload', case=False)
        | tag.str.contains('C&C|Capture-42-1|Capture-44-1', case=False)
    )
    is_ddos = (~is_benign) & (~is_torii) & (~is_okiru) & (~is_cnc) & det.str.contains('DDoS', case=False)
    is_portscan = (~is_benign) & (~is_torii) & (~is_okiru) & (~is_cnc) & (~is_ddos) & det.str.contains('PortScan', case=False)
    is_attack = (~is_benign) & (~is_torii) & (~is_okiru) & (~is_cnc) & (~is_ddos) & (~is_portscan) & det.str.contains('Attack', case=False)

    conditions = [is_benign, is_torii, is_okiru, is_cnc, is_ddos, is_portscan, is_attack]
    choices = ['Benign', 'Torii (C&C)', 'Okiru', 'C&C (Generic)', 'DDoS', 'PortScan', 'Attack/BruteForce']
    mapped = pd.Series(np.select(conditions, choices, default=default), index=df.index)
    if log_counts:
        counts = mapped.value_counts(dropna=False).to_dict()
        print("[*] Per-rule multiclass mapping counts:")
        for k, v in counts.items():
            print(f"    - {k:<20}: {v:>10,}")
    return mapped


def get_git_head(base_dir: str) -> str:
    try:
        res = subprocess.run(["git", "rev-parse", "HEAD"], cwd=base_dir, capture_output=True, text=True, check=True)
        return res.stdout.strip()
    except Exception:
        return "unknown"


def load_dataset(file_path: str, max_rows: int = None) -> pd.DataFrame:
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"Không tìm thấy file: {file_path}")
    print(f"[*] Đang nạp dữ liệu từ: {file_path}...")
    t0 = time.time()
    if file_path.lower().endswith(".parquet"):
        df = pd.read_parquet(file_path)
        if max_rows is not None:
            df = df.iloc[:max_rows].copy()
    else:
        df = pd.read_csv(file_path, nrows=max_rows, low_memory=False)
    print(f"[+] Đã nạp {len(df):,} dòng trong {time.time() - t0:.2f}s.")
    return df


def prepare_features(train_df: pd.DataFrame, test_df: pd.DataFrame):
    """
    Tiền xử lý đặc trưng chuẩn Anti-Leakage:
    - Làm sạch missing '-' và '(empty)'
    - Fit OrdinalEncoder CHỈ trên train_df[CATEGORICAL_FEATURES]
    - Fit StandardScaler CHỈ trên train_df[NUMERIC_FEATURES]
    """
    print("\n[*] Tiền xử lý dữ liệu chuẩn Anti-Leakage...")

    # 1. Làm sạch cột số học trên Train bằng helper chuẩn hóa chung
    X_train_num_raw = clean_numeric_matrix(train_df)

    # 2. Fit StandardScaler CHỈ trên 9 cột số học Train
    scaler = StandardScaler()
    X_train_num_scaled = scaler.fit_transform(X_train_num_raw).astype(np.float32)

    assert scaler.mean_.shape == (9,), f"Scaler shape must be (9,), got {scaler.mean_.shape}"
    print(f"[+] StandardScaler fit thành công trên đúng 9 cột số học: shape={scaler.mean_.shape}")

    # 3. Fit OrdinalEncoder CHỈ trên Train qua đúng helper làm sạch của inference
    train_cat_df = clean_categorical_frame(train_df)

    ordinal_encoder = OrdinalEncoder(handle_unknown='use_encoded_value', unknown_value=-1)
    X_train_cat_enc = ordinal_encoder.fit_transform(train_cat_df[CATEGORICAL_FEATURES]).astype(np.float32)

    # Tạo dictionary wrapper tương thích từng cột
    encoder_dict = {}
    for idx, col in enumerate(CATEGORICAL_FEATURES):
        cats = list(ordinal_encoder.categories_[idx])
        encoder_dict[col] = SingleColOrdinalWrapper(cats, unknown_value=-1)

    print(f"[+] OrdinalEncoder fit thành công trên Train (handle_unknown='use_encoded_value', unknown_value=-1)")
    for col, enc in encoder_dict.items():
        print(f"    - {col}: {len(enc.classes_)} categories")

    # 4. Tạo ma trận đặc trưng cho Train (tree / scaled) và Test qua helper chuẩn hóa
    X_train_tree = np.hstack([X_train_num_raw, X_train_cat_enc]).astype(np.float32)
    X_train_scaled = np.hstack([X_train_num_scaled, X_train_cat_enc]).astype(np.float32)
    X_test_tree, X_test_scaled = extract_features(test_df, ordinal_encoder, scaler=scaler)

    return (
        X_train_tree, X_test_tree,
        X_train_scaled, X_test_scaled,
        scaler, ordinal_encoder, encoder_dict
    )


def train_binary_benchmark(X_tr_tree, X_te_tree, X_tr_scl, X_te_scl, y_train, y_test):
    """Huấn luyện và đối sánh 5 mô hình ML nhị phân trên toàn bộ dữ liệu Train & Test."""
    print("\n" + "=" * 84)
    print(" BẮT ĐẦU HUẤN LUYỆN ĐỐI SÁNH 5 THUẬT TOÁN MACHINE LEARNING NHỊ PHÂN")
    print("=" * 84)

    specs = get_binary_model_specs(n_jobs=-1)
    models = {
        name: {
            "model": spec["model"],
            "X_train": X_tr_scl if spec["scaled"] else X_tr_tree,
            "X_test": X_te_scl if spec["scaled"] else X_te_tree,
        }
        for name, spec in specs.items()
    }

    results = []
    trained_models = {}

    print(f"{'MÔ HÌNH':<22} | {'ACCURACY':<10} | {'PRECISION':<10} | {'RECALL':<10} | {'F1-SCORE':<10} | {'TRAIN TIME':<10}")
    print("-" * 84)

    for name, cfg in models.items():
        clf = cfg["model"]
        X_tr = cfg["X_train"]
        X_te = cfg["X_test"]

        t0 = time.time()
        clf.fit(X_tr, y_train)
        train_time = time.time() - t0

        t1 = time.time()
        y_pred = clf.predict(X_te)
        y_prob = clf.predict_proba(X_te)[:, 1]
        infer_time = time.time() - t1

        acc = accuracy_score(y_test, y_pred)
        prec = precision_score(y_test, y_pred, average='binary', zero_division=0)
        rec = recall_score(y_test, y_pred, average='binary', zero_division=0)
        f1 = f1_score(y_test, y_pred, average='binary', zero_division=0)
        roc_auc = roc_auc_score(y_test, y_prob)
        pr_auc = average_precision_score(y_test, y_prob)
        tn, fp, fn, tp = confusion_matrix(y_test, y_pred, labels=[0, 1]).ravel()
        fpr = fp / (fp + tn) if (fp + tn) > 0 else 0.0

        results.append({
            "Model": name,
            "Accuracy": acc,
            "Precision": prec,
            "Recall": rec,
            "F1-Score": f1,
            "ROC_AUC": roc_auc,
            "PR_AUC": pr_auc,
            "FPR": fpr,
            "TN": int(tn),
            "FP": int(fp),
            "FN": int(fn),
            "TP": int(tp),
            "Train_Time_s": train_time,
            "Inference_Time_s": infer_time
        })
        trained_models[name] = clf

        print(f"{name:<22} | {acc*100:>8.2f}% | {prec*100:>8.2f}% | {rec*100:>8.2f}% | {f1*100:>8.2f}% | {train_time:>8.2f}s")

    print("=" * 84)
    return pd.DataFrame(results), trained_models


def train_multiclass_model(X_tr_tree, X_te_tree, train_df, test_df):
    """Huấn luyện mô hình Multiclass LightGBM với trọng số mẫu cân bằng."""
    n_classes = len(MULTICLASS_LABELS)
    print("\n" + "=" * 84)
    print(f" HUẤN LUYỆN MÔ HÌNH MULTICLASS LIGHTGBM ({n_classes} LỚP HÀNH VI)")
    print("=" * 84)

    train_classes = vectorize_attack_classes(train_df, default='Other_Malicious', log_counts=True)
    test_classes = vectorize_attack_classes(test_df, default='Other_Malicious', log_counts=True)
    tr_mask = (train_classes != 'Other_Malicious').values
    te_mask = (test_classes != 'Other_Malicious').values
    X_tr_tree = X_tr_tree[tr_mask]
    X_te_tree = X_te_tree[te_mask]
    train_classes = train_classes[tr_mask]
    test_classes = test_classes[te_mask]

    target_encoder = LabelEncoder()
    target_encoder.fit(MULTICLASS_LABELS)

    y_train_m = target_encoder.transform(train_classes)
    y_test_m = target_encoder.transform(test_classes)

    # Tính trọng số nghịch đảo tần suất để học được lớp hiếm (Torii 28 mẫu, Attack 6.2k mẫu)
    class_counts = pd.Series(y_train_m).value_counts().to_dict()
    total_samples = len(y_train_m)
    n_classes = len(MULTICLASS_LABELS)
    class_weights = {cls: total_samples / (n_classes * count) for cls, count in class_counts.items()}
    sample_weight = np.array([class_weights[y] for y in y_train_m], dtype=np.float32)

    print(f"[*] Phân bố nhãn huấn luyện {n_classes} lớp:")
    for cls_name in MULTICLASS_LABELS:
        idx = target_encoder.transform([cls_name])[0]
        cnt = class_counts.get(idx, 0)
        wt = class_weights.get(idx, 1.0)
        print(f"    - {cls_name:<20}: {cnt:>10,} dòng (weight={wt:.4f})")

    clf_multi = lgb.LGBMClassifier(
        n_estimators=100, max_depth=6, learning_rate=0.1,
        random_state=42, n_jobs=-1, verbose=-1,
        objective='multiclass', num_class=n_classes
    )

    t0 = time.time()
    clf_multi.fit(X_tr_tree, y_train_m, sample_weight=sample_weight)
    train_time = time.time() - t0
    print(f"[+] Huấn luyện xong Multiclass LightGBM trong {train_time:.2f}s.")

    y_pred_m = clf_multi.predict(X_te_tree)
    macro_f1 = f1_score(y_test_m, y_pred_m, average='macro', zero_division=0)
    acc = accuracy_score(y_test_m, y_pred_m)
    print(f"[+] Đánh giá Multiclass trên Test Set ({len(y_test_m):,}): Accuracy={acc*100:.2f}%, Macro F1={macro_f1*100:.2f}%")

    return clf_multi, target_encoder, acc, macro_f1


def main():
    parser = argparse.ArgumentParser(description="Canonical ML Training Pipeline for IoT Botnet NIDS")
    parser.add_argument("--dataset-mode", choices=["23s", "11s"], default="23s", help="23s (Parquet 23 scenarios) hoac 11s (CSV 11 scenarios)")
    args = parser.parse_args()

    base_dir = os.path.dirname(os.path.abspath(__file__))
    if args.dataset_mode == "23s":
        train_path = os.path.join(base_dir, "data_23s", "train_23s.parquet")
        test_path = os.path.join(base_dir, "data_23s", "test_23s.parquet")
    else:
        train_path = os.path.join(base_dir, "train_set.csv")
        test_path = os.path.join(base_dir, "test_set.csv")

    print("=" * 80)
    print(f" CANONICAL RETRAINING PIPELINE - MODE={args.dataset_mode.upper()}")
    print("=" * 80)

    train_df = load_dataset(train_path)
    test_df = load_dataset(test_path)

    # Chuẩn bị ma trận đặc trưng
    (
        X_tr_tree, X_te_tree,
        X_tr_scl, X_te_scl,
        scaler, ordinal_encoder, encoder_dict
    ) = prepare_features(train_df, test_df)

    # Nhãn nhị phân thống nhất qua helper chung
    y_train_bin = binary_label(train_df['label']).values
    y_test_bin = binary_label(test_df['label']).values

    print(f"\n[+] Phân bố nhãn Train: Benign={np.sum(y_train_bin==0):,}, Malicious={np.sum(y_train_bin==1):,}")
    print(f"[+] Phân bố nhãn Test:  Benign={np.sum(y_test_bin==0):,}, Malicious={np.sum(y_test_bin==1):,}")

    # Huấn luyện đối sánh 5 mô hình nhị phân
    results_df, trained_models = train_binary_benchmark(
        X_tr_tree, X_te_tree, X_tr_scl, X_te_scl, y_train_bin, y_test_bin
    )

    # Lưu kết quả benchmark & roc_auc chuẩn mới
    bench_path = os.path.join(base_dir, "benchmark_results.csv")
    results_df.to_csv(bench_path, index=False)
    print(f"\n[+] Đã lưu benchmark_results.csv mới vào: {bench_path}")

    roc_path = os.path.join(base_dir, "roc_auc_results.csv")
    results_df[["Model", "ROC_AUC", "PR_AUC"]].to_csv(roc_path, index=False)
    print(f"[+] Đã lưu roc_auc_results.csv mới vào: {roc_path}")

    # Huấn luyện Multiclass Model
    clf_multi, target_encoder, multi_acc, multi_f1 = train_multiclass_model(
        X_tr_tree, X_te_tree, train_df, test_df
    )

    # Chuẩn bị Provenance Metadata
    lgb_row = results_df[results_df["Model"] == "LightGBM"].iloc[0]
    n_scens = int(train_df["scenario_tag"].nunique()) if "scenario_tag" in train_df.columns else (23 if args.dataset_mode == "23s" else 11)
    git_head = get_git_head(base_dir)
    provenance = {
        "option": "B-23s-Hygiene" if args.dataset_mode == "23s" else "A",
        "dataset_mode": args.dataset_mode,
        "num_scenarios": n_scens,
        "pipeline_version": "V2.2-23Scenarios" if args.dataset_mode == "23s" else "V2.1-Canonical",
        "train_rows": len(train_df),
        "test_rows": len(test_df),
        "binary_accuracy": float(lgb_row["Accuracy"]),
        "binary_f1": float(lgb_row["F1-Score"]),
        "binary_fpr": float(lgb_row["FPR"]),
        "multiclass_accuracy": float(multi_acc),
        "multiclass_macro_f1": float(multi_f1),
        "hygiene_rule": "Drop (Capture-35-1 & Capture-43-1 TCP Port 23 S0 Benign); keep Capture-33-1" if args.dataset_mode == "23s" else "None",
        "encoder_type": 'OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1)',
        "scaler_shape": list(scaler.mean_.shape),
        "git_head": git_head,
        "timestamp": datetime.now().isoformat()
    }

    # Đóng gói Binary Bundle (iot_nids_bundle.joblib)
    binary_bundle_path = os.path.join(base_dir, "iot_nids_bundle.joblib")
    binary_bundle = {
        "model": trained_models["LightGBM"],
        "encoders": encoder_dict,
        "ordinal_encoder": ordinal_encoder,
        "scaler": scaler,
        "features": ALL_FEATURES,
        "numeric_cols": NUMERIC_FEATURES,
        "categorical_cols": CATEGORICAL_FEATURES,
        "provenance": provenance
    }
    joblib.dump(binary_bundle, binary_bundle_path)
    print(f"[+] Đã đóng gói và lưu iot_nids_bundle.joblib mới (SHA cập nhật)!")

    # Đóng gói Multiclass Bundle (iot_nids_multiclass_bundle.joblib)
    multi_bundle_path = os.path.join(base_dir, "iot_nids_multiclass_bundle.joblib")
    multi_bundle = {
        "model": clf_multi,
        "target_encoder": target_encoder,
        "class_names": [str(c) for c in target_encoder.classes_],
        "encoders": encoder_dict,
        "ordinal_encoder": ordinal_encoder,
        "scaler": scaler,
        "features": ALL_FEATURES,
        "numeric_cols": NUMERIC_FEATURES,
        "categorical_cols": CATEGORICAL_FEATURES,
        "accuracy": multi_acc,
        "macro_f1": multi_f1,
        "provenance": provenance
    }
    joblib.dump(multi_bundle, multi_bundle_path)
    print(f"[+] Đã đóng gói và lưu iot_nids_multiclass_bundle.joblib mới!")

    # Lưu cache 5 mô hình benchmark phục vụ ROC/PR tránh retrain dư thừa (#18)
    models_dir = os.path.join(base_dir, "models")
    os.makedirs(models_dir, exist_ok=True)
    cache_path = os.path.join(models_dir, "binary_benchmark_cache.joblib")
    joblib.dump({"models": trained_models, "provenance": provenance}, cache_path)
    print(f"[+] Đã lưu cache 5 mô hình nhị phân tại: {cache_path}")

    # Xóa tệp legacy iot_nids_lightgbm.joblib
    legacy_bundle = os.path.join(base_dir, "iot_nids_lightgbm.joblib")
    if os.path.exists(legacy_bundle):
        os.remove(legacy_bundle)
        print(f"[+] Đã xóa tệp legacy không còn sử dụng: {legacy_bundle}")

    print("\n" + "=" * 80)
    print(" HOÀN THÀNH 100% PHASE 1: RETRAIN CANONICAL MODEL & PACKAGING")
    print("=" * 80)


if __name__ == "__main__":
    main()
