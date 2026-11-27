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
import subprocess
from datetime import datetime
import joblib
import numpy as np
import pandas as pd
from sklearn.preprocessing import OrdinalEncoder, StandardScaler, LabelEncoder
from sklearn.metrics import (
    accuracy_score, precision_score, recall_score, f1_score,
    classification_report, confusion_matrix
)
from sklearn.linear_model import LogisticRegression
from sklearn.tree import DecisionTreeClassifier
from sklearn.ensemble import RandomForestClassifier
import xgboost as xgb
import lightgbm as lgb


# 12 chuẩn đặc trưng hành vi luồng mạng (loại bỏ hoàn toàn các định danh tĩnh)
NUMERIC_FEATURES = [
    'id.orig_p', 'id.resp_p', 'duration', 'orig_bytes', 'resp_bytes',
    'orig_pkts', 'orig_ip_bytes', 'resp_pkts', 'resp_ip_bytes'
]
CATEGORICAL_FEATURES = ['proto', 'conn_state', 'history']
ALL_FEATURES = NUMERIC_FEATURES + CATEGORICAL_FEATURES

MULTICLASS_LABELS = ['Benign', 'PortScan', 'DDoS', 'C&C (Generic)', 'Attack/BruteForce', 'Torii (C&C)']


class SingleColOrdinalWrapper:
    """Wrapper cho từng cột danh mục để tương thích với các module gọi le.classes_ và le.transform."""
    def __init__(self, categories, unknown_value=-1):
        self.classes_ = np.array(categories)
        self.categories_ = np.array(categories)
        self.unknown_value = unknown_value
        self._map = {val: idx for idx, val in enumerate(categories)}

    def transform(self, values):
        return np.array([self._map.get(str(v), self.unknown_value) for v in values], dtype=np.float32)


def vectorize_attack_classes(df: pd.DataFrame) -> pd.Series:
    """Gán 6 lớp hành vi mạng chuẩn xác từ label, detailed-label và scenario_tag."""
    lbl = df['label'].astype(str).str.lower()
    det = df['detailed-label'].astype(str) if 'detailed-label' in df.columns else pd.Series('', index=df.index)
    tag = df['scenario_tag'].astype(str) if 'scenario_tag' in df.columns else pd.Series('', index=df.index)

    is_benign = lbl.str.contains('benign') | (det == '-')
    is_torii = (~is_benign) & (tag.str.contains('Torii', case=False) | det.str.contains('Torii', case=False))
    is_cnc = (~is_benign) & (~is_torii) & (det.str.contains('C&C', case=False) | tag.str.contains('C&C', case=False))
    is_ddos = (~is_benign) & (~is_torii) & (~is_cnc) & det.str.contains('DDoS', case=False)
    is_portscan = (~is_benign) & (~is_torii) & (~is_cnc) & (~is_ddos) & det.str.contains('PortScan', case=False)
    is_attack = (~is_benign) & (~is_torii) & (~is_cnc) & (~is_ddos) & (~is_portscan) & det.str.contains('Attack', case=False)

    conditions = [is_benign, is_torii, is_cnc, is_ddos, is_portscan, is_attack]
    choices = ['Benign', 'Torii (C&C)', 'C&C (Generic)', 'DDoS', 'PortScan', 'Attack/BruteForce']
    return pd.Series(np.select(conditions, choices, default='Other_Malicious'), index=df.index)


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

    # 1. Làm sạch cột số học
    X_train_num_raw = np.zeros((len(train_df), len(NUMERIC_FEATURES)), dtype=np.float32)
    X_test_num_raw = np.zeros((len(test_df), len(NUMERIC_FEATURES)), dtype=np.float32)

    for i, col in enumerate(NUMERIC_FEATURES):
        if col in train_df.columns:
            s_tr = train_df[col].replace('-', 0).replace('(empty)', 0)
            X_train_num_raw[:, i] = pd.to_numeric(s_tr, errors='coerce').fillna(0.0).values.astype(np.float32)
        if col in test_df.columns:
            s_te = test_df[col].replace('-', 0).replace('(empty)', 0)
            X_test_num_raw[:, i] = pd.to_numeric(s_te, errors='coerce').fillna(0.0).values.astype(np.float32)

    # 2. Fit StandardScaler CHỈ trên 9 cột số học Train
    scaler = StandardScaler()
    X_train_num_scaled = scaler.fit_transform(X_train_num_raw).astype(np.float32)
    X_test_num_scaled = scaler.transform(X_test_num_raw).astype(np.float32)

    assert scaler.mean_.shape == (9,), f"Scaler shape must be (9,), got {scaler.mean_.shape}"
    print(f"[+] StandardScaler fit thành công trên đúng 9 cột số học: shape={scaler.mean_.shape}")

    # 3. Fit OrdinalEncoder CHỈ trên Train
    train_cat_df = pd.DataFrame(index=train_df.index)
    test_cat_df = pd.DataFrame(index=test_df.index)
    for col in CATEGORICAL_FEATURES:
        train_cat_df[col] = train_df[col].replace('-', 'UNKNOWN').replace('(empty)', 'UNKNOWN').astype(str)
        test_cat_df[col] = test_df[col].replace('-', 'UNKNOWN').replace('(empty)', 'UNKNOWN').astype(str)

    ordinal_encoder = OrdinalEncoder(handle_unknown='use_encoded_value', unknown_value=-1)
    X_train_cat_enc = ordinal_encoder.fit_transform(train_cat_df[CATEGORICAL_FEATURES]).astype(np.float32)
    X_test_cat_enc = ordinal_encoder.transform(test_cat_df[CATEGORICAL_FEATURES]).astype(np.float32)

    # Tạo dictionary wrapper tương thích từng cột
    encoder_dict = {}
    for idx, col in enumerate(CATEGORICAL_FEATURES):
        cats = list(ordinal_encoder.categories_[idx])
        encoder_dict[col] = SingleColOrdinalWrapper(cats, unknown_value=-1)

    print(f"[+] OrdinalEncoder fit thành công trên Train (handle_unknown='use_encoded_value', unknown_value=-1)")
    for col, enc in encoder_dict.items():
        print(f"    - {col}: {len(enc.classes_)} categories")

    # 4. Tạo ma trận đặc trưng cho các mô hình
    # Mô hình cây nhận [raw_9, encoded_3]
    X_train_tree = np.hstack([X_train_num_raw, X_train_cat_enc]).astype(np.float32)
    X_test_tree = np.hstack([X_test_num_raw, X_test_cat_enc]).astype(np.float32)

    # Mô hình tuyến tính nhận [scaled_9, encoded_3]
    X_train_scaled = np.hstack([X_train_num_scaled, X_train_cat_enc]).astype(np.float32)
    X_test_scaled = np.hstack([X_test_num_scaled, X_test_cat_enc]).astype(np.float32)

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

    models = {
        "Logistic Regression": {
            "model": LogisticRegression(max_iter=200, random_state=42),
            "X_train": X_tr_scl,
            "X_test": X_te_scl
        },
        "Decision Tree": {
            "model": DecisionTreeClassifier(max_depth=12, random_state=42),
            "X_train": X_tr_tree,
            "X_test": X_te_tree
        },
        "Random Forest": {
            "model": RandomForestClassifier(n_estimators=25, max_depth=12, n_jobs=-1, random_state=42),
            "X_train": X_tr_tree,
            "X_test": X_te_tree
        },
        "XGBoost": {
            "model": xgb.XGBClassifier(
                n_estimators=100, max_depth=6, learning_rate=0.1,
                eval_metric='logloss', random_state=42, n_jobs=-1, tree_method='hist'
            ),
            "X_train": X_tr_tree,
            "X_test": X_te_tree
        },
        "LightGBM": {
            "model": lgb.LGBMClassifier(
                n_estimators=100, max_depth=6, learning_rate=0.1,
                random_state=42, n_jobs=-1, verbose=-1
            ),
            "X_train": X_tr_tree,
            "X_test": X_te_tree
        }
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
        infer_time = time.time() - t1

        acc = accuracy_score(y_test, y_pred)
        prec = precision_score(y_test, y_pred, average='binary', zero_division=0)
        rec = recall_score(y_test, y_pred, average='binary', zero_division=0)
        f1 = f1_score(y_test, y_pred, average='binary', zero_division=0)

        results.append({
            "Model": name,
            "Accuracy": acc,
            "Precision": prec,
            "Recall": rec,
            "F1-Score": f1,
            "Train_Time_s": train_time,
            "Inference_Time_s": infer_time
        })
        trained_models[name] = clf

        print(f"{name:<22} | {acc*100:>8.2f}% | {prec*100:>8.2f}% | {rec*100:>8.2f}% | {f1*100:>8.2f}% | {train_time:>8.2f}s")

    print("=" * 84)
    return pd.DataFrame(results), trained_models


def train_multiclass_model(X_tr_tree, X_te_tree, train_df, test_df):
    """Huấn luyện mô hình Multiclass LightGBM 6 lớp với trọng số mẫu cân bằng."""
    print("\n" + "=" * 84)
    print(" HUẤN LUYỆN MÔ HÌNH MULTICLASS LIGHTGBM (6 LỚP HÀNH VI)")
    print("=" * 84)

    train_classes = vectorize_attack_classes(train_df)
    test_classes = vectorize_attack_classes(test_df)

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

    print("[*] Phân bố nhãn huấn luyện 6 lớp:")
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
    print(f"[+] Đánh giá Multiclass trên Test Set (1.14M): Accuracy={acc*100:.2f}%, Macro F1={macro_f1*100:.2f}%")

    return clf_multi, target_encoder, acc, macro_f1


def main():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    train_path = os.path.join(base_dir, "train_set.csv")
    test_path = os.path.join(base_dir, "test_set.csv")

    print("=" * 80)
    print(" CANONICAL RETRAINING PIPELINE - OPTION A (FULL 6 PHASES)")
    print("=" * 80)

    train_df = load_dataset(train_path)
    test_df = load_dataset(test_path)

    # Chuẩn bị ma trận đặc trưng
    (
        X_tr_tree, X_te_tree,
        X_tr_scl, X_te_scl,
        scaler, ordinal_encoder, encoder_dict
    ) = prepare_features(train_df, test_df)

    # Nhãn nhị phân
    y_train_bin = (train_df['label'].astype(str).str.lower().str.contains('malicious')).astype(int).values
    y_test_bin = (test_df['label'].astype(str).str.lower().str.contains('malicious')).astype(int).values

    print(f"\n[+] Phân bố nhãn Train: Benign={np.sum(y_train_bin==0):,}, Malicious={np.sum(y_train_bin==1):,}")
    print(f"[+] Phân bố nhãn Test:  Benign={np.sum(y_test_bin==0):,}, Malicious={np.sum(y_test_bin==1):,}")

    # Huấn luyện đối sánh 5 mô hình nhị phân
    results_df, trained_models = train_binary_benchmark(
        X_tr_tree, X_te_tree, X_tr_scl, X_te_scl, y_train_bin, y_test_bin
    )

    # Lưu kết quả benchmark chuẩn mới
    bench_path = os.path.join(base_dir, "benchmark_results.csv")
    results_df.to_csv(bench_path, index=False)
    print(f"\n[+] Đã lưu benchmark_results.csv mới vào: {bench_path}")

    # Huấn luyện Multiclass Model
    clf_multi, target_encoder, multi_acc, multi_f1 = train_multiclass_model(
        X_tr_tree, X_te_tree, train_df, test_df
    )

    # Chuẩn bị Provenance Metadata
    git_head = get_git_head(base_dir)
    provenance = {
        "option": "A",
        "pipeline_version": "V2.1-Canonical",
        "train_rows": len(train_df),
        "test_rows": len(test_df),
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
        "class_names": MULTICLASS_LABELS,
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
