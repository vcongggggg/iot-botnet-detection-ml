# -*- coding: utf-8 -*-
"""
Lightweight Real-Time Zeek conn.log Bridge for AI NIDS Guardian (:5000)
Đọc luồng kết nối thực từ Zeek conn.log (tail -f) hoặc chế độ --dry-run mẫu
và đẩy trực tiếp sang endpoint /api/inspect_flow.
"""

import os
import time
import json
import argparse
import urllib.request

DEFAULT_FIELDS = [
    'ts', 'uid', 'id.orig_h', 'id.orig_p', 'id.resp_h', 'id.resp_p',
    'proto', 'service', 'duration', 'orig_bytes', 'resp_bytes',
    'conn_state', 'local_orig', 'local_resp', 'missed_bytes',
    'history', 'orig_pkts', 'orig_ip_bytes', 'resp_pkts',
    'resp_ip_bytes', 'tunnel_parents'
]


def _clean_num(val):
    return 0 if val in (None, "", "-", "(empty)") else val


def parse_zeek_line(line: str, fields=None):
    fields = fields or DEFAULT_FIELDS
    line = line.strip()
    if not line or line.startswith("#"):
        return None
    parts = line.split("\t")
    if len(parts) < 20:
        parts = line.split()
    if len(parts) < 20:
        return None
    row = dict(zip(fields, parts[:len(fields)]))
    return {
        "src_ip": row.get("id.orig_h", "0.0.0.0"),
        "id.orig_p": _clean_num(row.get("id.orig_p", 0)),
        "id.resp_p": _clean_num(row.get("id.resp_p", 0)),
        "proto": row.get("proto", "tcp"),
        "duration": _clean_num(row.get("duration", 0)),
        "orig_bytes": _clean_num(row.get("orig_bytes", 0)),
        "resp_bytes": _clean_num(row.get("resp_bytes", 0)),
        "orig_pkts": _clean_num(row.get("orig_pkts", 0)),
        "orig_ip_bytes": _clean_num(row.get("orig_ip_bytes", 0)),
        "resp_pkts": _clean_num(row.get("resp_pkts", 0)),
        "resp_ip_bytes": _clean_num(row.get("resp_ip_bytes", 0)),
        "conn_state": row.get("conn_state", "S0"),
        "history": row.get("history", "-"),
    }


def forward_payload(guardian_url: str, payload: dict):
    url = guardian_url.rstrip("/") + "/api/inspect_flow"
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST"
    )
    with urllib.request.urlopen(req, timeout=2) as resp:
        return json.loads(resp.read().decode("utf-8"))


def tail_zeek_log(log_path: str, guardian_url: str, dry_run: bool = False):
    sample_line = "1545403850.0\tC123\t192.168.1.105\t45123\t192.168.1.50\t23\ttcp\t-\t0.00\t0\t0\tS0\t-\t-\t0\tS\t1\t60\t0\t0\t-"
    if dry_run:
        parsed = parse_zeek_line(sample_line)
        print("[DRY-RUN] Parsed Zeek conn.log line:", json.dumps(parsed))
        return

    if not os.path.exists(log_path):
        raise FileNotFoundError(f"Không tìm thấy Zeek conn.log tại: {log_path}")

    fields = list(DEFAULT_FIELDS)
    print(f"[*] Đang theo dõi Zeek log {log_path} -> {guardian_url}...")
    with open(log_path, "r", encoding="utf-8", errors="ignore") as f:
        while True:
            line = f.readline()
            if not line:
                time.sleep(0.2)
                continue
            if line.startswith("#fields"):
                fields = line.strip().split()[1:]
                continue
            payload = parse_zeek_line(line, fields)
            if payload:
                try:
                    res = forward_payload(guardian_url, payload)
                    print(f"[{res.get('action')}] {payload['src_ip']} -> :{payload['id.resp_p']} ({res.get('prediction')})")
                except Exception as exc:
                    print(f"[!] Guardian unreachable ({guardian_url}): {exc}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Real-time Zeek conn.log bridge for AI NIDS Guardian")
    parser.add_argument("--log-path", default="conn.log", help="Đường dẫn tới Zeek conn.log")
    parser.add_argument("--guardian-url", default="http://127.0.0.1:5000", help="URL Guardian API")
    parser.add_argument("--dry-run", action="store_true", help="Parse thử 1 dòng Zeek mẫu không gửi HTTP")
    args = parser.parse_args()
    tail_zeek_log(args.log_path, args.guardian_url, dry_run=args.dry_run)
