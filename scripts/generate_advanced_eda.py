# -*- coding: utf-8 -*-
"""
Script sinh 6 biểu đồ phân tích EDA chuyên sâu (fig17 - fig22) phục vụ Báo cáo & Slide
Chạy trực tiếp trên dữ liệu thật (train_set.csv & test_set.csv) với lấy mẫu phân tầng / toàn tập.

Danh mục 6 biểu đồ:
1. fig17_correlation_mi_eda.png: Lấy mẫu phân tầng 100,000 dòng từ train_set.csv.
2. fig18_port_connstate_heatmap.png: Toàn bộ 1,139,259 dòng test_set.csv (chứng minh 90.87% S0 Benign).
3. fig19_attack_class_profiles.png: Đọc toàn bộ train_set.csv theo 6 lớp hành vi, dùng symlog tránh lỗi median=0.
4. fig20_missing_pattern_eda.png: Toàn bộ train_set.csv (tỷ lệ khuyết '-' trên 4.55M dòng).
5. fig21_scenario_sublabel_matrix.png: Toàn bộ 5,696,295 dòng (train+test) — đủ 11 scenario x 11 sublabel.
6. fig22_threshold_tuning_pr.png: Quét ngưỡng 0.01..0.95 trên tập Validation split phân tầng từ train_set.csv (bao phủ vùng <0.047, unknown=-1).
"""

import os
import sys
import joblib
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from sklearn.feature_selection import mutual_info_classif
from sklearn.metrics import confusion_matrix
from sklearn.model_selection import train_test_split

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)
from nids_encoders import binary_label, extract_features, load_active_split
from train_pipeline import vectorize_attack_classes
TRAIN_CSV = os.path.join(BASE_DIR, "train_set.csv")
TEST_CSV = os.path.join(BASE_DIR, "test_set.csv")
BUNDLE_PATH = os.path.join(BASE_DIR, "iot_nids_bundle.joblib")
ASSETS_DIR = os.path.join(BASE_DIR, "report_assets")
os.makedirs(ASSETS_DIR, exist_ok=True)

plt.style.use('default')
plt.rcParams['font.sans-serif'] = ['DejaVu Sans', 'Arial', 'Segoe UI']
plt.rcParams['axes.edgecolor'] = '#CBD5E1'
plt.rcParams['axes.linewidth'] = 1.0


def clean_numeric(series):
    return pd.to_numeric(series.astype(str).replace({'-': '0', '(empty)': '0'}), errors='coerce').fillna(0.0).astype(np.float32)


def generate_fig17(train_df: pd.DataFrame):
    print("[1/6] Đang tạo fig17_correlation_mi_eda.png (Stratified 100k sample)...")
    num_cols = ['id.orig_p', 'id.resp_p', 'duration', 'orig_bytes', 'resp_bytes', 'orig_pkts', 'orig_ip_bytes', 'resp_pkts', 'resp_ip_bytes']
    y_all = binary_label(train_df['label']).values
    _, sub = train_test_split(train_df[num_cols + ['label']], test_size=min(100000, len(train_df)), random_state=42, stratify=y_all)
    sub = sub.copy()
    for c in num_cols:
        sub[c] = clean_numeric(sub[c])
    y_sub = binary_label(sub['label']).values

    corr = sub[num_cols].corr()
    mi = mutual_info_classif(sub[num_cols].values, y_sub, random_state=42)
    mi_series = pd.Series(mi, index=num_cols).sort_values(ascending=True)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15, 6.5), dpi=300)
    im = ax1.imshow(corr, cmap='coolwarm', vmin=-1, vmax=1)
    ax1.set_xticks(range(len(num_cols)))
    ax1.set_yticks(range(len(num_cols)))
    ax1.set_xticklabels(num_cols, rotation=45, ha='right', fontsize=9, fontweight='bold')
    ax1.set_yticklabels(num_cols, fontsize=9, fontweight='bold')
    ax1.set_title("(A) MA TRẬN TƯƠNG QUAN PEARSON 9 ĐẶC TRƯNG SỐ HỌC\n(Lấy mẫu phân tầng ngẫu nhiên 100,000 luồng Train)", fontsize=11, fontweight='bold', pad=12)

    for i in range(len(num_cols)):
        for j in range(len(num_cols)):
            val = corr.iloc[i, j]
            color = "white" if abs(val) > 0.6 else "black"
            ax1.text(j, i, f"{val:.2f}", ha='center', va='center', color=color, fontsize=8)

    cbar = fig.colorbar(im, ax=ax1, fraction=0.046, pad=0.04)
    cbar.set_label('Hệ số tương quan (r)', fontsize=9, fontweight='bold')

    y_pos = np.arange(len(mi_series))
    colors = ['#38bdf8' if v < 0.2 else '#0284c7' if v < 0.4 else '#0369a1' for v in mi_series.values]
    bars = ax2.barh(y_pos, mi_series.values, color=colors, height=0.6, edgecolor='#0f172a', linewidth=0.8)
    ax2.set_yticks(y_pos)
    ax2.set_yticklabels(mi_series.index, fontsize=10, fontweight='bold')
    ax2.set_xlabel('Mutual Information Score (với Nhãn Độc hại)', fontsize=10, fontweight='bold')
    ax2.set_title("(B) ĐIỂM THÔNG TIN HỖ TƯƠNG (MUTUAL INFORMATION)\n(id.resp_p & đặc trưng phi tuyến áp đảo mô hình tuyến tính)", fontsize=11, fontweight='bold', pad=12)
    ax2.set_xlim(0, float(mi_series.max()) * 1.18)
    ax2.grid(axis='x', linestyle='--', alpha=0.5)

    for bar in bars:
        w = bar.get_width()
        ax2.text(w + 0.008, bar.get_y() + bar.get_height() / 2, f"{w:.3f}", va='center', fontsize=9, fontweight='bold')

    plt.tight_layout()
    out_path = os.path.join(ASSETS_DIR, "fig17_correlation_mi_eda.png")
    plt.savefig(out_path, dpi=300, facecolor='white', bbox_inches='tight')
    plt.close()
    print(f"[+] Đã lưu: {out_path}")


def generate_fig18(test_df: pd.DataFrame):
    print("[2/6] Đang tạo fig18_port_connstate_heatmap.png (Full 1.14M test_set.csv)...")
    df = test_df[['label', 'conn_state', 'id.resp_p']].copy()
    df['is_malicious'] = binary_label(df['label']).values
    df['id.resp_p'] = clean_numeric(df['id.resp_p']).astype(int)

    benign_df = df[df['is_malicious'] == 0]
    pct_s0_benign = (len(benign_df[benign_df['conn_state'] == 'S0']) / len(benign_df)) * 100.0

    top_ports = [80, 23, 2323, 22, 443, 53, 123, 4444, 6667, 8080]
    top_states = ['S0', 'SF', 'OTH', 'REJ', 'RSTO', 'RSTR', 'S1', 'SH']

    sub_df = df[df['id.resp_p'].isin(top_ports) & df['conn_state'].isin(top_states)]
    ct = pd.crosstab(sub_df['id.resp_p'], sub_df['conn_state'], values=sub_df['is_malicious'], aggfunc='mean') * 100.0
    ct = ct.reindex(index=top_ports, columns=top_states).fillna(0)

    fig, ax = plt.subplots(figsize=(11.8, 6.8), dpi=300)
    im = ax.imshow(ct.values, cmap='YlOrRd', vmin=0, vmax=100, aspect='auto')
    ax.set_xticks(range(len(top_states)))
    ax.set_yticks(range(len(top_ports)))
    ax.set_xticklabels(top_states, fontsize=10, fontweight='bold')
    ax.set_yticklabels([f"Port {p}" for p in top_ports], fontsize=10, fontweight='bold')
    ax.set_xticks(np.arange(-0.5, len(top_states), 1), minor=True)
    ax.set_yticks(np.arange(-0.5, len(top_ports), 1), minor=True)
    ax.grid(which='minor', color='white', linestyle='-', linewidth=1.2)
    ax.tick_params(which='minor', bottom=False, left=False)
    ax.set_xlabel('Trạng thái kết nối Zeek (conn_state)', fontsize=11, fontweight='bold', labelpad=8)
    ax.set_ylabel('Cổng đích dịch vụ (id.resp_p)', fontsize=11, fontweight='bold', labelpad=8)

    ax.set_title(
        f"TỶ LỆ ĐỘC HẠI (%) TRÊN MA TRẬN CỔNG ĐÍCH x TRẠNG THÁI KẾT NỐI (FULL TEST SET)\n"
        f"Chứng minh thực nghiệm: {pct_s0_benign:.2f}% lưu lượng Benign có trạng thái S0 (chủ yếu UDP 53, 123) -> Không thể lọc tĩnh bằng S0",
        fontsize=11, fontweight='bold', pad=14, color='#0f172a'
    )

    for i in range(len(top_ports)):
        for j in range(len(top_states)):
            val = ct.iloc[i, j]
            color = "white" if val > 60 else "black"
            ax.text(j, i, f"{val:.1f}%", ha='center', va='center', color=color, fontsize=8.4, fontweight='bold')

    cbar = fig.colorbar(im, ax=ax, fraction=0.03, pad=0.04)
    cbar.set_label('Tỷ lệ Malicious (%)', fontsize=10, fontweight='bold')

    plt.tight_layout()
    out_path = os.path.join(ASSETS_DIR, "fig18_port_connstate_heatmap.png")
    plt.savefig(out_path, dpi=300, facecolor='white', bbox_inches='tight')
    plt.close()
    print(f"[+] Đã lưu: {out_path} (S0 Benign thật = {pct_s0_benign:.2f}%)")


def generate_fig19(train_df: pd.DataFrame):
    print("[3/6] Đang tạo fig19_attack_class_profiles.png (Full train_set.csv, symlog scale)...")
    cols = ['label', 'detailed-label', 'scenario_tag', 'duration', 'orig_pkts', 'orig_ip_bytes', 'resp_bytes']
    df = train_df[cols].copy()
    for c in ['duration', 'orig_pkts', 'orig_ip_bytes', 'resp_bytes']:
        df[c] = clean_numeric(df[c])

    canonical_classes = vectorize_attack_classes(df, default='Other_Malicious')
    df = df[canonical_classes != 'Other_Malicious'].copy()
    label_map = {
        'Benign': 'Benign (Sạch)',
        'PortScan': 'PortScan (Mirai/Hajime)',
        'DDoS': 'Hajime/Mirai (DDoS)',
        'Okiru': 'Okiru (Botnet)',
        'Attack/BruteForce': 'Attack/BruteForce',
        'C&C (Generic)': 'C&C (Generic)',
        'Torii (C&C)': 'Torii (C&C)',
    }
    classes = ['Benign (Sạch)', 'PortScan (Mirai/Hajime)', 'Okiru (Botnet)', 'Hajime/Mirai (DDoS)', 'Attack/BruteForce', 'C&C (Generic)', 'Torii (C&C)']
    classes = [c for c in classes if c in set(canonical_classes[canonical_classes != 'Other_Malicious'].map(label_map).dropna())]
    df['behavior_class'] = canonical_classes[canonical_classes != 'Other_Malicious'].map(label_map)

    metrics = ['duration', 'orig_pkts', 'orig_ip_bytes', 'resp_bytes']
    titles = ['Thời lượng luồng (duration, s)', 'Số gói gửi (orig_pkts)', 'Kích thước IP gửi (orig_ip_bytes, B)', 'Kích thước nhận (resp_bytes, B)']

    fig, axes = plt.subplots(2, 2, figsize=(15, 9), dpi=300)
    axes = axes.flatten()

    for idx, (m, t) in enumerate(zip(metrics, titles)):
        ax = axes[idx]
        medians = df.groupby('behavior_class')[m].median().reindex(classes).fillna(0.0)
        print(f"    - Median {m}: " + ", ".join(f"{c}={medians[c]:.2f}" for c in classes))

        y_pos = np.arange(len(classes))
        vals = medians.values
        bar_colors = ['#10b981' if c.startswith('Benign') else '#dc2626' if c.startswith('Torii') else '#0284c7' for c in classes]
        bars = ax.barh(y_pos, vals, height=0.55, color=bar_colors, edgecolor='#0f172a', linewidth=0.8)
        ax.set_yticks(y_pos)
        ax.set_yticklabels(classes, fontsize=9, fontweight='bold')
        ax.set_title(f"{chr(65 + idx)}. {t} (Median, thang symlog)", fontsize=11, fontweight='bold', pad=8)

        max_v = max(10.0, float(np.max(vals)))
        ax.set_xscale('symlog', linthresh=1.0)
        ax.set_xlim(0.0, max_v * 4.5)
        ax.grid(axis='x', linestyle='--', alpha=0.45)

        for bar, val in zip(bars, vals):
            x_pos = (val * 1.18) if val > 1.0 else (val + 0.25)
            ax.text(x_pos, bar.get_y() + bar.get_height() / 2, f"{val:.2f}", va='center', ha='left', fontsize=8.5, fontweight='bold', color='#0f172a')

    plt.suptitle(
        f"HỒ SƠ ĐẶC TRƯNG LƯU LƯỢNG {len(classes)} LỚP HÀNH VI TRÊN TOÀN BỘ {len(train_df):,} LUỒNG TRAIN (IoT-23)\n"
        "(Torii C&C có đặc trưng phiên tương tác kéo dài/beaconing, khác biệt rõ với bão quét cổng duration=0 của PortScan)",
        fontsize=12, fontweight='bold', y=1.01
    )
    plt.tight_layout(rect=[0, 0, 1, 0.96])
    out_path = os.path.join(ASSETS_DIR, "fig19_attack_class_profiles.png")
    plt.savefig(out_path, dpi=300, facecolor='white', bbox_inches='tight')
    plt.close()
    print(f"[+] Đã lưu: {out_path}")


def generate_fig20(train_df: pd.DataFrame):
    print("[4/6] Đang tạo fig20_missing_pattern_eda.png (Full 4.55M train_set.csv)...")
    cols = ['service', 'duration', 'orig_bytes', 'resp_bytes', 'local_orig', 'local_resp']
    cols_exist = [c for c in cols if c in train_df.columns]

    is_mal = binary_label(train_df['label']).values.astype(bool)
    benign_df = train_df[~is_mal]
    mal_df = train_df[is_mal]

    def calc_missing_pct(d, c):
        return (d[c].astype(str).isin(['-', '(empty)', 'nan', '']).mean()) * 100.0

    b_miss = [calc_missing_pct(benign_df, c) for c in cols_exist]
    m_miss = [calc_missing_pct(mal_df, c) for c in cols_exist]

    fig, ax = plt.subplots(figsize=(10.5, 5.5), dpi=300)
    x = np.arange(len(cols_exist))
    width = 0.35

    rects1 = ax.bar(x - width / 2, b_miss, width, label='Benign (Sạch)', color='#10b981', edgecolor='#059669')
    rects2 = ax.bar(x + width / 2, m_miss, width, label='Malicious (Độc hại)', color='#ef4444', edgecolor='#b91c1c')

    ax.set_ylabel('Tỷ lệ giá trị khuyết / gạch ngang "-" (%)', fontsize=10, fontweight='bold')
    ax.set_title(f'TỶ LỆ KHUYẾT THIẾU DỮ LIỆU TRÊN TOÀN BỘ {len(train_df):,} LUỒNG TRAIN (ZEEK CONN-LOG)\n(service, local_orig, local_resp khuyết >99% nên bị loại khỏi 12 đặc trưng chuẩn)', fontsize=11, fontweight='bold', pad=12)
    ax.set_xticks(x)
    ax.set_xticklabels(cols_exist, fontsize=10, fontweight='bold')
    ax.set_ylim(0, 118)
    ax.legend(fontsize=10, loc='upper right')
    ax.grid(axis='y', linestyle='--', alpha=0.5)

    for rect in list(rects1) + list(rects2):
        h = rect.get_height()
        ax.text(rect.get_x() + rect.get_width() / 2., h + 1.5, f"{h:.1f}%", ha='center', va='bottom', fontsize=8, fontweight='bold')

    plt.tight_layout()
    out_path = os.path.join(ASSETS_DIR, "fig20_missing_pattern_eda.png")
    plt.savefig(out_path, dpi=300, facecolor='white', bbox_inches='tight')
    plt.close()
    print(f"[+] Đã lưu: {out_path}")


def generate_fig21(train_df: pd.DataFrame, test_df: pd.DataFrame):
    print("[5/6] Đang tạo fig21_scenario_sublabel_matrix.png...")
    import re

    full_meta = pd.concat([train_df[['scenario_tag', 'detailed-label']], test_df[['scenario_tag', 'detailed-label']]], ignore_index=True)
    ct = pd.crosstab(full_meta['scenario_tag'], full_meta['detailed-label'])

    def _row_sort_key(tag: str):
        is_mal = 1 if 'Malware' in tag else 0
        m = re.search(r'Capture-(\d+)-(\d+)', str(tag))
        return (is_mal, int(m.group(1)) if m else 999, int(m.group(2)) if m else 999, str(tag))

    ordered_rows = sorted(ct.index, key=_row_sort_key)
    ordered_cols = ['-'] + sorted([c for c in ct.columns if c != '-'])
    ct = ct.reindex(index=ordered_rows, columns=ordered_cols, fill_value=0)

    def _fmt_count(val: int) -> str:
        if val <= 0:
            return ""
        if val < 1000:
            return str(val)
        if val < 10000:
            return f"{val / 1000:.1f}k"
        return f"{round(val / 1000):.0f}k"

    def _short_row(tag: str) -> str:
        s = str(tag)
        m = re.search(r'Capture-(\d+-\d+)', s)
        cap_id = m.group(1) if m else s
        return f"Honeypot {cap_id}" if 'Honeypot' in s else f"Malware {cap_id}"

    def _short_col(col: str) -> str:
        mapping = {
            '-': 'Benign (-)',
            'C&C-FileDownload': 'C&C-FileDL',
            'C&C-HeartBeat': 'C&C-HB',
            'C&C-HeartBeat-Attack': 'C&C-HB-Attack',
            'C&C-HeartBeat-FileDownload': 'C&C-HB-FileDL',
            'C&C-PartOfAHorizontalPortScan': 'C&C-PortScan',
            'FileDownload': 'FileDL',
            'PartOfAHorizontalPortScan': 'PortScan',
        }
        return mapping.get(str(col), str(col))

    vals = ct.values
    log_vals = np.log1p(vals)

    fig, ax = plt.subplots(figsize=(10.6, 7.2), dpi=300)
    im = ax.imshow(log_vals, cmap='PuBu', aspect='auto', vmin=0, vmax=float(log_vals.max()) * 1.02)

    # Hiển thị số lượng thực tế trong từng ô > 0 để đọc trực tiếp mà không phải tự nhẩm thang Log
    vmax = float(log_vals.max())
    for i in range(vals.shape[0]):
        for j in range(vals.shape[1]):
            v = int(vals[i, j])
            if v > 0:
                txt_color = 'white' if log_vals[i, j] >= vmax * 0.54 else '#0F172A'
                ax.text(j, i, _fmt_count(v), ha='center', va='center', color=txt_color, fontsize=8.4, fontweight='bold')

    ax.set_xticks(range(len(ct.columns)))
    ax.set_yticks(range(len(ct.index)))
    ax.set_xticklabels([_short_col(c) for c in ct.columns], rotation=28, ha='right', fontsize=9.2, fontweight='bold', color='#0F172A')
    ax.set_yticklabels([_short_row(r) for r in ct.index], fontsize=9.2, fontweight='bold', color='#0F172A')

    # Đường phân tách từng ô và vạch phân cách Honeypot (sạch) vs Malware
    ax.set_xticks(np.arange(-0.5, len(ct.columns), 1), minor=True)
    ax.set_yticks(np.arange(-0.5, len(ct.index), 1), minor=True)
    ax.grid(which='minor', color='white', linestyle='-', linewidth=1.2)
    ax.tick_params(which='minor', bottom=False, left=False)

    honeypot_cnt = sum(1 for r in ct.index if 'Honeypot' in str(r))
    if 0 < honeypot_cnt < len(ct.index):
        ax.axhline(honeypot_cnt - 0.5, color='#DC2626', linestyle='--', linewidth=1.5)

    n_scen = full_meta['scenario_tag'].nunique()
    n_det = full_meta['detailed-label'].nunique()
    ax.set_title(
        f"MA TRẬN {n_scen} KỊCH BẢN x {n_det} NHÃN CHI TIẾT ({len(full_meta):,} BẢN GHI IoT-23)\n"
        "(Số trong ô: số luồng thực tế | Vạch đỏ: tách 3 Honeypot sạch & 20 Malware | HB=HeartBeat, DL=FileDownload)",
        fontsize=10.5, fontweight='bold', pad=10, color='#0F172A'
    )

    cbar = fig.colorbar(im, ax=ax, fraction=0.026, pad=0.02)
    cbar.set_label('Log(1 + Số luồng)', fontsize=9.0, fontweight='bold')

    plt.tight_layout()
    out_path = os.path.join(ASSETS_DIR, "fig21_scenario_sublabel_matrix.png")
    plt.savefig(out_path, dpi=300, facecolor='white', bbox_inches='tight')
    plt.close()
    print(f"[+] Đã lưu: {out_path}")


def generate_fig22(train_df: pd.DataFrame):
    print("[6/6] Đang tạo fig22_threshold_tuning_pr.png (Validation split từ train_set.csv, sweep 0.01..0.95)...")
    bundle = joblib.load(BUNDLE_PATH)
    model = bundle["model"]
    booster = model.booster_
    features = bundle["features"]
    numeric_cols = bundle["numeric_cols"]
    categorical_cols = bundle["categorical_cols"]
    ordinal_encoder = bundle["ordinal_encoder"]

    y_all = binary_label(train_df['label']).values
    _, val_df, _, y_val = train_test_split(
        train_df[features + ['label']], y_all,
        test_size=min(100000, len(train_df)), random_state=42, stratify=y_all
    )

    X_arr = extract_features(val_df, ordinal_encoder)
    y_probs = booster.predict(X_arr, num_threads=1)

    # Bao phủ cả vùng nhạy cao < 0.047 (0.01..0.04) lẫn 0.05..0.95 (không hardcode 0.35)
    thresholds = [0.01, 0.02, 0.03, 0.04, 0.05, 0.10, 0.15, 0.20, 0.25, 0.30, 0.35, 0.40, 0.45, 0.50, 0.55, 0.60, 0.65, 0.70, 0.75, 0.80, 0.85, 0.90, 0.95]
    precisions, recalls, f1s, fprs = [], [], [], []

    for thr in thresholds:
        y_pred = (y_probs >= thr).astype(int)
        tn, fp, fn, tp = confusion_matrix(y_val, y_pred, labels=[0, 1]).ravel()
        p = tp / (tp + fp) if (tp + fp) > 0 else 1.0
        r = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f = 2 * p * r / (p + r) if (p + r) > 0 else 0.0
        fpr = fp / (fp + tn) if (fp + tn) > 0 else 0.0
        precisions.append(p)
        recalls.append(r)
        f1s.append(f)
        fprs.append(fpr)

    fig, ax1 = plt.subplots(figsize=(11.5, 6.2), dpi=300)
    ax1.plot(thresholds, precisions, label='Precision (Độ chuẩn xác)', color='#2563eb', linewidth=2.2, marker='o', markersize=4)
    ax1.plot(thresholds, recalls, label='Recall (Tỷ lệ bao phủ)', color='#16a34a', linewidth=2.2, marker='s', markersize=4)
    ax1.plot(thresholds, f1s, label='F1-Score (Cân bằng P/R)', color='#d97706', linewidth=2.5, marker='^', markersize=5)
    ax1.axvline(x=0.50, color='#64748b', linestyle='--', linewidth=1.5, label='Ngưỡng mặc định (0.50)')
    ax1.axvspan(0.01, 0.047, color='#fef3c7', alpha=0.55, label='Vùng ngưỡng thấp (<0.047 bắt OOD nhạy cao)')

    ax1.set_xlabel('Ngưỡng quyết định (Threshold: 0.01 - 0.95)', fontsize=11, fontweight='bold', labelpad=8)
    ax1.set_ylabel('Precision / Recall / F1-Score', fontsize=11, fontweight='bold')
    ax1.set_ylim(0.985, 1.001)
    ax1.set_xlim(0.0, 0.97)
    ax1.grid(True, linestyle='--', alpha=0.4)

    ax2 = ax1.twinx()
    ax2.plot(thresholds, fprs, label='False Positive Rate (FPR)', color='#dc2626', linewidth=2.0, linestyle=':', marker='x', markersize=4)
    ax2.set_ylabel('Tỷ lệ Báo động giả (FPR)', color='#dc2626', fontsize=11, fontweight='bold')
    ax2.tick_params(axis='y', labelcolor='#dc2626')
    ax2.set_ylim(-0.0005, max(0.01, float(max(fprs)) * 1.25))

    lines1, labels1 = ax1.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    # Đặt legend phía dưới đồ thị để không đè lên đường FPR ở mọi ngưỡng
    ax1.legend(lines1 + lines2, labels1 + labels2, loc='upper center', bbox_to_anchor=(0.5, -0.14), ncol=3, fontsize=9, framealpha=0.95)

    ax1.set_title(
        "ĐƯỜNG CONG ĐÁNH ĐỔI NGƯỠNG TRÊN VALIDATION SPLIT PHÂN TẦNG (100,000 MẪU TRAIN)\n"
        "(Quét 0.01–0.95 gồm vùng <0.047; lưu ý: validation split lấy từ train — in-sample với deployed bundle)",
        fontsize=10.5, fontweight='bold', pad=14, color='#0f172a'
    )

    plt.tight_layout()
    out_path = os.path.join(ASSETS_DIR, "fig22_threshold_tuning_pr.png")
    plt.savefig(out_path, dpi=300, facecolor='white', bbox_inches='tight')
    plt.close()
    print(f"[+] Đã lưu: {out_path}")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Generate advanced EDA figures fig17..fig22")
    parser.add_argument("--only-fig18", action="store_true", help="Only regenerate fig18_port_connstate_heatmap.png")
    parser.add_argument("--only-fig21", action="store_true", help="Only regenerate fig21_scenario_sublabel_matrix.png")
    parser.add_argument("--only-fig22", action="store_true", help="Only regenerate fig22_threshold_tuning_pr.png")
    args = parser.parse_args()

    print("=" * 84)
    print(" BẮT ĐẦU TÁI SINH BIỂU ĐỒ EDA CHUYÊN SÂU (fig17..fig22) CHUẨN PHÂN TẦNG / TOÀN TẬP")
    print("=" * 84)
    train_df_full = load_active_split("train", base_dir=BASE_DIR)
    if args.only_fig18:
        test_df_full = load_active_split("test", base_dir=BASE_DIR)
        generate_fig18(test_df_full)
    elif args.only_fig21:
        test_df_full = load_active_split("test", base_dir=BASE_DIR)
        generate_fig21(train_df_full, test_df_full)
    elif args.only_fig22:
        generate_fig22(train_df_full)
    else:
        test_df_full = load_active_split("test", base_dir=BASE_DIR)
        generate_fig17(train_df_full)
        generate_fig18(test_df_full)
        generate_fig19(train_df_full)
        generate_fig20(train_df_full)
        generate_fig21(train_df_full, test_df_full)
        generate_fig22(train_df_full)
    print("=" * 84)
    print(" HOÀN THÀNH BIỂU ĐỒ EDA NÂNG CẤP TRONG report_assets/!")
    print("=" * 84)
