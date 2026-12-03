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


class SingleColOrdinalWrapper:
    """Wrapper cho từng cột danh mục để tương thích với các module gọi le.classes_ và le.transform."""
    def __init__(self, categories, unknown_value=-1):
        self.classes_ = np.array(categories)
        self.categories_ = np.array(categories)
        self.unknown_value = unknown_value
        self._map = {val: idx for idx, val in enumerate(categories)}

    def transform(self, values):
        return np.array([self._map.get(str(v), self.unknown_value) for v in values], dtype=np.float32)


def extract_features(df: pd.DataFrame, ordinal_encoder, scaler=None):
    """Chuẩn hóa 9 cột số học & 3 cột phân loại bằng encoder đã fit sẵn trên Train (chống leak & drift)."""
    num_raw = np.zeros((len(df), len(NUMERIC_FEATURES)), dtype=np.float32)
    for i, col in enumerate(NUMERIC_FEATURES):
        if col in df.columns:
            num_raw[:, i] = pd.to_numeric(df[col], errors='coerce').fillna(0.0).values.astype(np.float32)

    cat_df = pd.DataFrame(index=df.index)
    for col in CATEGORICAL_FEATURES:
        if col in df.columns:
            cat_df[col] = df[col].fillna('UNKNOWN').astype(str).replace({'-': 'UNKNOWN', '(empty)': 'UNKNOWN', '': 'UNKNOWN'})
        else:
            cat_df[col] = 'UNKNOWN'

    cat_enc = ordinal_encoder.transform(cat_df[CATEGORICAL_FEATURES]).astype(np.float32)
    X_tree = np.hstack([num_raw, cat_enc]).astype(np.float32)
    if scaler is None:
        return X_tree
    num_scaled = scaler.transform(num_raw).astype(np.float32)
    return X_tree, np.hstack([num_scaled, cat_enc]).astype(np.float32)

