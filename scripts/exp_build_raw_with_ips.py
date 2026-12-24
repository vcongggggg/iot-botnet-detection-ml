# -*- coding: utf-8 -*-
"""
Build unfiltered 23-scenario Parquet WITH IP columns (id.orig_h, id.resp_h)
for Roadmap 9-10 experiments:
  - Exp 4: 3-Way Hygiene Ablation (No Filter / Filter Train Only / Filter Both)
  - Exp 3: Capture-Disjoint Split + Dedicated Validation Split
  - Diff 1 (Mục 3.1): Causal 60s sliding-window features per (scenario_tag, id.orig_h)

Does NOT touch data_23s/train_23s.parquet, test_23s.parquet, or canonical bundles.
"""

import gc
import json
import os
import sys
import tarfile
import time
from datetime import datetime

import numpy as np
import pandas as pd

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from nids_encoders import binary_label  # noqa: E402
from scripts.build_23scenarios_dataset import (  # noqa: E402
    ARCHIVE_PATH,
    CAP_PER_SCENARIO,
    CONFLICT_PORT23_TAGS,
    SEED,
    SMALL_FILE_BYTES_THRESHOLD,
    _extract_scenario_tag,
)

OUT_DIR = os.path.join(BASE_DIR, "experiments_9_10")
OUT_PARQUET = os.path.join(OUT_DIR, "raw_23s_with_ips.parquet")
OUT_META = os.path.join(OUT_DIR, "results", "raw_23s_with_ips_meta.json")

KEEP_COLS = [
    "ts", "id.orig_h", "id.resp_h", "id.orig_p", "id.resp_p", "proto",
    "duration", "orig_bytes", "resp_bytes", "conn_state", "history",
    "orig_pkts", "orig_ip_bytes", "resp_pkts", "resp_ip_bytes",
    "label", "detailed-label",
]
KEEP_INDICES = [0, 2, 4, 3, 5, 6, 8, 9, 10, 11, 15, 16, 17, 18, 19, 21, 22]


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
    is_ben = binary_label(df["label"]).values == 0
    is_tcp = (df["proto"].astype(str).str.lower() == "tcp").values
    is_s0 = (df["conn_state"].astype(str) == "S0").values
    is_p23 = df["scenario_tag"].isin(CONFLICT_PORT23_TAGS).values & (
        df["id.resp_p"].astype(str) == "23"
    ).values
    return is_ben & is_tcp & is_s0 & is_p23


def main():
    os.makedirs(os.path.dirname(OUT_META), exist_ok=True)
    if not os.path.exists(ARCHIVE_PATH):
        raise FileNotFoundError(f"Archive not found: {ARCHIVE_PATH}")

    print("=" * 84)
    print("  BUILD UNFILTERED 23-SCENARIO PARQUET WITH IPs (EXPERIMENTS 9-10)")
    print(f"  Archive: {ARCHIVE_PATH}")
    print("=" * 84)

    t0 = time.time()
    rng = np.random.default_rng(SEED)
    frames = []
    seen_tags = set()
    inventory = []

    with tarfile.open(ARCHIVE_PATH, "r|gz", bufsize=1024 * 1024) as tf:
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
            noise_mask = _hygiene_noise_mask(df_s)
            df_s["is_hygiene_noise"] = noise_mask.astype(bool)

            noise_cnt = int(noise_mask.sum())
            inventory.append({
                "scenario_tag": tag,
                "stride": int(stride),
                "raw_lines_est": int(raw_line_est),
                "sampled_rows": int(len(df_s)),
                "hygiene_noise_rows": noise_cnt,
                "unique_src_ips": int(df_s["id.orig_h"].nunique()),
                "unique_dst_ips": int(df_s["id.resp_h"].nunique()),
            })
            print(
                f"  [{len(inventory):>2}/23] {tag:<30} | rows={len(df_s):>7,} | "
                f"noise={noise_cnt:>7,} | srcIPs={df_s['id.orig_h'].nunique():>5,} | {time.time()-tm:.1f}s"
            )
            frames.append(df_s)
            gc.collect()

    assert len(inventory) == 23, f"Expected 23 scenarios, got {len(inventory)}"
    full_df = pd.concat(frames, ignore_index=True)
    del frames
    gc.collect()

    # Optimize string memory via categorical dtype for repeated tags
    for col in ("proto", "conn_state", "label", "detailed-label", "scenario_tag"):
        full_df[col] = full_df[col].astype("category")

    total_rows = int(len(full_df))
    total_noise = int(full_df["is_hygiene_noise"].sum())
    full_df.to_parquet(OUT_PARQUET, index=False, compression="snappy")

    meta = {
        "timestamp": datetime.now().isoformat(),
        "archive_path": ARCHIVE_PATH,
        "output_parquet": os.path.relpath(OUT_PARQUET, BASE_DIR),
        "total_scenarios": len(inventory),
        "total_rows": total_rows,
        "hygiene_noise_rows": total_noise,
        "clean_rows": total_rows - total_noise,
        "seed": SEED,
        "cap_per_scenario": CAP_PER_SCENARIO,
        "elapsed_s": round(time.time() - t0, 2),
        "parquet_bytes": os.path.getsize(OUT_PARQUET),
        "inventory": inventory,
    }
    with open(OUT_META, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)

    print("=" * 84)
    print(f"[+] DONE in {meta['elapsed_s']:.1f}s | rows={total_rows:,} | noise={total_noise:,} | clean={total_rows - total_noise:,}")
    print(f"[+] Saved: {OUT_PARQUET} ({meta['parquet_bytes']:,} bytes)")
    print(f"[+] Meta:  {OUT_META}")


if __name__ == "__main__":
    main()
