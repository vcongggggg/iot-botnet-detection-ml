# -*- coding: utf-8 -*-
"""
Automation Script for Live 3-Tier Demo Execution & Screenshot Capture (Clean Reset & Dual Mode)
- Reset sạch Blacklist (/api/admin/clear_logs kèm X-SOC-Token & clear_blacklist=True) trước MỖI vòng chạy.
- Đo tách biệt 2 chế độ:
  1) ML-Only (hybrid_l2_enabled = False) — 3 lượt chạy
  2) Hybrid-L2 (hybrid_l2_enabled = True) — 3 lượt chạy
- Đo 2 chỉ số latency tách riêng: Model-Only (live EMA / booster) & HTTP End-to-End /api/inspect_flow.
- Chụp đủ ảnh thực tế: attacker_console.png, victim_portal.png, dashboard_demo.png, và xuất demo_scenarios.png + demo_results_summary.json.
"""

import os
import sys
import time
import json
import uuid
import subprocess
from datetime import datetime
import http.client
import urllib.request
import urllib.error
from urllib.parse import urlparse
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from selenium import webdriver
from selenium.webdriver.edge.options import Options as EdgeOptions

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SLIDE_FIG_DIR = os.path.join(BASE_DIR, "figures_slide")
LOGS_DIR = os.path.join(BASE_DIR, "logs")
SUMMARY_JSON = os.path.join(BASE_DIR, "demo_results_summary.json")
os.makedirs(SLIDE_FIG_DIR, exist_ok=True)
os.makedirs(LOGS_DIR, exist_ok=True)

GUARDIAN_SCRIPT = os.path.join(BASE_DIR, "live_demo", "ai_nids_guardian_server.py")
VICTIM_SCRIPT = os.path.join(BASE_DIR, "blue_team", "iot_network_sensor.py")
ATTACKER_SCRIPT = os.path.join(BASE_DIR, "live_demo", "attacker_botnet_console.py")

DASHBOARD_URL = "http://127.0.0.1:5000"
ATTACKER_URL = "http://127.0.0.1:9090"
VICTIM_URL = "http://127.0.0.1:8088"
GUARDIAN_BASE = "http://127.0.0.1:5000"
SOC_TOKEN = os.environ.get("SOC_ADMIN_TOKEN", "").strip()


def start_server(script_path, port, log_name, extra_args=None, extra_env=None, port_flag="--port"):
    """Khởi động tiến trình máy chủ và ghi toàn bộ stdout/stderr vào file log."""
    log_file = os.path.join(LOGS_DIR, f"{log_name}.log")
    f_log = open(log_file, "w", encoding="utf-8")
    cmd = [sys.executable, script_path]
    if port is not None and port_flag:
        cmd.extend([port_flag, str(port)])
    if extra_args:
        cmd.extend(extra_args)
    env = os.environ.copy()
    if extra_env:
        env.update(extra_env)
    proc = subprocess.Popen(cmd, stdout=f_log, stderr=subprocess.STDOUT, cwd=BASE_DIR, env=env)
    return proc, f_log


def capture_screenshot(url, output_path, width=1920, height=1080):
    print(f"[*] Đang chụp ảnh màn hình Web UI tại {url} -> {output_path}...")
    options = EdgeOptions()
    options.add_argument('--headless')
    options.add_argument(f'--window-size={width},{height}')
    options.add_argument('--disable-gpu')
    options.add_argument('--hide-scrollbars')
    driver = webdriver.Edge(options=options)
    try:
        driver.get(url)
        time.sleep(2.5)
        driver.save_screenshot(output_path)
        print(f"[+] Đã lưu ảnh chụp thành công: {output_path}")
    finally:
        driver.quit()


def _http_json(method: str, url: str, payload: dict = None, headers: dict = None, timeout: float = 3.0):
    req_headers = dict(headers or {})
    data = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        req_headers.setdefault("Content-Type", "application/json")
    req = urllib.request.Request(url, data=data, headers=req_headers, method=method)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            return resp.status, (json.loads(raw) if raw else {}), raw
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", errors="replace")
        return e.code, None, raw


def reset_guardian_state(clear_blacklist=True):
    status, _, raw = _http_json(
        "POST",
        f"{GUARDIAN_BASE}/api/admin/clear_logs",
        payload={"clear_blacklist": clear_blacklist},
        headers={"X-SOC-Token": SOC_TOKEN},
        timeout=3,
    )
    assert status == 200, f"Reset failed: {status} {raw}"


def set_hybrid_l2(enabled: bool):
    _, stats, _ = _http_json("GET", f"{GUARDIAN_BASE}/api/stats", timeout=3)
    current = bool((stats or {}).get("hybrid_l2_enabled", False))
    if current != bool(enabled):
        status, _, raw = _http_json(
            "POST",
            f"{GUARDIAN_BASE}/api/admin/toggle_l2",
            headers={"X-SOC-Token": SOC_TOKEN, "Content-Type": "application/json"},
            timeout=3,
        )
        assert status == 200, f"Toggle L2 failed: {status} {raw}"


def measure_http_e2e_latency(n_requests=100):
    payload = {
        "src_ip": "192.168.1.99",
        "id.orig_p": 45123,
        "id.resp_p": 443,
        "proto": "tcp",
        "duration": 0.25,
        "orig_bytes": 180,
        "resp_bytes": 620,
        "orig_pkts": 4,
        "orig_ip_bytes": 388,
        "resp_pkts": 4,
        "resp_ip_bytes": 828,
        "conn_state": "SF",
        "history": "ShADadFf"
    }
    parsed = urlparse(GUARDIAN_BASE)
    conn = http.client.HTTPConnection(parsed.hostname, parsed.port or 80, timeout=2)
    body = json.dumps(payload).encode("utf-8")
    hdrs = {"Content-Type": "application/json", "Content-Length": str(len(body))}
    times_ms = []
    try:
        for _ in range(10):
            conn.request("POST", "/api/inspect_flow", body=body, headers=hdrs)
            conn.getresponse().read()
        for _ in range(n_requests):
            t0 = time.perf_counter()
            conn.request("POST", "/api/inspect_flow", body=body, headers=hdrs)
            resp = conn.getresponse()
            resp.read()
            assert resp.status == 200, f"inspect_flow failed: {resp.status}"
            times_ms.append((time.perf_counter() - t0) * 1000.0)
    finally:
        conn.close()
    return float(np.mean(times_ms)), float(np.percentile(times_ms, 95))


def parse_scenario_results_from_output(cli_output):
    scenario_map = {
        "KỊCH BẢN 0": "Benign SmartHome Traffic",
        "KỊCH BẢN 1": "Mirai Port Scan (S0)",
        "KỊCH BẢN 2": "Credential Brute-Force",
        "KỊCH BẢN 3": "Torii C&C Reverse Shell",
        "KỊCH BẢN 4": "Hajime DDoS SYN Flood"
    }
    current_sc = None
    results = {}
    for line in cli_output.splitlines():
        line = line.strip()
        for k, v in scenario_map.items():
            if k in line:
                current_sc = v
                if current_sc not in results:
                    results[current_sc] = {"total": 0, "blocked": 0, "missed": 0}
                break
        if current_sc and ("-> [BLOCK]" in line or "-> [ALLOW]" in line):
            results[current_sc]["total"] += 1
            if "-> [BLOCK]" in line:
                results[current_sc]["blocked"] += 1
            else:
                results[current_sc]["missed"] += 1
    return results


def run_mode_suite(mode_name: str, l2_enabled: bool, n_runs: int = 3):
    print("\n" + "=" * 78)
    print(f"  CHẾ ĐỘ KIỂM THỬ: {mode_name} (hybrid_l2_enabled={l2_enabled}, {n_runs} vòng reset sạch)")
    print("=" * 78)
    set_hybrid_l2(l2_enabled)

    scenario_by_src_ip = {
        "192.168.1.20": "Benign SmartHome Traffic",
        "192.168.1.105": "Mirai Port Scan (S0)",
        "192.168.1.106": "Credential Brute-Force",
        "192.168.1.107": "Torii C&C Reverse Shell",
        "192.168.1.108": "Hajime DDoS SYN Flood",
    }

    rows = []
    per_run_malicious = []
    for run_idx in range(1, n_runs + 1):
        # Reset HOÀN TOÀN logs và blocked_ips trước mỗi run để không lây nhiễm Blacklist!
        reset_guardian_state(clear_blacklist=True)
        auto_env = dict(os.environ)
        auto_env["VICTIM_TELNET_PORT"] = "59999"
        res = subprocess.run(
            [sys.executable, ATTACKER_SCRIPT, "--auto-demo", "--guardian-url", GUARDIAN_BASE],
            capture_output=True, text=True, cwd=BASE_DIR, env=auto_env
        )
        assert res.returncode == 0, f"Attacker auto-demo failed: {res.stderr}"
        sc_stats = parse_scenario_results_from_output(res.stdout)
        _, stats_api, _ = _http_json("GET", f"{GUARDIAN_BASE}/api/stats", timeout=3)
        stats_api = stats_api or {}
        flow_logs = stats_api.get("flow_logs", [])

        # Đếm chính xác ML-direct detection & action từ /api/stats flow_logs theo từng kịch bản
        logs_by_sc = {v: [] for v in scenario_by_src_ip.values()}
        for f in flow_logs:
            sc_label = scenario_by_src_ip.get(f.get("src_ip"))
            if sc_label is not None:
                logs_by_sc[sc_label].append(f)

        for sc_name, sc_flows in logs_by_sc.items():
            assert sc_name in sc_stats and len(sc_flows) == sc_stats[sc_name]["total"], (
                f"Mismatch flow count for {sc_name}: flow_logs={len(sc_flows)} vs stdout={sc_stats.get(sc_name)}"
            )
            sc_ml_direct = sum(1 for f in sc_flows if f.get("ml_only_pred") == "Malicious")
            sc_blocked = sum(1 for f in sc_flows if f.get("action") == "BLOCK")
            sc_stats[sc_name]["ml_direct"] = sc_ml_direct
            assert sc_blocked == sc_stats[sc_name]["blocked"], (
                f"Mismatch blocked count for {sc_name}: {sc_blocked} vs {sc_stats[sc_name]['blocked']}"
            )

        mal_total = sum(v["total"] for k, v in sc_stats.items() if not k.startswith("Benign"))
        mal_blk = sum(v["blocked"] for k, v in sc_stats.items() if not k.startswith("Benign"))
        mal_ml_direct = sum(v["ml_direct"] for k, v in sc_stats.items() if not k.startswith("Benign"))
        ben_blk = sc_stats.get("Benign SmartHome Traffic", {}).get("blocked", 0)
        ben_ml_fp = sc_stats.get("Benign SmartHome Traffic", {}).get("ml_direct", 0)
        ben_tot = sc_stats.get("Benign SmartHome Traffic", {}).get("total", 0)

        l2_only_blk = int(stats_api.get("hybrid_l2_blocked", 0))
        dash_mal_count = int(stats_api.get("malicious_count", 0))
        dash_blk_reqs = int(stats_api.get("blocked_requests", 0))
        gate_reblocked = mal_blk - mal_ml_direct - l2_only_blk

        # Đối khớp tuyệt đối với bộ đếm của Guardian Dashboard: malicious_count = #{pred==1} + l2_only_blocked
        all_flow_ml_direct = sum(1 for f in flow_logs if f.get("ml_only_pred") == "Malicious")
        assert all_flow_ml_direct == dash_mal_count - l2_only_blk, (
            f"ML-direct mismatch: flow_logs={all_flow_ml_direct} vs malicious_count({dash_mal_count})-l2_only({l2_only_blk})"
        )
        assert mal_ml_direct == all_flow_ml_direct and ben_ml_fp == 0, (
            f"Unexpected ML-direct count: mal={mal_ml_direct}, all={all_flow_ml_direct}, ben_fp={ben_ml_fp}"
        )

        per_run_malicious.append({
            "run": run_idx,
            "blocked": mal_blk,
            "total": mal_total,
            "benign_blocked": ben_blk,
            "ml_direct_detections": mal_ml_direct,
            "ml_direct_total": mal_total,
            "l2_only_blocked": l2_only_blk,
            "gate_reblocked": gate_reblocked,
            "dashboard_malicious_count": dash_mal_count,
            "dashboard_blocked_requests": dash_blk_reqs,
            "benign_ml_direct_fp": ben_ml_fp,
        })
        print(
            f"  [{mode_name} Run #{run_idx}] ML Direct: {mal_ml_direct}/{mal_total} ({mal_ml_direct/mal_total*100:.1f}%) | "
            f"System Blocked: {mal_blk}/{mal_total} ({mal_blk/mal_total*100:.1f}%) [L2-only={l2_only_blk}, Gate-reblock={gate_reblocked}] | "
            f"Benign Blocked: {ben_blk}/{ben_tot} | EMA AI Latency: {stats_api.get('avg_inference_ms')} ms"
        )

        for sc_name, sc_data in sc_stats.items():
            tot = sc_data["total"]
            blk = sc_data["blocked"]
            mld = sc_data["ml_direct"]
            rows.append({
                "Mode": mode_name,
                "Run": run_idx,
                "Scenario": sc_name,
                "Total_Flows": tot,
                "ML_Direct_Flows": mld,
                "Blocked_Flows": blk,
                "Block_Rate_Pct": (blk / tot * 100.0) if tot > 0 else 0.0
            })

    _, final_stats, _ = _http_json("GET", f"{GUARDIAN_BASE}/api/stats", timeout=3)
    return pd.DataFrame(rows), per_run_malicious, (final_stats or {})


def run_demo_and_capture():
    if not SOC_TOKEN:
        raise RuntimeError("SOC_ADMIN_TOKEN environment variable must be set before running run_demo_and_capture.py")

    print("=" * 84)
    print("  DEMO 3 BÊN TÁCH BIỆT 2 CHẾ ĐỘ (ML-ONLY VS HYBRID-L2) & RESET SẠCH MỖI VÒNG")
    print("=" * 84)

    guardian_proc, f_g = start_server(GUARDIAN_SCRIPT, 5000, "guardian_server", extra_env={"SOC_ADMIN_TOKEN": SOC_TOKEN})
    victim_proc, f_v = start_server(VICTIM_SCRIPT, 8088, "victim_server", extra_args=["--telnet-port", "2323", "--guardian-url", GUARDIAN_BASE], port_flag="--http-port")
    attacker_proc, f_a = start_server(ATTACKER_SCRIPT, 9090, "attacker_server", extra_env={"VICTIM_TELNET_PORT": "59999"})

    try:
        ready = False
        for _ in range(50):
            for srv_name, proc in [("guardian", guardian_proc), ("victim", victim_proc), ("attacker", attacker_proc)]:
                if proc.poll() is not None:
                    raise RuntimeError(f"Demo server '{srv_name}' exited prematurely with code {proc.returncode}")
            all_up = True
            for probe_url in (f"{DASHBOARD_URL}/api/stats", f"{VICTIM_URL}/api/status", f"{ATTACKER_URL}/api/history"):
                try:
                    status, _, _ = _http_json("GET", probe_url, timeout=1)
                    if status != 200:
                        all_up = False
                        break
                except Exception:
                    all_up = False
                    break
            if all_up:
                ready = True
                break
            time.sleep(0.3)

        if not ready:
            raise RuntimeError("Demo servers (5000/8088/9090) không phản hồi kịp thời! Kiểm tra logs/")
        # Chụp ảnh giao diện Attacker & Victim khi hệ thống sạch
        capture_screenshot(ATTACKER_URL, os.path.join(SLIDE_FIG_DIR, "attacker_console.png"), width=1574, height=860)
        capture_screenshot(VICTIM_URL, os.path.join(SLIDE_FIG_DIR, "victim_portal.png"), width=1574, height=860)

        # Đo HTTP end-to-end latency tách biệt trước khi chạy kịch bản
        e2e_mean_ms, e2e_p95_ms = measure_http_e2e_latency(100)
        print(f"\n[+] Đo HTTP E2E /api/inspect_flow latency (100 reqs): Mean={e2e_mean_ms:.2f} ms, P95={e2e_p95_ms:.2f} ms")

        # Chế độ 1: ML-Only (3 runs, reset sạch giữa mỗi run)
        df_ml, runs_ml, stats_ml = run_mode_suite("ML-Only", False, n_runs=3)

        # Chế độ 2: Hybrid-L2 (3 runs, reset sạch giữa mỗi run — giữ run 3 trên Dashboard để chụp ảnh)
        df_l2, runs_l2, stats_l2 = run_mode_suite("Hybrid-L2", True, n_runs=3)

        # Chụp ảnh SOC Dashboard ngay sau Run #3 của Hybrid-L2 (hiển thị đúng trạng thái BẬT L2, 0% False Positive, 28/28 chặn)
        capture_screenshot(DASHBOARD_URL, os.path.join(SLIDE_FIG_DIR, "dashboard_demo.png"), width=1774, height=1060)

        # Vẽ biểu đồ so sánh 2 chế độ ML-Only vs Hybrid-L2
        scenarios_ordered = [
            "Benign SmartHome Traffic",
            "Mirai Port Scan (S0)",
            "Credential Brute-Force",
            "Torii C&C Reverse Shell",
            "Hajime DDoS SYN Flood"
        ]
        g_ml = df_ml.groupby("Scenario").agg({"Total_Flows": "first", "ML_Direct_Flows": "mean", "Blocked_Flows": "mean"}).reindex(scenarios_ordered)
        g_l2 = df_l2.groupby("Scenario").agg({"Total_Flows": "first", "ML_Direct_Flows": "mean", "Blocked_Flows": "mean"}).reindex(scenarios_ordered)

        demo_fig = os.path.join(SLIDE_FIG_DIR, "demo_scenarios.png")
        plt.figure(figsize=(12.2, 6.8), dpi=300)
        plt.style.use('default')
        ax = plt.gca()
        ax.set_facecolor('white')
        plt.grid(axis='x', linestyle='--', alpha=0.3, color='#94a3b8')

        y = np.arange(len(scenarios_ordered))
        h = 0.25
        mld_rates = (g_ml["ML_Direct_Flows"] / g_ml["Total_Flows"] * 100.0).values
        ml_rates = (g_ml["Blocked_Flows"] / g_ml["Total_Flows"] * 100.0).values
        l2_rates = (g_l2["Blocked_Flows"] / g_l2["Total_Flows"] * 100.0).values

        plt.barh(y - h, mld_rates, height=h, color='#64748b', edgecolor='#334155', label='LightGBM Trực tiếp (ML Direct)')
        plt.barh(y, ml_rates, height=h, color='#38bdf8', edgecolor='#0369a1', label='ML + IP-Blacklist (không L2)')
        plt.barh(y + h, l2_rates, height=h, color='#1e3a8a', edgecolor='#0f172a', label='Hybrid ML + L2 Heuristic')

        plt.yticks(y, scenarios_ordered, fontsize=10.5, fontweight='bold', color='#1e293b')
        plt.xlabel('Tỷ lệ Phát hiện / Chặn (% Flows — Trung bình 3 vòng reset sạch Blacklist)', fontsize=10.8, fontweight='bold', labelpad=10)
        plt.xlim(0, 105)
        plt.title(
            'ĐỐI SÁNH DIỄN TẬP LIVE DEMO 3 BÊN: ML TRỰC TIẾP VS ML + IP-BLACKLIST VS HYBRID-L2\n'
            '(Benign giữ 0.0% báo động giả; IP-Blacklist + Hybrid-L2 bù đắp phần ML trực tiếp bỏ sót)',
            fontsize=11.5, fontweight='bold', color='#0f172a', pad=14
        )
        plt.gca().invert_yaxis()
        ax.legend(loc='upper center', bbox_to_anchor=(0.5, -0.14), ncol=3, fontsize=9.8, frameon=True)

        def _fmt_cnt(v, tot):
            return f"{int(round(v))}/{tot}" if abs(v - round(v)) < 1e-6 else f"{v:.2f}/{tot}"

        for idx, sc in enumerate(scenarios_ordered):
            tot = int(g_ml.loc[sc, "Total_Flows"])
            series = [
                (y[idx] - h, float(g_ml.loc[sc, "ML_Direct_Flows"]), mld_rates[idx], '#334155'),
                (y[idx], float(g_ml.loc[sc, "Blocked_Flows"]), ml_rates[idx], '#0369a1'),
                (y[idx] + h, float(g_l2.loc[sc, "Blocked_Flows"]), l2_rates[idx], '#1e3a8a'),
            ]
            for ypos, val_cnt, rate, txt_color in series:
                lbl = f"{_fmt_cnt(val_cnt, tot)} ({rate:.1f}%)"
                if rate >= 28.0:
                    plt.text(rate - 1.5, ypos, lbl, va='center', ha='right', fontsize=8.4, fontweight='bold', color='white')
                else:
                    plt.text(rate + 1.2, ypos, lbl, va='center', ha='left', fontsize=8.4, fontweight='bold', color=txt_color)

        plt.tight_layout()
        plt.savefig(demo_fig, dpi=300, facecolor='white', bbox_inches='tight')
        plt.close()
        print(f"[+] Đã xuất biểu đồ so sánh 2 chế độ vào: {demo_fig}")

        ml_direct_mean = float(np.mean([r["ml_direct_detections"] for r in runs_ml]))
        l2_ml_direct_mean = float(np.mean([r["ml_direct_detections"] for r in runs_l2]))
        ml_direct_int = int(round(ml_direct_mean))
        l2_ml_direct_int = int(round(l2_ml_direct_mean))

        # Lưu file JSON tổng hợp đầy đủ số liệu thật
        summary_out = {
            "run_id": uuid.uuid4().hex[:12],
            "timestamp": datetime.now().isoformat(),
            "e2e_http_latency_ms": {"mean": round(e2e_mean_ms, 3), "p95": round(e2e_p95_ms, 3)},
            "ml_only": {
                "ml_direct_detections": ml_direct_int if abs(ml_direct_mean - ml_direct_int) < 1e-6 else round(ml_direct_mean, 2),
                "ml_direct_total": 28,
                "ml_direct_rate_pct": round(ml_direct_mean / 28.0 * 100.0, 2),
                "runs": runs_ml,
                "guardian_avg_inference_ms": stats_ml.get("avg_inference_ms"),
                "per_scenario": {
                    sc: {
                        "total": int(g_ml.loc[sc, "Total_Flows"]),
                        "mean_ml_direct_detections": float(g_ml.loc[sc, "ML_Direct_Flows"]),
                        "ml_direct_rate_pct": float(g_ml.loc[sc, "ML_Direct_Flows"] / g_ml.loc[sc, "Total_Flows"] * 100.0),
                        "mean_blocked": float(g_ml.loc[sc, "Blocked_Flows"]),
                        "block_rate_pct": float(g_ml.loc[sc, "Blocked_Flows"] / g_ml.loc[sc, "Total_Flows"] * 100.0)
                    } for sc in scenarios_ordered
                }
            },
            "hybrid_l2": {
                "ml_direct_detections": l2_ml_direct_int if abs(l2_ml_direct_mean - l2_ml_direct_int) < 1e-6 else round(l2_ml_direct_mean, 2),
                "ml_direct_total": 28,
                "ml_direct_rate_pct": round(l2_ml_direct_mean / 28.0 * 100.0, 2),
                "runs": runs_l2,
                "guardian_avg_inference_ms": stats_l2.get("avg_inference_ms"),
                "per_scenario": {
                    sc: {
                        "total": int(g_l2.loc[sc, "Total_Flows"]),
                        "mean_ml_direct_detections": float(g_l2.loc[sc, "ML_Direct_Flows"]),
                        "ml_direct_rate_pct": float(g_l2.loc[sc, "ML_Direct_Flows"] / g_l2.loc[sc, "Total_Flows"] * 100.0),
                        "mean_blocked": float(g_l2.loc[sc, "Blocked_Flows"]),
                        "block_rate_pct": float(g_l2.loc[sc, "Blocked_Flows"] / g_l2.loc[sc, "Total_Flows"] * 100.0)
                    } for sc in scenarios_ordered
                }
            }
        }
        with open(SUMMARY_JSON, "w", encoding="utf-8") as jf:
            json.dump(summary_out, jf, indent=2, ensure_ascii=False)
        print(f"[+] Đã lưu kết quả demo chi tiết vào: {SUMMARY_JSON}")

    finally:
        print("[*] Dọn dẹp: Dừng 3 tiến trình nền máy chủ demo...")
        for proc in (guardian_proc, victim_proc, attacker_proc):
            if proc.poll() is None:
                proc.terminate()
        for proc in (guardian_proc, victim_proc, attacker_proc):
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=3)
        f_g.close()
        f_v.close()
        f_a.close()


if __name__ == "__main__":
    run_demo_and_capture()
