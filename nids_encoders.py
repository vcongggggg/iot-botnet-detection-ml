# -*- coding: utf-8 -*-
"""
Shared Encoders and Feature Wrappers for IoT Botnet NIDS
"""

import numpy as np
import pandas as pd

NUMERIC_FEATURES = [
    'id.orig_p', 'id.resp_p', 'duration', 'orig_bytes', 'resp_bytes',
    'orig_pkts', 'orig_ip_bytes', 'resp_pkts', 'resp_ip_bytes'
]
CATEGORICAL_FEATURES = ['proto', 'conn_state', 'history']
ALL_FEATURES = NUMERIC_FEATURES + CATEGORICAL_FEATURES
ZEEK_COLUMNS = [
    'ts', 'uid', 'id.orig_h', 'id.orig_p', 'id.resp_h', 'id.resp_p',
    'proto', 'service', 'duration', 'orig_bytes', 'resp_bytes',
    'conn_state', 'local_orig', 'local_resp', 'missed_bytes', 'history',
    'orig_pkts', 'orig_ip_bytes', 'resp_pkts', 'resp_ip_bytes',
    'tunnel_parents', 'label', 'detailed-label'
]

_MISSING_CAT_MAP = {'-': 'UNKNOWN', '(empty)': 'UNKNOWN', '': 'UNKNOWN'}


def binary_label(label_input):
    """Unified binary label rule: 1 iff 'malicious' in lower(val), else 0 (NaN/unknown -> 0)."""
    if isinstance(label_input, pd.Series):
        return (
            label_input.fillna('')
            .astype(str)
            .str.lower()
            .str.contains('malicious', regex=False)
            .astype(np.int8)
        )
    if label_input is None or (isinstance(label_input, float) and np.isnan(label_input)):
        return 0
    return 1 if 'malicious' in str(label_input).lower() else 0


def clean_numeric_matrix(df: pd.DataFrame) -> np.ndarray:
    """Coerce 9 numeric flow columns to float32 with NaN/errors -> 0.0.
    Non-finite values (inf from '1e999', -inf) also become 0.0
    (ponytail round-2 #16)."""
    num_raw = np.zeros((len(df), len(NUMERIC_FEATURES)), dtype=np.float32)
    for i, col in enumerate(NUMERIC_FEATURES):
        if col in df.columns:
            vals = pd.to_numeric(df[col], errors='coerce').to_numpy(dtype=np.float64)
            num_raw[:, i] = np.nan_to_num(vals, nan=0.0, posinf=0.0, neginf=0.0).astype(np.float32)
    return num_raw


def clean_categorical_frame(df: pd.DataFrame) -> pd.DataFrame:
    """Normalize 3 categorical columns uniformly for train fit and inference transform."""
    cat_df = pd.DataFrame(index=df.index)
    for col in CATEGORICAL_FEATURES:
        if col in df.columns:
            cat_df[col] = df[col].fillna('UNKNOWN').astype(str).replace(_MISSING_CAT_MAP)
        else:
            cat_df[col] = 'UNKNOWN'
    return cat_df


def get_binary_model_specs(n_jobs: int = -1):
    """Canonical hyperparameters for the 5 binary benchmark models across training & ROC scripts."""
    from sklearn.linear_model import LogisticRegression
    from sklearn.tree import DecisionTreeClassifier
    from sklearn.ensemble import RandomForestClassifier
    import xgboost as xgb
    import lightgbm as lgb

    return {
        "Logistic Regression": {
            "model": LogisticRegression(max_iter=200, random_state=42),
            "scaled": True,
            "color": "#1f77b4",
        },
        "Decision Tree": {
            "model": DecisionTreeClassifier(max_depth=12, random_state=42),
            "scaled": False,
            "color": "#ff7f0e",
        },
        "Random Forest": {
            "model": RandomForestClassifier(n_estimators=25, max_depth=12, n_jobs=n_jobs, random_state=42),
            "scaled": False,
            "color": "#2ca02c",
        },
        "XGBoost": {
            "model": xgb.XGBClassifier(
                n_estimators=100, max_depth=6, learning_rate=0.1,
                eval_metric='logloss', random_state=42, n_jobs=n_jobs, tree_method='hist',
            ),
            "scaled": False,
            "color": "#9467bd",
        },
        "LightGBM": {
            "model": lgb.LGBMClassifier(
                n_estimators=250, max_depth=7, num_leaves=31, learning_rate=0.08,
                colsample_bytree=0.7, reg_lambda=5.0, random_state=42, n_jobs=n_jobs, verbose=-1,
            ),
            "scaled": False,
            "color": "#d62728",
        },
    }


class SingleColOrdinalWrapper:
    """Wrapper cho từng cột danh mục để tương thích với các module gọi le.classes_ và le.transform."""
    def __init__(self, categories, unknown_value=-1):
        self.classes_ = np.array(categories)
        self.categories_ = np.array(categories)
        self.unknown_value = unknown_value
        self._map = {val: idx for idx, val in enumerate(categories)}

    def transform(self, values):
        return np.array([self._map.get(str(v), self.unknown_value) for v in values], dtype=np.float32)


def load_active_split(split: str = "train", usecols=None, base_dir: str = None):
    """Load 23-scenario Parquet split when present, else legacy 11-scenario CSV split."""
    import os
    root = base_dir or os.path.dirname(os.path.abspath(__file__))
    pq_name = "train_23s.parquet" if split == "train" else "test_23s.parquet"
    pq_path = os.path.join(root, "data_23s", pq_name)
    if os.path.exists(pq_path):
        if usecols is not None:
            import pyarrow.parquet as pq
            avail = set(pq.read_schema(pq_path).names)
            cols = [c for c in usecols if c in avail]
            return pd.read_parquet(pq_path, columns=cols)
        return pd.read_parquet(pq_path)

    csv_name = "train_set.csv" if split == "train" else "test_set.csv"
    csv_path = os.path.join(root, csv_name)
    if usecols is not None:
        avail = set(pd.read_csv(csv_path, nrows=0).columns)
        cols = [c for c in usecols if c in avail]
        return pd.read_csv(csv_path, usecols=cols, low_memory=False)
    return pd.read_csv(csv_path, low_memory=False)


def extract_features(df: pd.DataFrame, ordinal_encoder, scaler=None):
    """Chuẩn hóa 9 cột số học & 3 cột phân loại bằng encoder đã fit sẵn trên Train (chống leak & drift)."""
    num_raw = clean_numeric_matrix(df)
    cat_df = clean_categorical_frame(df)
    cat_enc = ordinal_encoder.transform(cat_df[CATEGORICAL_FEATURES]).astype(np.float32)
    X_tree = np.hstack([num_raw, cat_enc]).astype(np.float32)
    if scaler is None:
        return X_tree
    num_scaled = scaler.transform(num_raw).astype(np.float32)
    return X_tree, np.hstack([num_scaled, cat_enc]).astype(np.float32)

