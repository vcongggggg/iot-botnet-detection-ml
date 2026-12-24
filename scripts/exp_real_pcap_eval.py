# -*- coding: utf-8 -*-
"""
Experiment 1 (Mục 2.1) & Diff 2 (Mục 3.2):
Replays REAL Zeek conn.log (generated from experiments_9_10/lab_pcap/iot_lab_real.pcap)
through live_demo/live_pcap_bridge.py -> AI NIDS Guardian (:ephemeral) across 3 modes:
  1. ML-Only (auto_block=False, hybrid_l2=False) -> pure LightGBM decision per flow
  2. ML + IP-Blacklist (auto_block=True, hybrid_l2=False)
  3. Hybrid-L2 (auto_block=True, hybrid_l2=True)

Then compares against REAL Suricata (ET Open) alerts from
experiments_9_10/lab_pcap/suricata_out/eve.json on the EXACT SAME PCAP!
"""

import json
import math
import os
import socket
import sys
import threading
import time
from collections import Counter
from datetime import datetime

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

os.environ.setdefault("SOC_ADMIN_TOKEN", "exp-local-token-roadmap-9-10")
from live_demo import ai_nids_guardian_server as guardian  # noqa: E402
from live_demo import live_pcap_bridge as bridge  # noqa: E402

LAB_DIR = os.path.join(BASE_DIR, "experiments_9_10", "lab_pcap")
CONN_LOG = os.path.join(LAB_DIR, "conn.log")
EVE_JSON = os.path.join(LAB_DIR, "suricata_out", "eve.json")
OUT_EXP1 = os.path.join(BASE_DIR, "experiments_9_10", "results", "exp1_real_pcap_zeek.json")
OUT_EXP6 = os.path.join(BASE_DIR, "experiments_9_10", "results", "exp6_suricata_vs_ml.json")
OUT_PNG = os.path.join(BASE_DIR, "experiments_9_10", "results", "fig_exp1_pcap_zeek_suricata.png")

BENIGN_IP = "172.30.99.20"
ATTACK_IP = "172.30.99.30"
VICTIM_IP = "172.30.99.10"


def wilson_ci_95(k, n):
    if n == 0:
        return [0.0, 100.0]
    z = 1.95996
    p = k / n
    denom = 1 + z * z / n
    center = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt((p * (1 - p) + z * z / (4 * n)) / n) / denom
    return [round(max(0.0, center - half) * 100, 3), round(min(1.0, center + half) * 100, 3)]


def parse_zeek_conn_log(path):
    fields = None
    rows = []
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            s = line.strip()
            if not s:
                continue
            if s.startswith("#fields"):
                fields = s.split()[1:]
                continue
            if s.startswith("#"):
                continue
            payload = bridge.parse_zeek_line(s, fields)
            if not payload:
                continue
            parts = s.split("\t")
            raw = dict(zip(fields, parts[:len(fields)])) if fields else {}
            src = payload["src_ip"]
            if src not in (BENIGN_IP, ATTACK_IP):
                continue
            dst_p = int(payload["id.resp_p"])
            is_atk = 1 if src == ATTACK_IP else 0
            # Classify flow category for detailed breakdown
            if is_atk == 0:
                if dst_p == 80: cat = "benign_http_80"
                elif dst_p == 8088: cat = "benign_http_8088"
                elif dst_p == 443: cat = "benign_https_443"
                elif dst_p == 53: cat = "benign_dns_53"
                elif dst_p == 123: cat = "benign_ntp_123"
                elif dst_p == 1883: cat = "benign_mqtt_1883"
                elif dst_p == 22: cat = "benign_ssh_22"
                else: cat = f"benign_other_{dst_p}"
            else:
                if dst_p == 80: cat = "atk_hping3_syn_flood_80"
                elif dst_p == 2323: cat = "atk_telnet_bruteforce_2323"
                elif dst_p in (4444, 6667, 8443): cat = "atk_cnc_l2_ports"
                elif dst_p == 443: cat = "atk_cnc_custom_443"
                else: cat = "atk_nmap_syn_scan"
            rows.append({
                "uid": raw.get("uid", ""),
                "src_ip": src,
                "dst_ip": raw.get("id.resp_h", VICTIM_IP),
                "src_port": int(payload["id.orig_p"]),
                "dst_port": dst_p,
                "proto": str(payload["proto"]).lower(),
                "is_attack": is_atk,
                "category": cat,
                "payload": payload,
            })
    return rows


def reset_guardian(auto_block: bool, hybrid_l2: bool):
    with guardian.soc_lock:
        guardian.soc_state["total_flows"] = 0
        guardian.soc_state["benign_count"] = 0
        guardian.soc_state["malicious_count"] = 0
        guardian.soc_state["blocked_requests"] = 0
        guardian.soc_state["hybrid_l2_blocked"] = 0
        guardian.soc_state["l2_triggered_count"] = 0
        guardian.soc_state["blocked_ips"].clear()
        guardian.soc_state["flow_logs"].clear()
        guardian.soc_state["auto_block_enabled"] = auto_block
        guardian.soc_state["hybrid_l2_enabled"] = hybrid_l2
        guardian.ip_port_history.clear()


def summarize_preds(rows, preds, mode_name):
    y = np.array([r["is_attack"] for r in rows], dtype=int)
    p = np.array(preds, dtype=int)
    tp = int(((y == 1) & (p == 1)).sum())
    fn = int(((y == 1) & (p == 0)).sum())
    fp = int(((y == 0) & (p == 1)).sum())
    tn = int(((y == 0) & (p == 0)).sum())
    n_mal = tp + fn
    n_ben = tn + fp
    tpr = tp / n_mal * 100 if n_mal else 0.0
    fpr = fp / n_ben * 100 if n_ben else 0.0
    prec = tp / (tp + fp) * 100 if (tp + fp) else 0.0
    f1 = 2 * prec * tpr / (prec + tpr) if (prec + tpr) else 0.0

    by_cat = {}
    for cat in sorted(set(r["category"] for r in rows)):
        idxs = [i for i, r in enumerate(rows) if r["category"] == cat]
        det = int(sum(preds[i] for i in idxs))
        tot = len(idxs)
        by_cat[cat] = {
            "flagged": det,
            "total": tot,
            "rate_pct": round(det / tot * 100, 2) if tot else 0.0,
        }

    return {
        "mode": mode_name,
        "total_flows": len(rows),
        "n_attack": n_mal,
        "n_benign": n_ben,
        "TP": tp, "FN": fn, "FP": fp, "TN": tn,
        "tpr_pct": round(tpr, 2),
        "fpr_pct": round(fpr, 2),
        "fpr_wilson95_ci_pct": wilson_ci_95(fp, n_ben),
        "precision_pct": round(prec, 2),
        "f1_pct": round(f1, 2),
        "by_category": by_cat,
    }


def replay_through_guardian(rows, auto_block, hybrid_l2, mode_name):
    reset_guardian(auto_block=auto_block, hybrid_l2=hybrid_l2)
    preds = []
    for r in rows:
        resp = guardian.inspect_single_flow(r["payload"])
        if mode_name == "ML-Only":
            flagged = 1 if resp.get("ml_only_pred") == "Malicious" else 0
        else:
            flagged = 1 if resp.get("action") == "BLOCK" else 0
        preds.append(flagged)
    return summarize_preds(rows, preds, mode_name), preds


def verify_http_bridge_smoke(rows, n_check=50):
    """Send n_check real parsed Zeek rows via live_pcap_bridge.forward_payload() over HTTP
    to verify exact parity between HTTP bridge path and in-process Guardian call."""
    srv = guardian._BoundedThreadingHTTPServer(("127.0.0.1", 0), guardian.GuardianSOCHandler)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    g_url = f"http://127.0.0.1:{port}"
    try:
        sample = rows[:n_check]
        reset_guardian(auto_block=False, hybrid_l2=False)
        http_preds = [
            1 if bridge.forward_payload(g_url, r["payload"]).get("ml_only_pred") == "Malicious" else 0
            for r in sample
        ]
        reset_guardian(auto_block=False, hybrid_l2=False)
        direct_preds = [
            1 if guardian.inspect_single_flow(r["payload"]).get("ml_only_pred") == "Malicious" else 0
            for r in sample
        ]
        matches = sum(a == b for a, b in zip(http_preds, direct_preds))
        assert matches == len(sample), f"HTTP bridge parity mismatch: {matches}/{len(sample)}"
        return {"checked_flows": len(sample), "exact_matches": matches, "parity_pct": 100.0}
    finally:
        srv.shutdown()
        srv.server_close()


def parse_suricata_eve(eve_path, rows):
    raw_tuples = set()
    nocheck_tuples = set()
    threat_tuples = set()
    alert_sigs = Counter()
    total_alerts = 0
    non_checksum_alerts = 0
    threat_only_alerts = 0
    with open(eve_path, "r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                ev = json.loads(line)
            except Exception:
                continue
            if ev.get("event_type") != "alert":
                continue
            total_alerts += 1
            sig = ev.get("alert", {}).get("signature", "unknown")
            alert_sigs[sig] += 1
            sip = ev.get("src_ip", "")
            dip = ev.get("dest_ip", "")
            sp = int(ev.get("src_port", 0) or 0)
            dp = int(ev.get("dest_port", 0) or 0)
            pr = str(ev.get("proto", "")).lower()
            t1, t2 = (sip, sp, dip, dp, pr), (dip, dp, sip, sp, pr)
            raw_tuples.add(t1); raw_tuples.add(t2)
            low = sig.lower()
            is_csum = "invalid checksum" in low
            is_info_or_dec = is_csum or sig.startswith("ET INFO") or sig.startswith("SURICATA ")
            if not is_csum:
                non_checksum_alerts += 1
                nocheck_tuples.add(t1); nocheck_tuples.add(t2)
            if not is_info_or_dec:
                threat_only_alerts += 1
                threat_tuples.add(t1); threat_tuples.add(t2)

    def _eval_set(tset, label):
        preds = [1 if (r["src_ip"], r["src_port"], r["dst_ip"], r["dst_port"], r["proto"]) in tset else 0 for r in rows]
        return summarize_preds(rows, preds, label)

    res_threat = _eval_set(threat_tuples, "Suricata ET (Threat)")
    res_nocheck = _eval_set(nocheck_tuples, "Suricata ET (No-Csum)")
    res_raw = _eval_set(raw_tuples, "Suricata ET (Raw)")
    res_threat["total_eve_alert_events"] = total_alerts
    res_threat["non_checksum_alert_events"] = non_checksum_alerts
    res_threat["threat_only_alert_events"] = threat_only_alerts
    res_threat["non_checksum_summary"] = res_nocheck
    res_threat["raw_including_checksum_summary"] = res_raw
    res_threat["top_signatures"] = [{"signature": s, "count": c} for s, c in alert_sigs.most_common(12)]
    return res_threat


def main():
    assert os.path.exists(CONN_LOG), f"Missing Zeek conn.log: {CONN_LOG}"
    print("=" * 84)
    print("  EXPERIMENT 1 & DIFF 2: REAL PCAP -> ZEEK conn.log -> live_pcap_bridge -> SURICATA")
    print("=" * 84)

    rows = parse_zeek_conn_log(CONN_LOG)
    n_ben = sum(1 for r in rows if r["is_attack"] == 0)
    n_atk = sum(1 for r in rows if r["is_attack"] == 1)
    print(f"[*] Parsed Zeek conn.log: total={len(rows):,} | benign={n_ben:,} | attack={n_atk:,}")
    print("    Categories:", dict(Counter(r["category"] for r in rows)))

    # Verify HTTP bridge parity on 50 real Zeek rows, then evaluate all 2,771 flows x 3 modes in-process
    bridge_check = verify_http_bridge_smoke(rows, n_check=50)
    print(f"[*] live_pcap_bridge HTTP parity check: {bridge_check['exact_matches']}/{bridge_check['checked_flows']} (100.0%)")

    res_ml, _ = replay_through_guardian(rows, auto_block=False, hybrid_l2=False, mode_name="ML-Only")
    res_bl, _ = replay_through_guardian(rows, auto_block=True, hybrid_l2=False, mode_name="ML+Blacklist")
    res_l2, _ = replay_through_guardian(rows, auto_block=True, hybrid_l2=True, mode_name="Hybrid-L2")

    for r in (res_ml, res_bl, res_l2):
        print(f"  [{r['mode']:<13}] TPR={r['tpr_pct']:>6.2f}% ({r['TP']}/{r['n_attack']}) | FPR={r['fpr_pct']:>5.2f}% ({r['FP']}/{r['n_benign']}, CI95={r['fpr_wilson95_ci_pct']}) | F1={r['f1_pct']:>6.2f}%")

    # Save Exp 1
    os.makedirs(os.path.dirname(OUT_EXP1), exist_ok=True)
    exp1_out = {
        "timestamp": datetime.now().isoformat(),
        "pcap_file": "experiments_9_10/lab_pcap/iot_lab_real.pcap",
        "zeek_conn_log": "experiments_9_10/lab_pcap/conn.log",
        "ips": {"victim": VICTIM_IP, "benign": BENIGN_IP, "attacker": ATTACK_IP},
        "http_bridge_parity_check": bridge_check,
        "total_flows": len(rows),
        "n_benign": n_ben,
        "n_attack": n_atk,
        "modes": {"ml_only": res_ml, "ml_blacklist": res_bl, "hybrid_l2": res_l2},
    }
    with open(OUT_EXP1, "w", encoding="utf-8") as f:
        json.dump(exp1_out, f, ensure_ascii=False, indent=2)

    # Parse Suricata comparison if eve.json exists
    res_sur = None
    if os.path.exists(EVE_JSON):
        res_sur = parse_suricata_eve(EVE_JSON, rows)
        print(f"  [Suricata ET  ] TPR={res_sur['tpr_pct']:>6.2f}% ({res_sur['TP']}/{res_sur['n_attack']}) | FPR={res_sur['fpr_pct']:>5.2f}% ({res_sur['FP']}/{res_sur['n_benign']}, CI95={res_sur['fpr_wilson95_ci_pct']}) | F1={res_sur['f1_pct']:>6.2f}% | eve_alerts={res_sur['total_eve_alert_events']}")
        exp6_out = {
            "timestamp": datetime.now().isoformat(),
            "pcap_file": "experiments_9_10/lab_pcap/iot_lab_real.pcap",
            "eve_json": "experiments_9_10/lab_pcap/suricata_out/eve.json",
            "ml_only": res_ml,
            "hybrid_l2": res_l2,
            "suricata_et_open": res_sur,
        }
        with open(OUT_EXP6, "w", encoding="utf-8") as f:
            json.dump(exp6_out, f, ensure_ascii=False, indent=2)

    # Plot comparison chart
    systems = [res_ml, res_bl, res_l2] + ([res_sur] if res_sur else [])
    sys_names = [s["mode"] for s in systems]
    tprs = [s["tpr_pct"] for s in systems]
    fprs = [s["fpr_pct"] for s in systems]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.2, 4.9), dpi=300)
    for ax in (ax1, ax2):
        ax.set_facecolor("white")
        ax.grid(axis="y", linestyle="--", alpha=0.35, color="#94a3b8")

    x = np.arange(len(systems)); w = 0.36
    b1 = ax1.bar(x - w/2, tprs, w, label="TPR (Phát hiện tấn công)", color="#1e3a8a", edgecolor="#0f172a", linewidth=0.5)
    b2 = ax1.bar(x + w/2, fprs, w, label="FPR (Báo động giả)", color="#dc2626", edgecolor="#0f172a", linewidth=0.5)
    for bars in (b1, b2):
        for bar in bars:
            h = bar.get_height()
            ax1.text(bar.get_x() + bar.get_width()/2, h + 1.2, f"{h:.1f}%", ha="center", va="bottom", fontsize=7.8, fontweight="bold")
    ax1.set_xticks(x); ax1.set_xticklabels(sys_names, fontsize=8.8, fontweight="bold")
    ax1.set_ylim(0, 114)
    ax1.set_ylabel("Phần trăm (%)", fontsize=9.5, fontweight="bold")
    ax1.set_title(f"Tổng thể trên {len(rows):,} luồng Zeek thật ({n_ben:,} sạch / {n_atk:,} độc)", fontsize=10.5, fontweight="bold", pad=10)
    ax1.legend(frameon=False, fontsize=8.5)

    # Right: per attack category Recall comparing ML-Only, Hybrid-L2, Suricata
    atk_cats = ["atk_nmap_syn_scan", "atk_hping3_syn_flood_80", "atk_telnet_bruteforce_2323", "atk_cnc_l2_ports", "atk_cnc_custom_443"]
    atk_lbls = ["nmap\nSYN scan", "hping3\nSYN flood", "Telnet\nBruteForce", "C&C\n4444/6667/8443", "C&C raw\nTCP 443"]
    xa = np.arange(len(atk_cats))
    wa = 0.26
    ml_c = [res_ml["by_category"].get(c, {}).get("rate_pct", 0.0) for c in atk_cats]
    l2_c = [res_l2["by_category"].get(c, {}).get("rate_pct", 0.0) for c in atk_cats]
    ax2.bar(xa - wa, ml_c, wa, label="ML-Only", color="#0f766e", edgecolor="#0f172a", linewidth=0.4)
    ax2.bar(xa, l2_c, wa, label="Hybrid-L2", color="#1e3a8a", edgecolor="#0f172a", linewidth=0.4)
    if res_sur:
        su_c = [res_sur["by_category"].get(c, {}).get("rate_pct", 0.0) for c in atk_cats]
        ax2.bar(xa + wa, su_c, wa, label="Suricata ET Open", color="#f59e0b", edgecolor="#0f172a", linewidth=0.4)
    ax2.set_xticks(xa); ax2.set_xticklabels(atk_lbls, fontsize=8.1, fontweight="bold")
    ax2.set_ylim(0, 114)
    ax2.set_ylabel("Tỷ lệ phát hiện (%)", fontsize=9.5, fontweight="bold")
    ax2.set_title("So sánh theo từng loại tấn công thật", fontsize=10.5, fontweight="bold", pad=10)
    ax2.legend(frameon=False, fontsize=8.2)

    fig.suptitle("THỬ NGHIỆM TRÊN GÓI TIN THẬT (DOCKER PCAP -> ZEEK -> live_pcap_bridge vs SURICATA)", fontsize=11.0, fontweight="bold", y=1.02)
    plt.tight_layout()
    plt.savefig(OUT_PNG, dpi=300, facecolor="white", bbox_inches="tight")
    plt.close()
    print(f"[+] Saved: {OUT_EXP1}")
    if res_sur:
        print(f"[+] Saved: {OUT_EXP6}")
    print(f"[+] Saved: {OUT_PNG}")


if __name__ == "__main__":
    main()
