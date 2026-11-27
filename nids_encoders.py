# -*- coding: utf-8 -*-
"""
Shared Encoders and Feature Wrappers for IoT Botnet NIDS
"""

import numpy as np

class SingleColOrdinalWrapper:
    """Wrapper cho từng cột danh mục để tương thích với các module gọi le.classes_ và le.transform."""
    def __init__(self, categories, unknown_value=-1):
        self.classes_ = np.array(categories)
        self.categories_ = np.array(categories)
        self.unknown_value = unknown_value
        self._map = {val: idx for idx, val in enumerate(categories)}

    def transform(self, values):
        return np.array([self._map.get(str(v), self.unknown_value) for v in values], dtype=np.float32)

