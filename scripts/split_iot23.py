# -*- coding: utf-8 -*-
"""
Script phân chia bộ dữ liệu Stratosphere IoT-23 theo tỷ lệ chuẩn quốc tế Stratified 80/20.
Học phần: Kiểm thử Xâm nhập (Penetration Testing) - ĐH Bách Khoa, ĐH Đà Nẵng
Nhóm 4: Nguyễn Công Minh & Ngô Văn Công

LƯU Ý VỀ TÍNH TOÀN VẸN VÀ DUNG LƯỢNG KHO MÃ NGUỒN:
- Bộ dữ liệu IoT-23 gốc bao gồm 20 kịch bản mã độc (Malware captures) và 3 kịch bản
  lưu lượng hợp lệ (Benign captures) thu thập bởi Czech Technical University (CTU, 2020),
  tổng dung lượng giải nén vượt quá 8.8 GB (~21 GB file thô).
- Sau khi trích xuất và tiền xử lý, tập train_set.csv (775 MB) và test_set.csv (193 MB)
  có tổng quy mô 5.696.295 bản ghi.
- Theo quy định kích thước tập tin của Git và GitHub (giới hạn tối đa 100 MB/file),
  các file CSV và log thô này được cấu hình trong .gitignore và lưu trữ tại máy trạm
  huấn luyện cục bộ (hoặc tải trực tiếp từ Stratosphere Labs: https://www.stratosphereips.org/datasets-iot23).
- Script này cung cấp phương thức xác định tái tạo 100% hai tập train_set.csv và test_set.csv.
"""

import os
import sys
import time
import argparse
import pandas as pd
from sklearn.model_selection import train_test_split

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)
from nids_encoders import binary_label

DEFAULT_INPUT_CSV = os.path.join(BASE_DIR, "IoT23_Diverse_Combined_1GB.csv")
TRAIN_OUTPUT_CSV = os.path.join(BASE_DIR, "train_set.csv")
TEST_OUTPUT_CSV = os.path.join(BASE_DIR, "test_set.csv")


def split_iot23_dataset(
    input_csv: str,
    train_out: str,
    test_out: str,
    random_state: int = 42,
    mode: str = "stratified",
):
    print("=" * 76)
    print(f"  CHIẾN LƯỢC CHIA TÁCH DỮ LIỆU IOT-23 (MODE={mode.upper()}) CHỐNG DATA LEAKAGE")
    print(f"  Nguồn dữ liệu: {input_csv}")
    print("=" * 76)

    if not os.path.exists(input_csv):
        raise FileNotFoundError(f"Không tìm thấy file nguồn: {input_csv}")

    t0 = time.time()
    print("[*] Đang đọc toàn bộ dữ liệu IoT-23...")
    df = pd.read_csv(input_csv, low_memory=False)
    total_rows = len(df)
    print(f"[+] Đã nạp thành công {total_rows:,} bản ghi trong {time.time() - t0:.2f}s.")

    # Chuẩn hóa nhãn nhị phân qua helper chung
    target_col = 'label' if 'label' in df.columns else df.columns[-1]
    df['target_binary'] = binary_label(df[target_col]).values

    class_counts = df['target_binary'].value_counts()
    print(f"[*] Phân bố toàn cục: Benign (0)={class_counts.get(0, 0):,} ({class_counts.get(0, 0)/total_rows*100:.2f}%), "
          f"Malicious (1)={class_counts.get(1, 0):,} ({class_counts.get(1, 0)/total_rows*100:.2f}%)")

    if mode == "temporal":
        print("\n[*] Thực thi chia tách theo thời gian (80% đầu Train / 20% cuối Test trong từng kịch bản)...")
        if 'scenario_tag' in df.columns:
            tr_parts, te_parts = [], []
            for tag, grp in df.groupby('scenario_tag', sort=False):
                grp_sorted = grp.sort_values('ts', kind='mergesort') if 'ts' in grp.columns else grp
                if len(grp_sorted) < 2:
                    raise ValueError(
                        f"Scenario '{tag}' has only {len(grp_sorted)} row(s); temporal split requires >= 2 rows per scenario"
                    )
                split_idx = max(1, min(len(grp_sorted) - 1, int(len(grp_sorted) * 0.80)))
                tr_parts.append(grp_sorted.iloc[:split_idx])
                te_parts.append(grp_sorted.iloc[split_idx:])
            train_df = pd.concat(tr_parts, ignore_index=True)
            test_df = pd.concat(te_parts, ignore_index=True)
        else:
            df_sorted = df.sort_values('ts', kind='mergesort') if 'ts' in df.columns else df
            if len(df_sorted) < 2:
                raise ValueError("Dataset requires >= 2 rows for temporal split")
            split_idx = max(1, min(len(df_sorted) - 1, int(len(df_sorted) * 0.80)))
            train_df = df_sorted.iloc[:split_idx].reset_index(drop=True)
            test_df = df_sorted.iloc[split_idx:].reset_index(drop=True)
    else:
        print(f"\n[*] Thực thi train_test_split(test_size=0.2, random_state={random_state}, stratify=target)...")
        train_df, test_df = train_test_split(
            df,
            test_size=0.20,
            random_state=random_state,
            stratify=df['target_binary']
        )

    if 'scenario_tag' in df.columns:
        expected_tags = set(df['scenario_tag'].dropna().unique())
        assert expected_tags == set(train_df['scenario_tag'].dropna().unique()), "Thiếu scenario_tag ở tập Train"
        assert expected_tags == set(test_df['scenario_tag'].dropna().unique()), "Thiếu scenario_tag ở tập Test"

    # Loại bỏ cột phụ trợ
    train_df = train_df.drop(columns=['target_binary'])
    test_df = test_df.drop(columns=['target_binary'])

    print(f"[+] Tập Train (80%): {len(train_df):,} dòng.")
    print(f"[+] Tập Test  (20%): {len(test_df):,} dòng.")

    # Lưu kết quả
    print(f"\n[*] Đang ghi tập Train ra: {train_out} ...")
    train_df.to_csv(train_out, index=False)
    print(f"[*] Đang ghi tập Test  ra: {test_out} ...")
    test_df.to_csv(test_out, index=False)

    print("\n[+] HOÀN THÀNH CHIA TÁCH THÀNH CÔNG!")
    print(f"    - Train set: {train_out} ({os.path.getsize(train_out) / (1024*1024):.2f} MB)")
    print(f"    - Test set:  {test_out} ({os.path.getsize(test_out) / (1024*1024):.2f} MB)")


def main():
    parser = argparse.ArgumentParser(description="Chia tách Stratified 80/20 cho bộ dữ liệu Stratosphere IoT-23")
    parser.add_argument("--input", type=str, default=DEFAULT_INPUT_CSV, help="File CSV nguồn")
    parser.add_argument("--train-out", type=str, default=TRAIN_OUTPUT_CSV, help="File train đầu ra")
    parser.add_argument("--test-out", type=str, default=TEST_OUTPUT_CSV, help="File test đầu ra")
    parser.add_argument("--seed", type=int, default=42, help="Random seed phân tầng")
    parser.add_argument("--mode", choices=["temporal", "stratified"], default="stratified", help="Chế độ tách dữ liệu (mặc định stratified 80/20)")
    args = parser.parse_args()

    split_iot23_dataset(args.input, args.train_out, args.test_out, random_state=args.seed, mode=args.mode)


if __name__ == "__main__":
    main()

