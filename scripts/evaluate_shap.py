# -*- coding: utf-8 -*-
"""
SHAP Feature Contribution Script using LightGBM Native TreeSHAP (pred_contrib=True)
- Mặc định: lấy mẫu phân tầng ngẫu nhiên 10,000 luồng từ toàn bộ split Test hiện hành
  và xuất biểu đồ fig24_shap_summary.png cùng shap_feature_importance.csv.
- Mở rộng:
  - --sample-csv <path>: chạy cục bộ trên tệp CSV mẫu (vd: sample_test_data/sample_test_flows_5000.csv)
    khi chưa có dữ liệu Parquet/CSV lớn (bị .gitignore).
  - --beeswarm: xuất thêm biểu đồ phân bố dấu SHAP (fig24b_shap_beeswarm.png) thuần Matplotlib.
  - --multiclass: giải mã TreeSHAP cho từng lớp hành vi trong iot_nids_multiclass_bundle.joblib
    (xuất shap_multiclass_importance.csv & fig24c_shap_multiclass_heatmap.png).
  - --output-dir <dir>: ghi kết quả sang thư mục riêng (tránh ghi đè artifact chuẩn khi test mẫu).
"""

import argparse
import os
import sys
import joblib
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from sklearn.model_selection import train_test_split

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)
from nids_encoders import ALL_FEATURES, binary_label, extract_features, load_active_split

BUNDLE_PATH = os.path.join(BASE_DIR, "iot_nids_bundle.joblib")
MULTICLASS_BUNDLE_PATH = os.path.join(BASE_DIR, "iot_nids_multiclass_bundle.joblib")
ASSETS_DIR = os.path.join(BASE_DIR, "report_assets")
OUTPUT_FIG = os.path.join(ASSETS_DIR, "fig24_shap_summary.png")
OUTPUT_CSV = os.path.join(BASE_DIR, "shap_feature_importance.csv")
DEFAULT_MULTICLASS_LABELS = [
    "Benign", "PortScan", "DDoS", "Okiru", "C&C (Generic)", "Attack/BruteForce", "Torii (C&C)"
]


def load_shap_sample(sample_size: int = 10000, sample_csv: str = None):
    """Nạp mẫu phân tầng từ split Test chuẩn hoặc từ tệp CSV mẫu cục bộ."""
    usecols = ALL_FEATURES + ['label']
    if sample_csv:
        if not os.path.exists(sample_csv):
            raise FileNotFoundError(f"Không tìm thấy tệp mẫu CSV: {sample_csv}")
        print(f"[*] Nạp dữ liệu mẫu cục bộ từ: {sample_csv}")
        avail = set(pd.read_csv(sample_csv, nrows=0).columns)
        cols = [c for c in usecols if c in avail]
        full_test_df = pd.read_csv(sample_csv, usecols=cols, low_memory=False)
    else:
        print(f"[*] Nạp tập Test hiện hành để lấy mẫu phân tầng {sample_size:,} dòng...")
        full_test_df = load_active_split("test", usecols=usecols, base_dir=BASE_DIR)

    if sample_size <= 0 or sample_size >= len(full_test_df):
        return full_test_df.copy()

    y_all = binary_label(full_test_df['label']).values
    class_counts = np.bincount(y_all)
    can_stratify = len(class_counts) >= 2 and np.all(class_counts >= 2)
    _, test_df = train_test_split(
        full_test_df,
        test_size=sample_size,
        random_state=42,
        stratify=y_all if can_stratify else None,
    )
    return test_df.copy()


def _resolve_class_names(bundle: dict, n_classes: int):
    for key in ("classes", "class_names", "target_names"):
        val = bundle.get(key)
        if val is not None and len(val) == n_classes:
            return [str(v) for v in val]
    label_encoder = bundle.get("label_encoder")
    if label_encoder is not None and hasattr(label_encoder, "classes_") and len(label_encoder.classes_) == n_classes:
        return [str(v) for v in label_encoder.classes_]
    if n_classes == len(DEFAULT_MULTICLASS_LABELS):
        return list(DEFAULT_MULTICLASS_LABELS)
    return [f"Class_{i}" for i in range(n_classes)]


def compute_multiclass_shap_matrix(contribs: np.ndarray, n_features: int, n_classes: int) -> np.ndarray:
    """Chuyển đổi mảng pred_contrib=True của LightGBM multiclass về shape (n_classes, n_features) Mean |SHAP|."""
    expected_cols = n_classes * (n_features + 1)
    arr = np.asarray(contribs)
    if arr.ndim == 2 and arr.shape[1] == expected_cols:
        reshaped = arr.reshape(arr.shape[0], n_classes, n_features + 1)
        shap_only = reshaped[:, :, :-1]
        return np.mean(np.abs(shap_only), axis=0)
    if arr.ndim == 3 and arr.shape[1:] == (n_classes, n_features + 1):
        return np.mean(np.abs(arr[:, :, :-1]), axis=0)
    raise ValueError(
        f"Unexpected multiclass pred_contrib shape {arr.shape}; expected (*, {expected_cols})"
    )


def plot_binary_beeswarm(shap_values: np.ndarray, X_sample: np.ndarray, features: list, out_path: str):
    """Vẽ biểu đồ phân bố dấu SHAP (beeswarm rút gọn) bằng Matplotlib thuần."""
    mean_abs = np.mean(np.abs(shap_values), axis=0)
    order = np.argsort(mean_abs)  # bottom = least important, top = most important
    rng = np.random.default_rng(42)

    fig, ax = plt.subplots(figsize=(10.0, 6.5), dpi=300)
    max_pts = min(1500, shap_values.shape[0])
    if shap_values.shape[0] > max_pts:
        idx = rng.choice(shap_values.shape[0], size=max_pts, replace=False)
    else:
        idx = np.arange(shap_values.shape[0])

    cmap = plt.cm.coolwarm
    scatter = None
    for y_pos, feat_idx in enumerate(order):
        sv = shap_values[idx, feat_idx]
        fv = X_sample[idx, feat_idx].astype(np.float64)
        p5, p95 = np.percentile(fv, [5, 95])
        if p95 > p5:
            fv_norm = np.clip((fv - p5) / (p95 - p5), 0.0, 1.0)
        else:
            fv_norm = np.full_like(fv, 0.5)
        jitter = rng.uniform(-0.26, 0.26, size=len(sv))
        scatter = ax.scatter(
            sv, y_pos + jitter, c=fv_norm, cmap=cmap, vmin=0.0, vmax=1.0,
            s=9, alpha=0.65, edgecolors='none', rasterized=True
        )

    ax.axvline(0.0, color='#334155', linestyle='--', linewidth=1.0)
    ax.set_yticks(np.arange(len(order)))
    ax.set_yticklabels([features[i] for i in order], fontsize=9.5, fontweight='bold')
    ax.set_xlabel('SHAP Value (âm → Benign | dương → Malicious)', fontsize=10.5, fontweight='bold')
    ax.set_title('PHÂN BỐ DẤU NATIVE TREESHAP (BINARY LIGHTGBM)', fontsize=11.5, fontweight='bold')
    ax.grid(axis='x', linestyle='--', alpha=0.35)
    if scatter is not None:
        cbar = plt.colorbar(scatter, ax=ax, pad=0.02)
        cbar.set_label('Giá trị đặc trưng (chuẩn hóa phân vị 5%–95%)', fontsize=9)

    plt.tight_layout()
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    plt.savefig(out_path, dpi=300, facecolor='white', bbox_inches='tight')
    plt.close()
    print(f"[+] Đã xuất biểu đồ SHAP Beeswarm vào: {out_path}")


def run_multiclass_shap(
    test_df: pd.DataFrame,
    mc_bundle_path: str = MULTICLASS_BUNDLE_PATH,
    out_csv: str = None,
    out_fig: str = None,
):
    """Tính Native TreeSHAP theo từng lớp cho mô hình LightGBM Multiclass."""
    if not os.path.exists(mc_bundle_path):
        raise FileNotFoundError(f"Không tìm thấy multiclass bundle: {mc_bundle_path}")

    mc_bundle = joblib.load(mc_bundle_path)
    mc_model = mc_bundle["model"]
    mc_encoder = mc_bundle["ordinal_encoder"]
    features = list(mc_bundle["features"])
    X_sample = extract_features(test_df, mc_encoder)

    print("[*] Đang tính toán Multiclass TreeSHAP contributions (pred_contrib=True)...")
    contribs = mc_model.booster_.predict(X_sample, pred_contrib=True)
    n_classes = int(getattr(mc_model, "n_classes_", contribs.shape[1] // (len(features) + 1)))
    class_names = _resolve_class_names(mc_bundle, n_classes)

    mean_abs_matrix = compute_multiclass_shap_matrix(contribs, len(features), n_classes)
    df_mc = pd.DataFrame(mean_abs_matrix, index=class_names, columns=features)
    df_mc.index.name = "Class"

    if out_csv:
        os.makedirs(os.path.dirname(out_csv), exist_ok=True)
        df_mc.to_csv(out_csv)
        print(f"[+] Đã lưu Multiclass SHAP CSV vào: {out_csv}")

    if out_fig:
        fig, ax = plt.subplots(figsize=(11.5, max(4.8, 0.72 * n_classes + 2.0)), dpi=300)
        im = ax.imshow(mean_abs_matrix, aspect='auto', cmap='YlGnBu')
        ax.set_xticks(np.arange(len(features)))
        ax.set_xticklabels(features, rotation=32, ha='right', fontsize=9.5, fontweight='bold')
        ax.set_yticks(np.arange(len(class_names)))
        ax.set_yticklabels(class_names, fontsize=9.5, fontweight='bold')
        ax.set_title(
            f'NATIVE TREESHAP MEAN |SHAP| THEO {n_classes} LỚP HÀNH VI (MULTICLASS LIGHTGBM)',
            fontsize=11.5, fontweight='bold', pad=12
        )
        vmax = float(np.max(mean_abs_matrix)) if mean_abs_matrix.size else 1.0
        for r in range(n_classes):
            for c in range(len(features)):
                val = mean_abs_matrix[r, c]
                txt_color = 'white' if val > 0.55 * vmax else '#0f172a'
                ax.text(c, r, f'{val:.2f}', ha='center', va='center', fontsize=7.5, color=txt_color, fontweight='bold')
        cbar = plt.colorbar(im, ax=ax, pad=0.02)
        cbar.set_label('Mean |SHAP| (log-odds)', fontsize=9.5)
        plt.tight_layout()
        os.makedirs(os.path.dirname(out_fig), exist_ok=True)
        plt.savefig(out_fig, dpi=300, facecolor='white', bbox_inches='tight')
        plt.close()
        print(f"[+] Đã xuất biểu đồ Multiclass SHAP Heatmap vào: {out_fig}")

    return df_mc


def run_shap_analysis(
    sample_size: int = 10000,
    sample_csv: str = None,
    beeswarm: bool = False,
    multiclass: bool = False,
    output_dir: str = None,
):
    print("=" * 84)
    print(f"  MỤC 4: NATIVE TREESHAP (STRATIFIED {sample_size:,} SAMPLE)")
    print("=" * 84)

    assert os.path.exists(BUNDLE_PATH), f"Không tìm thấy bundle: {BUNDLE_PATH}"
    bundle = joblib.load(BUNDLE_PATH)
    model = bundle["model"]
    ordinal_encoder = bundle["ordinal_encoder"]
    features = bundle["features"]

    test_df = load_shap_sample(sample_size=sample_size, sample_csv=sample_csv)
    X_sample = extract_features(test_df, ordinal_encoder)

    if output_dir:
        out_csv = os.path.join(output_dir, "shap_feature_importance.csv")
        out_fig = os.path.join(output_dir, "fig24_shap_summary.png")
        out_beeswarm = os.path.join(output_dir, "fig24b_shap_beeswarm.png")
        out_mc_csv = os.path.join(output_dir, "shap_multiclass_importance.csv")
        out_mc_fig = os.path.join(output_dir, "fig24c_shap_multiclass_heatmap.png")
        os.makedirs(output_dir, exist_ok=True)
    else:
        out_csv = OUTPUT_CSV
        out_fig = OUTPUT_FIG
        out_beeswarm = os.path.join(ASSETS_DIR, "fig24b_shap_beeswarm.png")
        out_mc_csv = os.path.join(BASE_DIR, "shap_multiclass_importance.csv")
        out_mc_fig = os.path.join(ASSETS_DIR, "fig24c_shap_multiclass_heatmap.png")

    booster = model.booster_
    print(f"[*] Đang tính toán TreeSHAP contributions (pred_contrib=True) trên {len(test_df):,} mẫu...")
    contribs = booster.predict(X_sample, pred_contrib=True)
    shap_values = contribs[:, :-1]

    mean_abs_shap = np.mean(np.abs(shap_values), axis=0)
    sorted_idx = np.argsort(mean_abs_shap)[::-1]

    sorted_features = [features[i] for i in sorted_idx]
    sorted_shap = mean_abs_shap[sorted_idx]

    shap_df = pd.DataFrame({
        "Feature": sorted_features,
        "Mean_Abs_SHAP": [float(v) for v in sorted_shap]
    })
    shap_df.to_csv(out_csv, index=False)
    print(f"[+] Đã lưu SHAP values vào: {out_csv}")

    print("\n[+] Xếp hạng đặc trưng theo Mean Absolute SHAP Value:")
    for f, s in zip(sorted_features, sorted_shap):
        print(f"    - {f:<18}: {s:.6f}")

    plt.style.use('default')
    fig, ax = plt.subplots(figsize=(9.5, 6), dpi=300)

    y_pos = np.arange(len(sorted_features))
    colors = plt.cm.Blues(np.linspace(0.4, 0.9, len(sorted_features)))[::-1]

    bars = ax.barh(y_pos, sorted_shap[::-1], align='center', color=colors, edgecolor='#0f172a', linewidth=0.5, height=0.65)
    ax.set_yticks(y_pos)
    ax.set_yticklabels(sorted_features[::-1], fontsize=10, fontweight='bold')
    ax.set_xlabel('Mean Absolute SHAP Value (|SHAP| - Mức độ ảnh hưởng trung bình đến log-odds)', fontsize=10.5, fontweight='bold')
    ax.set_title(f'GIẢI THÍCH ĐẶC TRƯNG MÔ HÌNH VỚI NATIVE TREESHAP ({len(test_df):,} MẪU PHÂN TẦNG)', fontsize=11.5, fontweight='bold')
    ax.set_xlim(0, float(max(sorted_shap)) * 1.15)
    ax.grid(axis='x', linestyle='--', alpha=0.45)

    for bar in bars:
        width = bar.get_width()
        ax.annotate(
            f'{width:.4f}',
            xy=(width, bar.get_y() + bar.get_height() / 2),
            xytext=(5, 0), textcoords="offset points",
            ha='left', va='center', fontsize=8.5, fontweight='bold', color='#1e3a8a'
        )

    plt.tight_layout()
    os.makedirs(os.path.dirname(out_fig), exist_ok=True)
    plt.savefig(out_fig, dpi=300, facecolor='white', bbox_inches='tight')
    plt.close()
    print(f"[+] Đã xuất biểu đồ SHAP Summary vào: {out_fig}")

    if beeswarm:
        plot_binary_beeswarm(shap_values, X_sample, list(features), out_beeswarm)

    if multiclass:
        run_multiclass_shap(test_df, out_csv=out_mc_csv, out_fig=out_mc_fig)

    return shap_df


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Native TreeSHAP analyzer for IoT-NIDS LightGBM models")
    parser.add_argument("--sample-size", type=int, default=10000, help="Số lượng mẫu phân tầng (mặc định: 10000)")
    parser.add_argument("--sample-csv", type=str, default=None, help="Đường dẫn tệp CSV mẫu cục bộ thay cho split Test đầy đủ")
    parser.add_argument("--beeswarm", action="store_true", help="Xuất thêm biểu đồ beeswarm thể hiện dấu SHAP")
    parser.add_argument("--multiclass", action="store_true", help="Tính thêm TreeSHAP cho mô hình Multiclass")
    parser.add_argument("--output-dir", type=str, default=None, help="Thư mục xuất kết quả tùy chọn")
    args = parser.parse_args()

    run_shap_analysis(
        sample_size=args.sample_size,
        sample_csv=args.sample_csv,
        beeswarm=args.beeswarm,
        multiclass=args.multiclass,
        output_dir=args.output_dir,
    )
