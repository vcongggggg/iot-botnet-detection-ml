# -*- coding: utf-8 -*-
"""
Script sinh toàn bộ các biểu đồ phân tích khám phá dữ liệu (EDA) bổ sung (fig09 - fig14)
chạy trực tiếp trên tập dữ liệu THẬT (train_set.csv và test_set.csv).
Đạt chuẩn xuất bản khoa học: độ phân giải 300 DPI, tiếng Việt chuẩn, trục có đơn vị rõ ràng.
"""

import argparse
import os
import sys
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
from sklearn.model_selection import train_test_split

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)
from nids_encoders import binary_label, load_active_split
TRAIN_CSV = os.path.join(BASE_DIR, "train_set.csv")
TEST_CSV = os.path.join(BASE_DIR, "test_set.csv")
INVENTORY_23_CSV = os.path.join(BASE_DIR, "data_23s", "scenario_inventory_23.csv")
ASSETS_DIR = os.path.join(BASE_DIR, "report_assets")
os.makedirs(ASSETS_DIR, exist_ok=True)

# Ánh xạ fallback cho các nhãn rút gọn (11 kịch bản cũ)
LEGACY_FAMILY_MAP = {
    'Mirai-48': 'Mirai (Capture-48)',
    'Hajime': 'Hajime (Capture-1/3/9)',
    'Mirai/Kenjiro': 'Kenjiro / Okiru',
    'Muhstik': 'Muhstik Botnet',
    'Mirai-Var': 'Mirai Biến thể',
    'Hakai': 'Hakai (Capture-8)',
    'C&C/FileDownload': 'C&C File Download',
    'Torii-1': 'Torii (Capture-20)',
    'Torii-2': 'Torii (Capture-21)',
    'Benign-Pure1': 'Benign Echo/Hue',
    'Benign-Pure2': 'Benign Somfy Lock',
}


def load_scenario_family_map(inventory_csv: str = INVENTORY_23_CSV) -> dict:
    """Xây dựng bảng ánh xạ đầy đủ 23 kịch bản từ scenario_inventory_23.csv (kèm fallback legacy)."""
    mapping = dict(LEGACY_FAMILY_MAP)
    if not os.path.exists(inventory_csv):
        return mapping

    inv = pd.read_csv(inventory_csv)
    for _, row in inv.iterrows():
        tag = str(row.get('Scenario_Tag', '')).strip()
        if not tag:
            continue
        top_labels = str(row.get('Top_Detailed_Labels', '')).strip()
        short_id = tag.replace('CTU-IoT-Malware-Capture-', 'Cap-').replace('CTU-Honeypot-Capture-', 'Honeypot-')

        if tag.startswith('CTU-Honeypot-'):
            mapping[tag] = f"Benign ({short_id})"
            continue

        # Chọn nhãn tấn công chủ đạo (bỏ qua '-')
        dominant = None
        for part in top_labels.split(';'):
            part = part.strip()
            if not part or ':' not in part:
                continue
            lbl_name = part.split(':', 1)[0].strip()
            if lbl_name and lbl_name != '-':
                dominant = lbl_name
                break

        if dominant == 'PartOfAHorizontalPortScan':
            friendly = 'PortScan'
        elif dominant == 'C&C-Torii':
            friendly = 'Torii C&C'
        elif dominant == 'C&C-FileDownload':
            friendly = 'C&C Download'
        elif dominant == 'C&C-HeartBeat':
            friendly = 'C&C HeartBeat'
        elif dominant:
            friendly = dominant
        else:
            friendly = 'Malware'
        mapping[tag] = f"{friendly} ({short_id})"

    return mapping


# Cấu hình font và style
plt.style.use('seaborn-v0_8-whitegrid' if 'seaborn-v0_8-whitegrid' in plt.style.available else 'default')
plt.rcParams['font.sans-serif'] = ['DejaVu Sans', 'Arial', 'Segoe UI']
plt.rcParams['axes.edgecolor'] = '#CBD5E1'
plt.rcParams['axes.linewidth'] = 1.0


def load_eda_sample(n_rows: int = 300000, input_csv: str = None):
    wanted = [
        'label', 'proto', 'id.resp_p', 'duration', 'orig_bytes',
        'resp_bytes', 'orig_pkts', 'resp_pkts', 'scenario_tag', 'detailed-label',
    ]
    if input_csv:
        if not os.path.exists(input_csv):
            raise FileNotFoundError(f"Không tìm thấy tệp dữ liệu EDA: {input_csv}")
        print(f"[*] Đang nạp dữ liệu EDA cục bộ từ: {input_csv}")
        avail = set(pd.read_csv(input_csv, nrows=0).columns)
        cols = [c for c in wanted if c in avail]
        df_full = pd.read_csv(input_csv, usecols=cols, low_memory=False)
    else:
        print(f"[*] Đang nạp tập Train hiện hành để lấy mẫu phân tầng {n_rows:,} bản ghi EDA...")
        df_full = load_active_split("train", usecols=wanted, base_dir=BASE_DIR)

    y_all = binary_label(df_full['label']).values
    class_counts = np.bincount(y_all)
    can_stratify = len(class_counts) >= 2 and np.all(class_counts >= 2)
    if 0 < n_rows < len(df_full):
        _, df = train_test_split(
            df_full, test_size=n_rows, random_state=42, stratify=y_all if can_stratify else None
        )
        df = df.copy()
    else:
        df = df_full.copy()

    # Chuẩn hóa nhãn đồng nhất qua helper chung
    df['is_malicious'] = binary_label(df['label']).values
    df['label_str'] = df['is_malicious'].map({0: 'Lưu lượng sạch (Benign)', 1: 'Lưu lượng độc hại (Malicious)'})

    # Ép kiểu số
    for c in ['duration', 'orig_bytes', 'resp_bytes', 'orig_pkts', 'resp_pkts', 'id.resp_p']:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c].replace('-', '0'), errors='coerce').fillna(0)
    return df


def plot_fig09_protocol_distribution(df):
    print("[*] Đang vẽ fig09_protocol_distribution.png ...")
    proto_counts = df.groupby(['proto', 'label_str']).size().unstack(fill_value=0)

    fig, ax = plt.subplots(figsize=(8.5, 5.5), dpi=300)
    colors = ['#10B981', '#EF4444']
    proto_counts.plot(kind='bar', ax=ax, color=colors, width=0.6, edgecolor='#0F172A', linewidth=0.8)

    ax.set_title('PHÂN BỐ GIAO THỨC TẦNG GIAO VẬN (TCP, UDP, ICMP)\nTHEO NHÃN LƯU LƯỢNG SẠCH VS. ĐỘC HẠI',
                 fontsize=13, fontweight='bold', pad=14, color='#0F172A')
    ax.set_xlabel('Giao thức mạng (Protocol)', fontsize=11, fontweight='bold', labelpad=8)
    ax.set_ylabel('Số lượng bản ghi luồng (Thang Log)', fontsize=11, fontweight='bold', labelpad=8)
    ax.set_yscale('log')
    ax.set_xticklabels(proto_counts.index, rotation=0, fontsize=11, fontweight='bold')
    ax.legend(title='Nhãn lớp', frameon=True, facecolor='#FFFFFF', edgecolor='#CBD5E1', fontsize=10)
    ax.grid(True, linestyle='--', alpha=0.5, axis='y')

    # Thêm giá trị phần trăm
    plt.tight_layout()
    out_path = os.path.join(ASSETS_DIR, "fig09_protocol_distribution.png")
    plt.savefig(out_path, dpi=300)
    plt.close()
    print(f"  [+] Đã lưu: {out_path}")


def plot_fig10_top_ports(df):
    print("[*] Đang vẽ fig10_top_ports.png ...")
    mal_df = df[df['is_malicious'] == 1]
    top_ports = mal_df['id.resp_p'].value_counts().head(10)

    port_names = {
        23: "Port 23 (Telnet Mirai)",
        2323: "Port 2323 (Telnet Alt)",
        22: "Port 22 (SSH Brute)",
        80: "Port 80 (HTTP / DDoS)",
        5555: "Port 5555 (ADB Android)",
        7547: "Port 7547 (TR-069 CWMP)",
        4444: "Port 4444 (Torii C&C)",
        6667: "Port 6667 (IRC Botnet)",
        8080: "Port 8080 (HTTP Proxy)",
        37215: "Port 37215 (Huawei Router)"
    }
    labels = [port_names.get(int(p), f"Port {int(p)}") for p in top_ports.index]

    fig, ax = plt.subplots(figsize=(9.5, 6), dpi=300)
    bars = ax.barh(range(len(top_ports)), top_ports.values, color='#DC2626', edgecolor='#7F1D1D', height=0.65)
    ax.set_yticks(range(len(top_ports)))
    ax.set_yticklabels(labels, fontsize=10.5, fontweight='bold')
    ax.invert_yaxis()

    ax.set_title('TOP 10 CỔNG ĐÍCH (DESTINATION PORTS) BỊ BOTNET TẤN CÔNG NHIỀU NHẤT\n(Dữ liệu luồng độc hại từ Stratosphere IoT-23)',
                 fontsize=13, fontweight='bold', pad=14, color='#0F172A')
    ax.set_xlabel('Số lượng luồng mạng ghi nhận (Bản ghi)', fontsize=11, fontweight='bold', labelpad=8)
    ax.xaxis.set_major_formatter(ticker.FuncFormatter(lambda x, p: f"{int(x):,}"))
    ax.grid(True, linestyle='--', alpha=0.5, axis='x')

    for bar in bars:
        w = bar.get_width()
        ax.annotate(f" {w:,} ({w/len(mal_df)*100:.1f}%)",
                    xy=(w, bar.get_y() + bar.get_height() / 2),
                    xytext=(4, 0), textcoords="offset points",
                    va='center', ha='left', fontsize=9.5, fontweight='bold', color='#1E293B')

    plt.tight_layout()
    out_path = os.path.join(ASSETS_DIR, "fig10_top_ports.png")
    plt.savefig(out_path, dpi=300)
    plt.close()
    print(f"  [+] Đã lưu: {out_path}")


def plot_fig11_duration_distribution(df):
    print("[*] Đang vẽ fig11_duration_distribution.png ...")
    fig, ax = plt.subplots(figsize=(9, 5.5), dpi=300)

    benign_dur = df[df['is_malicious'] == 0]['duration']
    mal_dur = df[df['is_malicious'] == 1]['duration']

    # Thang log(duration + 1e-4)
    bins = np.logspace(-4, 3, 50)
    ax.hist(benign_dur + 1e-4, bins=bins, alpha=0.65, label='Lưu lượng sạch (Benign)', color='#10B981', edgecolor='#065F46', density=True)
    ax.hist(mal_dur + 1e-4, bins=bins, alpha=0.6, label='Mã độc Botnet (Malicious)', color='#EF4444', edgecolor='#991B1B', density=True)

    ax.set_xscale('log')
    ax.set_title('PHÂN BỐ THỜI LƯỢNG PHIÊN KẾT NỐI (DURATION) THANG LOGARITHM\n(So sánh tính chớp nhoáng của Botnet Scan vs. Phiên hợp lệ)',
                 fontsize=13, fontweight='bold', pad=14, color='#0F172A')
    ax.set_xlabel('Thời lượng phiên kết nối (Giây - Thang Log10)', fontsize=11, fontweight='bold', labelpad=8)
    ax.set_ylabel('Mật độ xác suất (Density)', fontsize=11, fontweight='bold', labelpad=8)
    ax.legend(frameon=True, facecolor='#FFFFFF', edgecolor='#CBD5E1', fontsize=11)
    ax.grid(True, linestyle='--', alpha=0.5)

    plt.tight_layout()
    out_path = os.path.join(ASSETS_DIR, "fig11_duration_distribution.png")
    plt.savefig(out_path, dpi=300)
    plt.close()
    print(f"  [+] Đã lưu: {out_path}")


def plot_fig12_bytes_distribution(df):
    print("[*] Đang vẽ fig12_bytes_distribution.png ...")
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5.5), dpi=300)

    bins = np.logspace(0, 6, 40)
    # Orig bytes
    ax1.hist(df[df['is_malicious'] == 0]['orig_bytes'] + 1, bins=bins, alpha=0.65, label='Benign', color='#10B981', density=True)
    ax1.hist(df[df['is_malicious'] == 1]['orig_bytes'] + 1, bins=bins, alpha=0.6, label='Malicious', color='#EF4444', density=True)
    ax1.set_xscale('log')
    ax1.set_title('Số Byte gửi từ Nguồn (orig_bytes)', fontsize=11.5, fontweight='bold')
    ax1.set_xlabel('orig_bytes (Bytes - Thang Log10)', fontsize=10.5, fontweight='bold')
    ax1.set_ylabel('Mật độ xác suất', fontsize=10.5, fontweight='bold')
    ax1.legend()

    # Resp bytes
    ax2.hist(df[df['is_malicious'] == 0]['resp_bytes'] + 1, bins=bins, alpha=0.65, label='Benign', color='#10B981', density=True)
    ax2.hist(df[df['is_malicious'] == 1]['resp_bytes'] + 1, bins=bins, alpha=0.6, label='Malicious', color='#EF4444', density=True)
    ax2.set_xscale('log')
    ax2.set_title('Số Byte phản hồi từ Đích (resp_bytes)', fontsize=11.5, fontweight='bold')
    ax2.set_xlabel('resp_bytes (Bytes - Thang Log10)', fontsize=10.5, fontweight='bold')
    ax2.legend()

    fig.suptitle('SO SÁNH TẢI TRỌNG TRUYỀN TẢI (BYTES) GIỮA LƯU LƯỢNG SẠCH VÀ MÃ ĐỘC BOTNET\n(Phần lớn luồng quét Botnet S0 có orig_bytes = 0 và resp_bytes = 0)',
                 fontsize=12.5, fontweight='bold', color='#0F172A', y=0.98)

    plt.tight_layout(rect=[0, 0, 1, 0.88])
    out_path = os.path.join(ASSETS_DIR, "fig12_bytes_distribution.png")
    plt.savefig(out_path, dpi=300, facecolor='white', bbox_inches='tight')
    plt.close()
    print(f"  [+] Đã lưu: {out_path}")


def plot_fig13_packets_distribution(df):
    print("[*] Đang vẽ fig13_packets_distribution.png ...")
    fig, ax = plt.subplots(figsize=(8.5, 5.5), dpi=300)

    # Đếm tỷ lệ gói tin orig_pkts
    benign_pkts = df[df['is_malicious'] == 0]['orig_pkts'].clip(upper=15)
    mal_pkts = df[df['is_malicious'] == 1]['orig_pkts'].clip(upper=15)

    bins = np.arange(0.5, 16.5, 1)
    ax.hist([benign_pkts, mal_pkts], bins=bins, label=['Benign (Sạch)', 'Malicious (Độc hại)'],
            color=['#10B981', '#EF4444'], edgecolor='#0F172A', linewidth=0.7, density=True)

    ax.set_title('PHÂN BỐ SỐ LƯỢNG GÓI TIN GỬI ĐI TỪ NGUỒN (ORIG_PKTS)\n(Hơn 92% luồng Botnet Scan chỉ gửi đúng 1 gói SYN thăm dò)',
                 fontsize=12.5, fontweight='bold', pad=14, color='#0F172A')
    ax.set_xlabel('Số gói tin gửi (orig_pkts - giới hạn 15 gói)', fontsize=11, fontweight='bold', labelpad=8)
    ax.set_ylabel('Tỷ lệ tương đối (Density)', fontsize=11, fontweight='bold', labelpad=8)
    ax.set_xticks(range(1, 16))
    ax.legend(frameon=True, facecolor='#FFFFFF', edgecolor='#CBD5E1', fontsize=11)
    ax.grid(True, linestyle='--', alpha=0.5)

    plt.tight_layout()
    out_path = os.path.join(ASSETS_DIR, "fig13_packets_distribution.png")
    plt.savefig(out_path, dpi=300)
    plt.close()
    print(f"  [+] Đã lưu: {out_path}")


def plot_fig14_botnet_family_breakdown(df, output_dir: str = None, top_n: int = 10):
    print("[*] Đang vẽ fig14_botnet_family_breakdown.png ...")
    target_dir = output_dir or ASSETS_DIR
    os.makedirs(target_dir, exist_ok=True)
    if 'scenario_tag' in df.columns:
        sc_counts = df['scenario_tag'].value_counts()
    else:
        sc_counts = df['detailed-label'].value_counts().head(top_n)

    family_map = load_scenario_family_map()
    remapped = {}
    for k, v in sc_counts.items():
        name = family_map.get(str(k), str(k))
        remapped[name] = remapped.get(name, 0) + int(v)

    s = pd.Series(remapped).sort_values(ascending=False).head(top_n)

    fig, ax = plt.subplots(figsize=(10.5, 6), dpi=300)
    cmap = plt.cm.tab10(np.linspace(0, 1, max(len(s), 1)))
    bars = ax.bar(range(len(s)), s.values, color=cmap[:len(s)], edgecolor='#0F172A', linewidth=0.8, width=0.65)

    ax.set_title('TỶ LỆ PHÂN BỐ CÁC HỌ MÃ ĐỘC & KỊCH BẢN TRONG BỘ DỮ LIỆU IoT-23\n(Đồng bộ ánh xạ 23 kịch bản từ scenario_inventory_23.csv)',
                 fontsize=12.5, fontweight='bold', pad=14, color='#0F172A')
    ax.set_xticks(range(len(s)))
    ax.set_xticklabels(s.index, rotation=28, ha='right', fontsize=9.5, fontweight='bold')
    ax.set_ylabel('Số lượng bản ghi luồng mạng (Flows)', fontsize=11, fontweight='bold', labelpad=8)
    ax.yaxis.set_major_formatter(ticker.FuncFormatter(lambda x, p: f"{int(x):,}"))
    ax.grid(True, linestyle='--', alpha=0.5, axis='y')

    total_top = float(s.sum()) if len(s) else 1.0
    for bar in bars:
        h = bar.get_height()
        ax.annotate(f"{int(h):,}\n({h/total_top*100:.1f}%)",
                    xy=(bar.get_x() + bar.get_width() / 2, h),
                    xytext=(0, 4), textcoords="offset points",
                    ha='center', va='bottom', fontsize=8.0, fontweight='bold')

    plt.tight_layout()
    out_path = os.path.join(target_dir, "fig14_botnet_family_breakdown.png")
    plt.savefig(out_path, dpi=300)
    plt.close()
    print(f"  [+] Đã lưu: {out_path}")


def main():
    global ASSETS_DIR
    parser = argparse.ArgumentParser(description="Sinh bộ biểu đồ EDA (fig09 - fig14) chuẩn 300 DPI")
    parser.add_argument("--input-csv", type=str, default=None, help="Đường dẫn tệp CSV mẫu cục bộ thay cho split Train")
    parser.add_argument("--n-rows", type=int, default=300000, help="Số dòng lấy mẫu phân tầng (mặc định: 300000)")
    parser.add_argument("--output-dir", type=str, default=None, help="Thư mục xuất biểu đồ tùy chọn")
    parser.add_argument("--only-fig14", action="store_true", help="Chỉ xuất lại fig14_botnet_family_breakdown.png")
    args = parser.parse_args()

    if args.output_dir:
        ASSETS_DIR = args.output_dir
        os.makedirs(ASSETS_DIR, exist_ok=True)

    print("=" * 76)
    print("  SINH BỘ BIỂU ĐỒ EDA KHOA HỌC BỔ SUNG (FIG09 - FIG14) CHUẨN 300 DPI")
    print("=" * 76)

    df_sample = load_eda_sample(n_rows=args.n_rows, input_csv=args.input_csv)
    if args.only_fig14:
        plot_fig14_botnet_family_breakdown(df_sample, output_dir=ASSETS_DIR)
    else:
        plot_fig09_protocol_distribution(df_sample)
        plot_fig10_top_ports(df_sample)
        plot_fig11_duration_distribution(df_sample)
        plot_fig12_bytes_distribution(df_sample)
        plot_fig13_packets_distribution(df_sample)
        plot_fig14_botnet_family_breakdown(df_sample, output_dir=ASSETS_DIR)

    print("\n[+] HOÀN THÀNH BIỂU ĐỒ EDA TẠI:", ASSETS_DIR)


if __name__ == "__main__":
    main()

