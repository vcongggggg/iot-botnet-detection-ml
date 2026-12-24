# -*- coding: utf-8 -*-
"""
Generates >= 2,200 real, diverse benign network flows to lab_victim (172.28.0.10):
  - HTTP GET/POST on :80 and :8088  (700 flows)
  - HTTPS TLS GET/POST on :443      (450 flows)
  - DNS UDP queries on :53          (450 flows)
  - NTP UDP sync requests on :123   (300 flows)
  - MQTT TCP telemetry on :1883     (250 flows)
  - Normal SSH banner/handshake :22 (100 flows)
Total: 2,250 real flows.
"""

import json
import os
import random
import socket
import ssl
import struct
import sys
import time
import urllib.request

TARGET = os.environ.get("VICTIM_IP", "172.30.99.10")
RNG = random.Random(2026)

TLS_CTX = ssl.create_default_context()
TLS_CTX.check_hostname = False
TLS_CTX.verify_mode = ssl.CERT_NONE


def http_flow(port, use_tls=False):
    scheme = "https" if use_tls else "http"
    choice = RNG.choice(["get_root", "get_sensors", "get_health", "post_telemetry"])
    if choice == "get_root":
        url = f"{scheme}://{TARGET}:{port}/"
        req = urllib.request.Request(url, method="GET")
    elif choice == "get_sensors":
        url = f"{scheme}://{TARGET}:{port}/api/sensors?dev=cam{RNG.randint(1,5)}"
        req = urllib.request.Request(url, method="GET")
    elif choice == "get_health":
        url = f"{scheme}://{TARGET}:{port}/health"
        req = urllib.request.Request(url, method="GET")
    else:
        url = f"{scheme}://{TARGET}:{port}/api/telemetry"
        payload = json.dumps({
            "device": f"cam-{RNG.randint(1,8)}",
            "temp": round(RNG.uniform(20.0, 32.0), 1),
            "hum": round(RNG.uniform(40.0, 75.0), 1),
            "note": "ok-" * RNG.randint(1, 20),
        }).encode()
        req = urllib.request.Request(
            url, data=payload, method="POST",
            headers={"Content-Type": "application/json"},
        )
    kw = {"timeout": 3}
    if use_tls:
        kw["context"] = TLS_CTX
    with urllib.request.urlopen(req, **kw) as resp:
        resp.read()


def dns_flow():
    txid = struct.pack("!H", RNG.randint(0, 65535))
    domain = RNG.choice([
        "ntp.pool.org", "iot.vendor.local", "telemetry.home.lan",
        "updates.smartcam.local", "mqtt.broker.lan", "api.weather.local",
    ])
    qname = b"".join(bytes([len(part)]) + part.encode() for part in domain.split(".")) + b"\x00"
    pkt = txid + b"\x01\x00\x00\x01\x00\x00\x00\x00\x00\x00" + qname + b"\x00\x01\x00\x01"
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.settimeout(1.5)
    try:
        s.sendto(pkt, (TARGET, 53))
        s.recvfrom(512)
    finally:
        s.close()


def ntp_flow():
    pkt = b"\x1b" + b"\x00" * 47  # NTPv3 client request
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.settimeout(1.5)
    try:
        s.sendto(pkt, (TARGET, 123))
        s.recvfrom(128)
    finally:
        s.close()


def mqtt_flow():
    cid = f"cam{RNG.randint(100,999)}".encode()
    # Minimal MQTT 3.1.1 CONNECT packet
    var_hdr = b"\x00\x04MQTT\x04\x02\x00\x3c"
    payload = struct.pack("!H", len(cid)) + cid
    rem = var_hdr + payload
    connect_pkt = b"\x10" + bytes([len(rem)]) + rem
    topic = b"home/cam/temp"
    msg = f'{{"t":{round(RNG.uniform(20,30),1)}}}'.encode()
    pub_rem = struct.pack("!H", len(topic)) + topic + msg
    pub_pkt = b"\x30" + bytes([len(pub_rem)]) + pub_rem
    s = socket.create_connection((TARGET, 1883), timeout=2.0)
    try:
        s.sendall(connect_pkt)
        s.recv(64)
        s.sendall(pub_pkt)
        s.recv(64)
    finally:
        s.close()


def ssh_flow():
    s = socket.create_connection((TARGET, 22), timeout=2.0)
    try:
        s.recv(128)
        s.sendall(b"SSH-2.0-OpenSSH_9.2p1\r\n")
        time.sleep(0.01)
    finally:
        s.close()


def main():
    plan = [
        ("http_80",   lambda: http_flow(80, False),   350),
        ("http_8088", lambda: http_flow(8088, False), 350),
        ("https_443", lambda: http_flow(443, True),   450),
        ("dns_53",    dns_flow,                       450),
        ("ntp_123",   ntp_flow,                       300),
        ("mqtt_1883", mqtt_flow,                      250),
        ("ssh_22",    ssh_flow,                       100),
    ]
    tasks = []
    for name, fn, count in plan:
        tasks.extend([(name, fn)] * count)
    RNG.shuffle(tasks)

    ok, err = {}, {}
    t0 = time.time()
    for name, fn in tasks:
        try:
            fn()
            ok[name] = ok.get(name, 0) + 1
        except Exception as exc:
            err[name] = err.get(name, 0) + 1
            if err[name] <= 2:
                print(f"[benign WARN] {name}: {exc}", flush=True)
        time.sleep(0.002)

    total_ok = sum(ok.values())
    total_err = sum(err.values())
    print(f"[benign] DONE in {time.time()-t0:.1f}s | ok={total_ok} | err={total_err} | detail={ok}", flush=True)
    if total_ok < 2000:
        sys.exit(1)


if __name__ == "__main__":
    main()
