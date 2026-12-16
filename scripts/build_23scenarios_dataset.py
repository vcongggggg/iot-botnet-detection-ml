# -*- coding: utf-8 -*-
"""
Build Clean 23-Scenario Stratosphere IoT-23 Dataset (Kich ban B + Data Hygiene)
- Doc streaming truc tiep tu C:\\Users\\ADMIN\\Downloads\\iot_23_datasets_small.tar.gz (khong giai nen >20 GB ra dia).
- Khong cham/khong ghi de train_set.csv / test_set.csv cua he thong 11 kich ban cu.
- Ap dung 1 quy tac Data Hygiene minh bach: loai bo cac dong nhieu gan nhan 'Benign' cho
  luu luong TCP Port 23 trang thai S0 tai Capture-35-1 va Capture-43-1 (trong khi 3 bo
  Honeypot Benign that 4-1/5-1/7-1 co 0 dong Port 23 va Capture-1-1/9-1 gan 100% Malicious
  cho cung vector 12 dac trung nay).
- Luu song song ca train_23s.parquet, test_23s.parquet (da loc hygiene) va
  test_23s_raw_unfiltered.parquet (chua loc, 0% trung lap Train) de bao cao trung thuc 2 goc nhin.
"""

import argparse
import gc
import json
import os
import sys
import tarfile
import time
from datetime import datetime

import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from nids_encoders import binary_label  # noqa: E402

ARCHIVE_PATH = r"C:\Users\ADMIN\Downloads\iot_23_datasets_small.tar.gz"
OUT_DIR = os.path.join(BASE_DIR, "data_23s")
CAP_PER_SCENARIO = 250_000
SMALL_FILE_BYTES_THRESHOLD = 45_000_000  # <= ~45 MB (~300k dong) -> doc 100%
SEED = 42

TRAIN_PARQUET = os.path.join(OUT_DIR, "train_23s.parquet")
TEST_PARQUET = os.path.join(OUT_DIR, "test_23s.parquet")
TEST_RAW_PARQUET = os.path.join(OUT_DIR, "test_23s_raw_unfiltered.parquet")
INVENTORY_CSV = os.path.join(OUT_DIR, "scenario_inventory_23.csv")
HYGIENE_JSON = os.path.join(OUT_DIR, "hygiene_audit.json")

BASELINE_11_TAGS = {
    "CTU-IoT-Malware-Capture-48-1",
    "CTU-IoT-Malware-Capture-1-1",
    "CTU-IoT-Malware-Capture-3-1",
    "CTU-IoT-Malware-Capture-9-1",
    "CTU-IoT-Malware-Capture-20-1",
    "CTU-IoT-Malware-Capture-21-1",
    "CTU-IoT-Malware-Capture-8-1",
    "CTU-IoT-Malware-Capture-34-1",
    "CTU-IoT-Malware-Capture-42-1",
    "CTU-Honeypot-Capture-4-1",
    "CTU-Honeypot-Capture-5-1",
}

CONFLICT_PORT23_TAGS = {
    "CTU-IoT-Malware-Capture-35-1",
    "CTU-IoT-Malware-Capture-43-1",
}
HYGIENE_RULE_DESC = (
    "Drop S0 TCP Benign noise: (Capture-35-1 & Capture-43-1 TCP Port 23 S0 Benign); "
    "keep Capture-33-1 intact to preserve high-port Benign anchors"
)

KEEP_COLS = [
    "ts", "id.orig_p", "id.resp_p", "proto", "duration",
    "orig_bytes", "resp_bytes", "conn_state", "history",
    "orig_pkts", "orig_ip_bytes", "resp_pkts", "resp_ip_bytes",
    "label", "detailed-label",
]
KEEP_INDICES = [0, 3, 5, 6, 8, 9, 10, 11, 15, 16, 17, 18, 19, 21, 22]


def _extract_scenario_tag(member_name: str) -> str:
    parts = member_name.replace("\\", "/").split("/")
    for p in parts:
        if p.startswith("CTU-IoT-Malware-Capture-") or p.startswith("CTU-Honeypot-Capture-"):
            return p
    return parts[-3] if len(parts) >= 3 else member_name


def _parse_selected_lines(raw_lines, col_lists):
    for b_line in raw_lines:
        if not b_line or b_line.startswith(b"#"):
            continue
        s = b_line.decode("utf-8", errors="ignore").strip()
        if not s or s.startswith("#"):
            continue
        parts = s.split()
        if len(parts) < 23:
            continue
        for out_lst, idx in zip(col_lists, KEEP_INDICES):
            out_lst.append(parts[idx])


def _hygiene_noise_mask(df: pd.DataFrame) -> np.ndarray:
    """Xac dinh cac dong xung dot nhan Port 23 S0 Benign tai Capture-35-1 va Capture-43-1 (giu Capture-33-1)."""
    is_ben = binary_label(df["label"]).values == 0
    is_tcp = (df["proto"].astype(str).str.lower() == "tcp").values
    is_s0 = (df["conn_state"].astype(str) == "S0").values
    is_p23_noise = df["scenario_tag"].isin(CONFLICT_PORT23_TAGS).values & (df["id.resp_p"].astype(str) == "23").values
    return is_ben & is_tcp & is_s0 & is_p23_noise


def build_dataset(archive_path: str = ARCHIVE_PATH, from_parquet: str | None = None):
    os.makedirs(OUT_DIR, exist_ok=True)
    t0 = time.time()

    if from_parquet:
        if not os.path.exists(from_parquet):
            raise FileNotFoundError(f"Khong tim thay parquet nguon: {from_parquet}")
        print("=" * 90)
        print("  BUILD 23-SCENARIO DATASET FROM PARQUET + DATA HYGIENE AUDIT")
        print(f"  Parquet: {from_parquet}")
        print("=" * 90)
        full_raw = pd.read_parquet(from_parquet)
        prev_inv_path = os.path.join(os.path.dirname(from_parquet), "scenario_inventory_23.csv")
        prev_meta = {}
        if os.path.exists(prev_inv_path):
            for _, r in pd.read_csv(prev_inv_path).iterrows():
                prev_meta[r["Scenario_Tag"]] = r
        inv_rows = []
        for tag, df_s in full_raw.groupby("scenario_tag", sort=False):
            y_s = binary_label(df_s["label"]).values
            noise_cnt = int(np.sum(_hygiene_noise_mask(df_s)))
            pm = prev_meta.get(tag)
            inv_rows.append({
                "Scenario_Tag": tag,
                "In_Baseline_11": tag in BASELINE_11_TAGS,
                "Size_MB": float(pm["Size_MB"]) if pm is not None else 0.0,
                "Raw_Lines_Est": int(pm["Raw_Lines_Est"]) if pm is not None else int(len(df_s)),
                "Stride": int(pm["Stride"]) if pm is not None else 1,
                "Sampled_Raw_Rows": int(len(df_s)),
                "Hygiene_Dropped_Noise_Rows": noise_cnt,
                "Clean_Kept_Rows": int(len(df_s) - noise_cnt),
                "Malicious_Rows": int(np.sum(y_s == 1)),
                "Clean_Benign_Rows": int(np.sum(y_s == 0) - noise_cnt),
                "Top_Detailed_Labels": "; ".join(f"{k}:{v}" for k, v in df_s["detailed-label"].value_counts().head(3).items()),
            })
        assert len(inv_rows) == 23, f"Expected 23 scenarios, got {len(inv_rows)}"
    else:
        if not os.path.exists(archive_path):
            raise FileNotFoundError(f"Khong tim thay archive IoT-23: {archive_path}")

        print("=" * 90)
        print("  BUILD 23-SCENARIO DATASET (STREAMING CAPPED=250K + DATA HYGIENE AUDIT)")
        print(f"  Archive: {archive_path}")
        print("=" * 90)

        rng = np.random.default_rng(SEED)
        frames = []
        inv_rows = []
        seen_tags = set()

        with tarfile.open(archive_path, "r|gz", bufsize=1024 * 1024) as tf:
            for member in tf:
                if not member.isfile():
                    continue
                norm_name = member.name.replace("\\", "/")
                if not norm_name.endswith("conn.log.labeled"):
                    continue

                tag = _extract_scenario_tag(norm_name)
                if tag in seen_tags:
                    continue
                seen_tags.add(tag)

                fobj = tf.extractfile(member)
                if fobj is None:
                    continue

                tm = time.time()
                size_bytes = int(member.size or 0)
                size_mb = size_bytes / (1024 * 1024)
                col_lists = [[] for _ in KEEP_COLS]
                raw_line_est = 0

                if size_bytes <= SMALL_FILE_BYTES_THRESHOLD:
                    stride = 1
                    data = fobj.read()
                    lines = data.split(b"\n")
                    raw_line_est = sum(1 for ln in lines if ln and not ln.startswith(b"#"))
                    _parse_selected_lines(lines, col_lists)
                    del data, lines
                else:
                    est_lines = max(1.0, size_bytes / 135.0)
                    stride = max(1, int(est_lines / 320_000))
                    rem = b""
                    chunk_size = 16 * 1024 * 1024
                    offset = 0
                    while True:
                        chunk = fobj.read(chunk_size)
                        if not chunk:
                            break
                        buf = rem + chunk
                        last_nl = buf.rfind(b"\n")
                        if last_nl == -1:
                            rem = buf
                            continue
                        block = buf[:last_nl]
                        rem = buf[last_nl + 1:]
                        lines = block.split(b"\n")
                        raw_line_est += len(lines)
                        start_idx = (-offset) % stride
                        if start_idx < len(lines):
                            _parse_selected_lines(lines[start_idx::stride], col_lists)
                        offset = (offset + len(lines)) % stride
                        del buf, block, lines
                    if rem:
                        raw_line_est += 1
                        if offset % stride == 0:
                            _parse_selected_lines([rem], col_lists)

                df_s = pd.DataFrame({c: lst for c, lst in zip(KEEP_COLS, col_lists)})
                del col_lists

                if len(df_s) > CAP_PER_SCENARIO:
                    take_idx = np.sort(rng.choice(len(df_s), size=CAP_PER_SCENARIO, replace=False))
                    df_s = df_s.iloc[take_idx].reset_index(drop=True)

                df_s["scenario_tag"] = tag
                y_s = binary_label(df_s["label"]).values
                noise_cnt = int(np.sum(_hygiene_noise_mask(df_s)))

                inv_rows.append({
                    "Scenario_Tag": tag,
                    "In_Baseline_11": tag in BASELINE_11_TAGS,
                    "Size_MB": round(size_mb, 2),
                    "Raw_Lines_Est": int(raw_line_est),
                    "Stride": int(stride),
                    "Sampled_Raw_Rows": int(len(df_s)),
                    "Hygiene_Dropped_Noise_Rows": noise_cnt,
                    "Clean_Kept_Rows": int(len(df_s) - noise_cnt),
                    "Malicious_Rows": int(np.sum(y_s == 1)),
                    "Clean_Benign_Rows": int(np.sum(y_s == 0) - noise_cnt),
                    "Top_Detailed_Labels": "; ".join(f"{k}:{v}" for k, v in df_s["detailed-label"].value_counts().head(3).items()),
                })
                print(
                    f"  [{len(inv_rows):>2}] {tag:<30} | {'OLD-11' if tag in BASELINE_11_TAGS else 'NEW-12'} | "
                    f"sampled={len(df_s):>7,} | hygiene_drop={noise_cnt:>7,} | clean={len(df_s)-noise_cnt:>7,} | {time.time()-tm:.1f}s"
                )
                frames.append(df_s)
                gc.collect()

        assert len(inv_rows) == 23, f"Expected 23 scenarios, got {len(inv_rows)}"

        full_raw = pd.concat(frames, ignore_index=True)
        del frames
        gc.collect()

    # Chia Stratified 80/20 truoc, sau do moi ap dung loc Data Hygiene tren ca 2 tap -> 0% ro ri
    y_all = binary_label(full_raw["label"]).values
    strat_raw = full_raw["scenario_tag"].astype(str) + "_" + pd.Series(y_all).astype(str)
    vc = strat_raw.value_counts()
    rare_keys = set(vc[vc < 2].index)
    strat_safe = strat_raw.where(~strat_raw.isin(rare_keys), "RARE_" + pd.Series(y_all).astype(str))

    tr_idx, te_idx = train_test_split(
        np.arange(len(full_raw)),
        test_size=0.20,
        random_state=SEED,
        stratify=strat_safe,
    )
    train_raw = full_raw.iloc[tr_idx].reset_index(drop=True)
    test_raw = full_raw.iloc[te_idx].reset_index(drop=True)
    del full_raw, strat_raw, strat_safe
    gc.collect()

    tr_noise = _hygiene_noise_mask(train_raw)
    te_noise = _hygiene_noise_mask(test_raw)

    train_clean = train_raw.loc[~tr_noise].reset_index(drop=True)
    test_clean = test_raw.loc[~te_noise].reset_index(drop=True)

    # Xac minh 100% du 23 kich ban van con mat o ca Train va Test sau khi loc
    assert len(set(train_clean["scenario_tag"].unique())) == 23
    assert len(set(test_clean["scenario_tag"].unique())) == 23

    train_clean.to_parquet(TRAIN_PARQUET, index=False, compression="zstd")
    test_clean.to_parquet(TEST_PARQUET, index=False, compression="zstd")
    test_raw.to_parquet(TEST_RAW_PARQUET, index=False, compression="zstd")

    inv_df = pd.DataFrame(inv_rows).sort_values(["In_Baseline_11", "Raw_Lines_Est"], ascending=[False, False])
    inv_df.to_csv(INVENTORY_CSV, index=False, encoding="utf-8-sig")

    y_tr_c = binary_label(train_clean["label"]).values
    y_te_c = binary_label(test_clean["label"]).values
    audit = {
        "timestamp": datetime.now().isoformat(),
        "total_scenarios": 23,
        "cap_per_scenario": CAP_PER_SCENARIO,
        "hygiene_rule": HYGIENE_RULE_DESC,
        "train_raw_rows": int(len(train_raw)),
        "train_hygiene_dropped": int(np.sum(tr_noise)),
        "train_clean_rows": int(len(train_clean)),
        "train_malicious": int(np.sum(y_tr_c == 1)),
        "train_benign": int(np.sum(y_tr_c == 0)),
        "test_raw_rows": int(len(test_raw)),
        "test_hygiene_dropped": int(np.sum(te_noise)),
        "test_clean_rows": int(len(test_clean)),
        "test_malicious": int(np.sum(y_te_c == 1)),
        "test_benign": int(np.sum(y_te_c == 0)),
        "elapsed_s": round(time.time() - t0, 1),
    }
    with open(HYGIENE_JSON, "w", encoding="utf-8") as f:
        json.dump(audit, f, indent=2, ensure_ascii=False)

    print("\n[+] HOAN THANH BUILD 23-SCENARIO DATASET!")
    print(f"    - Train clean : {len(train_clean):,} dong (dropped {int(np.sum(tr_noise)):,}) -> {TRAIN_PARQUET}")
    print(f"    - Test clean  : {len(test_clean):,} dong (dropped {int(np.sum(te_noise)):,}) -> {TEST_PARQUET}")
    print(f"    - Test raw    : {len(test_raw):,} dong -> {TEST_RAW_PARQUET}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build 23-scenario IoT-23 Parquet dataset")
    parser.add_argument("--archive", default=ARCHIVE_PATH)
    parser.add_argument("--from-parquet", default=None, help="Rebuild split+hygiene from pre-extracted raw 23s parquet")
    args = parser.parse_args()
    build_dataset(archive_path=args.archive, from_parquet=args.from_parquet)
