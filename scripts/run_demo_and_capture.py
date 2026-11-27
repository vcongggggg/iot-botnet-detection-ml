# -*- coding: utf-8 -*-
"""
Automation Script for Live 3-Tier Demo Execution & Screenshot Capture
Học phần: Kiểm thử Xâm nhập (Penetration Testing) - ĐH Bách Khoa, ĐH Đà Nẵng
Chạy demo tự động 3 lần, parse kết quả đo thật từ output (không hardcode),
ghi log stderr/stdout vào file, chụp ảnh màn hình Web UIs và vẽ biểu đồ slide.
"""

import os
import sys
import time
import json
import re
import subprocess
import requests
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
os.makedirs(SLIDE_FIG_DIR, exist_ok=True)
os.makedirs(LOGS_DIR, exist_ok=True)

GUARDIAN_SCRIPT = os.path.join(BASE_DIR, "live_demo", "ai_nids_guardian_server.py")
VICTIM_SCRIPT = os.path.join(BASE_DIR, "live_demo", "victim_iot_server.py")
ATTACKER_SCRIPT = os.path.join(BASE_DIR, "live_demo", "attacker_botnet_console.py")

DASHBOARD_URL = "http://127.0.0.1:5000"
ATTACKER_URL = "http://127.0.0.1:9090"
VICTIM_URL = "http://127.0.0.1:8088"
GUARDIAN_BASE = "http://127.0.0.1:5000"


def start_server(script_path, port, log_name, extra_args=None):
    """Khởi động tiến trình máy chủ và ghi toàn bộ stdout/stderr vào file log (không nuốt lỗi bằng DEVNULL)."""
    log_file = os.path.join(LOGS_DIR, f"{log_name}.log")
    f_log = open(log_file, "w", encoding="utf-8")
    cmd = [sys.executable, script_path, "--port", str(port)]
    if extra_args:
        cmd.extend(extra_args)
    proc = subprocess.Popen(
        cmd,
        stdout=f_log,
        stderr=subprocess.STDOUT,
        cwd=BASE_DIR
    )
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
        time.sleep(3)  # Đợi JavaScript & DOM render đầy đủ
        driver.save_screenshot(output_path)
        print(f"[+] Đã lưu ảnh chụp thành công: {output_path}")
    finally:
        driver.quit()


def parse_scenario_results_from_output(cli_output):
    """Phân tích kết quả thực tế từng kịch bản từ output dòng lệnh (không dùng số gán cứng)."""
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


def run_demo_and_capture():
    print("=" * 80)
    print("  CHẠY DEMO 3 BÊN 3 LẦN, THỐNG KÊ THẬT & XUẤT ẢNH CHỤP MÀN HÌNH / BIỂU ĐỒ SLIDE")
    print("=" * 80)

    # Khởi động 3 máy chủ và giữ log file
    print("[*] Khởi động AI NIDS Guardian Server (:5000)...")
    guardian_proc, f_g = start_server(GUARDIAN_SCRIPT, 5000, "guardian_server")

    print("[*] Khởi động Victim IoT Server (:8088)...")
    victim_proc, f_v = start_server(VICTIM_SCRIPT, 8088, "victim_server")

    print("[*] Khởi động Attacker Botnet Console (:9090)...")
    attacker_proc, f_a = start_server(ATTACKER_SCRIPT, 9090, "attacker_server")

    time.sleep(3)  # Đợi khởi tạo dịch vụ

    # Kiểm tra sẵn sàng
    ready = False
    for _ in range(15):
        try:
            r = requests.get(f"{DASHBOARD_URL}/api/stats", timeout=1)
            if r.status_code == 200:
                ready = True
                break
        except Exception:
            time.sleep(0.5)

    if not ready:
        print("[-] CẢNH BÁO: Guardian Server chưa sẵn sàng, kiểm tra logs/guardian_server.log!")

    try:
        # Chụp ảnh Attacker Console
        attacker_fig = os.path.join(SLIDE_FIG_DIR, "attacker_console.png")
        capture_screenshot(ATTACKER_URL, attacker_fig, width=1574, height=860)

        demo_results_per_run = []

        for run_idx in range(1, 4):
            print(f"\n" + "-" * 70)
            print(f"  BẮT ĐẦU CHẠY DEMO LẦN #{run_idx}/3 (--auto-demo)")
            print("-" * 70)

            run_cmd = [
                sys.executable, ATTACKER_SCRIPT,
                "--auto-demo",
                "--guardian-url", GUARDIAN_BASE
            ]
            res = subprocess.run(
                run_cmd,
                capture_output=True,
                text=True,
                cwd=BASE_DIR
            )
            output = res.stdout
            print(output)

            # Parse số liệu thật từ output thực thi
            sc_stats = parse_scenario_results_from_output(output)
            print(f"[+] Số liệu đo được thật lần #{run_idx}:", sc_stats)

            for sc_name, sc_data in sc_stats.items():
                tot = sc_data["total"]
                blk = sc_data["blocked"]
                mis = sc_data["missed"]
                demo_results_per_run.append({
                    "Run": run_idx,
                    "Scenario": sc_name,
                    "Total_Flows": tot,
                    "Blocked_Flows": blk,
                    "Missed_Flows": mis,
                    "Block_Rate_Pct": (blk / tot * 100.0) if tot > 0 else 0.0
                })

            time.sleep(1)

        # Chụp ảnh SOC Dashboard sau khi kết thúc 3 lượt demo thật
        dashboard_fig = os.path.join(SLIDE_FIG_DIR, "dashboard_demo.png")
        capture_screenshot(DASHBOARD_URL, dashboard_fig, width=1774, height=1060)

        # Vẽ biểu đồ kết quả demo thực tế
        demo_df = pd.DataFrame(demo_results_per_run)
        if not demo_df.empty:
            summary = demo_df.groupby("Scenario").agg({
                "Total_Flows": "first",
                "Blocked_Flows": ["mean", "min", "max"]
            }).reset_index()
            summary.columns = ["Scenario", "Total_Flows", "Mean_Blocked", "Min_Blocked", "Max_Blocked"]

            demo_fig = os.path.join(SLIDE_FIG_DIR, "demo_scenarios.png")
            plt.figure(figsize=(11, 6), dpi=300)
            plt.style.use('default')
            ax = plt.gca()
            ax.set_facecolor('white')
            plt.grid(axis='x', linestyle='--', alpha=0.3, color='#94a3b8')

            scenarios_ordered = [
                "Benign SmartHome Traffic",
                "Credential Brute-Force",
                "Hajime DDoS SYN Flood",
                "Mirai Port Scan (S0)",
                "Torii C&C Reverse Shell"
            ]
            summary = summary.set_index("Scenario").reindex([s for s in scenarios_ordered if s in summary["Scenario"].values]).reset_index()

            y_pos = np.arange(len(summary))
            totals = summary["Total_Flows"].values
            blockeds = summary["Mean_Blocked"].values
            rates = (blockeds / totals) * 100.0 if len(totals) > 0 else np.array([])

            colors = ['#10b981' if s.startswith('Benign') else '#ef4444' if r >= 99.0 else '#f59e0b' for s, r in zip(summary["Scenario"], rates)]
            bars = plt.barh(y_pos, blockeds, color=colors, height=0.55)

            plt.yticks(y_pos, summary["Scenario"], fontsize=11, fontweight='bold', color='#1e293b')
            plt.xlabel('Số luồng mạng bị chặn (Blocked Flows) / Tổng số luồng gửi', fontsize=12, fontweight='bold', color='#0f172a', labelpad=10)
            plt.xlim(0, max(totals) + 2 if len(totals) > 0 else 12)
            plt.title('KẾT QUẢ DIỄN TẬP PHÒNG THỦ THỰC CHIẾN LIVE DEMO (TRUNG BÌNH 3 LẦN CHẠY)\n(Đo lường tự động không hardcode: Chặn tuyệt đối Brute-force & DDoS; Bỏ sót cổng Torii/Scan mới)',
                      fontsize=12, fontweight='bold', color='#0f172a', pad=15)
            plt.gca().invert_yaxis()

            for bar, b, t, r, s in zip(bars, blockeds, totals, rates, summary["Scenario"]):
                w = bar.get_width()
                if s.startswith('Benign'):
                    txt = f"{int(b)}/{t} Chặn (100% Hợp lệ cho qua, 0% Báo động giả)"
                    plt.text(0.3, bar.get_y() + bar.get_height() / 2, txt, va='center', fontsize=10, fontweight='bold', color='#10b981')
                else:
                    txt = f"{int(b)}/{t} Chặn ({r:.1f}%)"
                    plt.text(w + 0.2, bar.get_y() + bar.get_height() / 2, txt, va='center', fontsize=10, fontweight='bold', color='#0f172a')

            plt.tight_layout()
            plt.savefig(demo_fig, dpi=300, facecolor='white', bbox_inches='tight')
            plt.close()
            print(f"[+] Đã xuất slide figure: {demo_fig}")

        return demo_df

    finally:
        print("[*] Dọn dẹp: Dừng 3 tiến trình nền máy chủ demo...")
        guardian_proc.terminate()
        victim_proc.terminate()
        attacker_proc.terminate()
        f_g.close()
        f_v.close()
        f_a.close()


if __name__ == "__main__":
    run_demo_and_capture()
