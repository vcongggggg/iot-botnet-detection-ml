# -*- coding: utf-8 -*-
"""
Script tái lập tập dữ liệu tổng hợp IoT23_Diverse_Combined_1GB.csv từ 11 file Zeek .labeled gốc.
Hỗ trợ --dry-run để kiểm chứng cấu trúc đầu vào mà không ghi đè file lớn.
"""

import os
import argparse
import pandas as pd

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ZEEK_COLUMNS = [
    'ts', 'uid', 'id.orig_h', 'id.orig_p', 'id.resp_h', 'id.resp_p',
    'proto', 'service', 'duration', 'orig_bytes', 'resp_bytes',
    'conn_state', 'local_orig', 'local_resp', 'missed_bytes',
    'history', 'orig_pkts', 'orig_ip_bytes', 'resp_pkts',
    'resp_ip_bytes', 'tunnel_parents', 'label', 'detailed-label'
]

SCENARIO_FILES = [
    ("Capture-48-1_Mirai.labeled", "Mirai-48"),
    ("CTU-IoT-Malware-Capture-1-1_conn.log.labeled", "Mirai/Kenjiro"),
    ("CTU-IoT-Malware-Capture-3-1_conn.log.labeled", "Muhstik"),
    ("CTU-IoT-Malware-Capture-9-1_conn.log.labeled", "Hajime"),
    ("Capture-20-1_Torii.labeled", "Torii-1"),
    ("Capture-21-1_Torii.labeled", "Torii-2"),
    ("Capture-8-1_Hakai.labeled", "Hakai"),
    ("CTU-IoT-Malware-Capture-34-1_conn.log.labeled", "Mirai-Var"),
    ("Capture-34-1_conn.log.labeled", "Mirai-Var"),
    ("Capture-42-1_C&C.labeled", "C&C/FileDownload"),
    ("Honeypot-4-1_conn.log.labeled", "Benign-Pure1"),
    ("Honeypot-5-1_conn.log.labeled", "Benign-Pure2"),
]


def build_combined_dataset(output_path: str, dry_run: bool = False):
    print("=" * 80)
    print("  REPRODUCIBILITY: HỢP NHẤT CÁC KỊCH BẢN ZEEK .LABELED THÀNH COMBINED CSV")
    print("=" * 80)

    seen_files = set()
    frames = []
    for fname, tag in SCENARIO_FILES:
        fpath = os.path.join(BASE_DIR, fname)
        if not os.path.exists(fpath) or fname in seen_files:
            continue
        seen_files.add(fname)
        size_mb = os.path.getsize(fpath) / (1024 * 1024)
        print(f"  [+] Tìm thấy: {fname:<48} | tag={tag:<18} | {size_mb:>7.2f} MB")
        if not dry_run:
            df = pd.read_csv(fpath, sep=r'\s+', comment='#', names=ZEEK_COLUMNS, low_memory=False)
            df['scenario_tag'] = tag
            df['label_clean'] = df['label'].astype(str).apply(lambda x: 'Benign' if 'benign' in x.lower() else 'Malicious')
            frames.append(df)

    if dry_run:
        print(f"\n[DRY-RUN] Kiểm chứng thành công {len(seen_files)} tệp nguồn .labeled tại thư mục gốc.")
        return

    combined = pd.concat(frames, ignore_index=True)
    combined.to_csv(output_path, index=False)
    print(f"\n[+] Đã hợp nhất {len(combined):,} dòng từ {len(seen_files)} file nguồn -> {output_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Merge raw IoT-23 .labeled logs into combined CSV")
    parser.add_argument("--output", default=os.path.join(BASE_DIR, "IoT23_Diverse_Combined_1GB.csv"))
    parser.add_argument("--dry-run", action="store_true", help="Only verify raw .labeled source files")
    args = parser.parse_args()
    build_combined_dataset(args.output, dry_run=args.dry_run)
