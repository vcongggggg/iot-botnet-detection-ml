# -*- coding: utf-8 -*-
"""
Live Zeek conn.log -> AI NIDS Guardian (:5000) -> Real iptables DROP Enforcer.
Runs on the Windows host alongside Docker Compose:
  1. Tails real_packet_lab/logs/conn.log produced by live Zeek 9.0.2 on victim eth0.
  2. Forwards every real flow (skipping victim's own outbound IP) to /api/inspect_flow.
  3. Polls Guardian /api/status every 0.8s and mirrors blocked_ips into real Linux kernel
     `iptables -I INPUT -s <ip> -j DROP` rules inside container `iot-real-victim`.
"""

import argparse
import ipaddress
import json
import os
import subprocess
import sys
import threading
import time
import urllib.request

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from live_demo.live_pcap_bridge import DEFAULT_FIELDS, forward_payload, parse_zeek_line  # noqa: E402
from live_demo.ssrf_guard import safe_urlopen, validate_target_url  # noqa: E402

LAB_NET = ipaddress.ip_network("172.31.99.0/24")
VICTIM_IP = "172.31.99.10"
GATEWAY_IP = "172.31.99.1"
VICTIM_CONTAINER = "iot-real-victim"
DEFAULT_LOG = os.path.join(BASE_DIR, "real_packet_lab", "logs", "conn.log")


def is_enforceable_lab_ip(ip_str: str) -> bool:
    """Allow iptables DROP ONLY for attacker/peer IPs inside 172.31.99.0/24 (never victim/gateway/host/public)."""
    try:
        addr = ipaddress.ip_address(str(ip_str).strip())
    except ValueError:
        return False
    if addr.version != 4 or addr not in LAB_NET:
        return False
    if str(addr) in (VICTIM_IP, GATEWAY_IP, "172.31.99.0", "172.31.99.255"):
        return False
    return True


def _apply_iptables(action_flag: str, ip: str) -> bool:
    cmd = ["docker", "exec", VICTIM_CONTAINER, "iptables", action_flag, "INPUT", "-s", ip, "-j", "DROP"]
    res = subprocess.run(cmd, shell=False, capture_output=True, text=True, timeout=5)
    return res.returncode == 0


_unblock_lock = threading.Lock()
_unblock_grace_until = {}


def is_in_unblock_grace(ip_str: str, now_ts: float = None) -> bool:
    now = time.monotonic() if now_ts is None else now_ts
    with _unblock_lock:
        exp = _unblock_grace_until.get(ip_str)
        if exp is None:
            return False
        if now >= exp:
            _unblock_grace_until.pop(ip_str, None)
            return False
        return True


def sync_iptables_loop(guardian_url: str, stop_event: threading.Event):
    applied = set()
    status_url = guardian_url.rstrip("/") + "/api/stats"
    print(f"[*] iptables enforcer syncing {status_url} -> container {VICTIM_CONTAINER}")
    while not stop_event.is_set():
        try:
            with safe_urlopen(urllib.request.Request(status_url), timeout=2, literal_only=True) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            raw_blocked = data.get("blocked_ips", {})
            keys = raw_blocked.keys() if isinstance(raw_blocked, dict) else raw_blocked
            desired = {str(ip).strip() for ip in keys if is_enforceable_lab_ip(ip)}

            for ip in sorted(desired - applied):
                if _apply_iptables("-I", ip):
                    applied.add(ip)
                    print(f"[IPTABLES DROP ADDED]   {ip} -> inside {VICTIM_CONTAINER}")
            for ip in sorted(applied - desired):
                if _apply_iptables("-D", ip):
                    applied.discard(ip)
                    # Suppress stale buffered Zeek lines for 4s right after Admin Unblock.
                    with _unblock_lock:
                        _unblock_grace_until[ip] = time.monotonic() + 4.0
                    print(f"[IPTABLES DROP REMOVED] {ip} -> inside {VICTIM_CONTAINER}")
        except Exception:
            pass
        stop_event.wait(0.25)


def tail_and_forward(log_path: str, guardian_url: str, stop_event: threading.Event):
    print(f"[*] Waiting for Zeek conn.log at {log_path} ...")
    while not os.path.exists(log_path) and not stop_event.is_set():
        time.sleep(0.3)
    if stop_event.is_set():
        return

    fields = list(DEFAULT_FIELDS)
    f = open(log_path, "r", encoding="utf-8", errors="ignore")
    st = os.fstat(f.fileno())
    cur_ino = st.st_ino
    print(f"[*] Streaming real Zeek flows -> {guardian_url}/api/inspect_flow")
    try:
        while not stop_event.is_set():
            line = f.readline()
            if not line:
                try:
                    nst = os.stat(log_path)
                    if nst.st_ino != cur_ino or nst.st_size < f.tell():
                        f.close()
                        f = open(log_path, "r", encoding="utf-8", errors="ignore")
                        cur_ino = os.fstat(f.fileno()).st_ino
                        fields = list(DEFAULT_FIELDS)
                        continue
                except FileNotFoundError:
                    pass
                time.sleep(0.2)
                continue
            if line.startswith("#fields"):
                fields = line.strip().split()[1:]
                continue
            payload = parse_zeek_line(line, fields)
            if not payload:
                continue
            if not is_enforceable_lab_ip(payload["src_ip"]):
                continue
            if is_in_unblock_grace(payload["src_ip"]):
                continue
            try:
                res = forward_payload(guardian_url, payload)
                print(
                    f"[FLOW] {payload['src_ip']}:{payload['id.orig_p']} -> :{payload['id.resp_p']} "
                    f"({payload['proto']}/{payload['conn_state']}) => {res.get('action')} ({res.get('prediction')})"
                )
            except Exception as exc:
                print(f"[!] Guardian error: {exc}")
    finally:
        f.close()


def main():
    parser = argparse.ArgumentParser(description="Live Zeek conn.log -> Guardian SOC -> iptables enforcer")
    parser.add_argument("--log-path", default=DEFAULT_LOG)
    parser.add_argument("--guardian-url", default="http://127.0.0.1:5050")
    args = parser.parse_args()

    gurl = validate_target_url(args.guardian_url, literal_only=True)
    stop_event = threading.Event()
    t = threading.Thread(target=sync_iptables_loop, args=(gurl, stop_event), daemon=True)
    t.start()
    try:
        tail_and_forward(args.log_path, gurl, stop_event)
    except KeyboardInterrupt:
        print("\n[*] Stopping live Zeek enforcer...")
    finally:
        stop_event.set()
        t.join(timeout=2)


if __name__ == "__main__":
    main()
