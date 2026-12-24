# -*- coding: utf-8 -*-
"""
Multi-protocol IoT Victim Server inside isolated Docker lab (172.28.0.10).
Services:
  - HTTP  :80, :8088 (real JSON/HTML responses, variable sizes)
  - HTTPS :443 (self-signed TLS cert)
  - Telnet:23, :2323 (banner + login prompt)
  - SSH   :22 (SSH-2.0 banner)
  - MQTT  :1883 (minimal MQTT CONNACK/PUBACK responder)
  - DNS   :53 UDP (minimal DNS A-record responder)
  - NTP   :123 UDP (minimal NTPv4 48-byte responder)
  - C&C   :4444, :6667, :8443 (echo/banner TCP listeners for lab testing)
"""

import os
import random
import socket
import ssl
import struct
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BIND = "0.0.0.0"
STOP = threading.Event()


class IoTHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, format, *args):
        return

    def _reply(self, body: bytes, ctype: str = "application/json", code: int = 200):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        rng = random.randint(10, 400)
        if self.path.startswith("/api/sensors"):
            pad = "x" * rng
            body = f'{{"temp":{22 + (rng % 10)},"hum":{45 + (rng % 30)},"pad":"{pad}"}}'.encode()
            self._reply(body)
        elif self.path.startswith("/health"):
            self._reply(b'{"status":"ok"}')
        else:
            pad = "<!-- " + ("iot" * (rng // 3 + 5)) + " -->"
            body = f"<html><body><h1>DUT-SmartCam-Pro-X1</h1><p>Status: OK</p>{pad}</body></html>".encode()
            self._reply(body, "text/html")

    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0") or "0")
        if length > 0:
            self.rfile.read(min(length, 65536))
        body = f'{{"ack":true,"rx":{length},"ts":{int(time.time())}}}'.encode()
        self._reply(body)


def ensure_tls_cert(cert_path="/tmp/lab_cert.pem", key_path="/tmp/lab_key.pem"):
    if not (os.path.exists(cert_path) and os.path.exists(key_path)):
        subprocess.run(
            [
                "openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes",
                "-keyout", key_path, "-out", cert_path, "-days", "2",
                "-subj", "/CN=iot-victim.lab",
            ],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
    return cert_path, key_path


def run_http(port, use_tls=False):
    srv = ThreadingHTTPServer((BIND, port), IoTHandler)
    srv.daemon_threads = True
    if use_tls:
        cert, key = ensure_tls_cert()
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(certfile=cert, keyfile=key)
        srv.socket = ctx.wrap_socket(srv.socket, server_side=True)
    srv.serve_forever()


def _tcp_banner_worker(conn: socket.socket, banner: bytes, mode: str):
    conn.settimeout(2.0)
    try:
        if banner:
            conn.sendall(banner)
        if mode == "mqtt":
            data = conn.recv(1024)
            if data and (data[0] & 0xF0) == 0x10:
                # MQTT CONNACK (type 2, len 2, flags 0, rc 0)
                conn.sendall(b"\x20\x02\x00\x00")
                data2 = conn.recv(1024)
                if data2 and (data2[0] & 0xF0) == 0x30:
                    # PUBACK or short ack
                    conn.sendall(b"\x40\x02\x00\x01")
        elif mode == "telnet":
            conn.recv(256)
            conn.sendall(b"Password: ")
            conn.recv(256)
            conn.sendall(b"\r\nLogin incorrect\r\n")
        elif mode == "cnc":
            data = conn.recv(1024)
            if data:
                conn.sendall(b"OK\n")
        else:
            conn.recv(256)
    except Exception:
        pass
    finally:
        try:
            conn.close()
        except Exception:
            pass


def run_tcp_listener(port: int, banner: bytes, mode: str = "banner"):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind((BIND, port))
    s.listen(128)
    while not STOP.is_set():
        try:
            conn, _ = s.accept()
            threading.Thread(target=_tcp_banner_worker, args=(conn, banner, mode), daemon=True).start()
        except Exception:
            break


def run_dns_udp(port=53):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind((BIND, port))
    while not STOP.is_set():
        try:
            data, addr = s.recvfrom(512)
            if len(data) < 12:
                continue
            txid = data[:2]
            # Find end of QNAME
            idx = 12
            while idx < len(data) and data[idx] != 0:
                idx += data[idx] + 1
            qend = min(len(data), idx + 5)
            question = data[12:qend]
            # Standard response, 1 answer (172.28.0.10, TTL 60)
            header = txid + b"\x81\x80\x00\x01\x00\x01\x00\x00\x00\x00"
            answer = b"\xc0\x0c\x00\x01\x00\x01\x00\x00\x00\x3c\x00\x04" + socket.inet_aton("172.30.99.10")
            s.sendto(header + question + answer, addr)
        except Exception:
            break


def run_ntp_udp(port=123):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind((BIND, port))
    while not STOP.is_set():
        try:
            data, addr = s.recvfrom(128)
            if len(data) < 48:
                continue
            # Minimal NTPv4 server reply (mode 4, stratum 2)
            ntp_now = int(time.time() + 2208988800)
            resp = bytearray(48)
            resp[0] = 0x24  # LI=0, VN=4, Mode=4
            resp[1] = 2     # stratum 2
            resp[2] = 6     # poll
            resp[3] = 0xEC  # precision
            resp[24:32] = data[40:48]  # originate timestamp
            struct.pack_into("!II", resp, 32, ntp_now, 0)  # receive ts
            struct.pack_into("!II", resp, 40, ntp_now, 0)  # transmit ts
            s.sendto(bytes(resp), addr)
        except Exception:
            break


def main():
    threads = [
        threading.Thread(target=run_http, args=(80, False), daemon=True),
        threading.Thread(target=run_http, args=(8088, False), daemon=True),
        threading.Thread(target=run_http, args=(443, True), daemon=True),
        threading.Thread(target=run_tcp_listener, args=(23, b"DUT-IoT login: ", "telnet"), daemon=True),
        threading.Thread(target=run_tcp_listener, args=(2323, b"DUT-SmartCam-Pro-X1 Login: ", "telnet"), daemon=True),
        threading.Thread(target=run_tcp_listener, args=(22, b"SSH-2.0-OpenSSH_9.2p1\r\n", "banner"), daemon=True),
        threading.Thread(target=run_tcp_listener, args=(1883, b"", "mqtt"), daemon=True),
        threading.Thread(target=run_tcp_listener, args=(4444, b"", "cnc"), daemon=True),
        threading.Thread(target=run_tcp_listener, args=(6667, b":lab.irc NOTICE * :ready\r\n", "cnc"), daemon=True),
        threading.Thread(target=run_tcp_listener, args=(8443, b"", "cnc"), daemon=True),
        threading.Thread(target=run_dns_udp, args=(53,), daemon=True),
        threading.Thread(target=run_ntp_udp, args=(123,), daemon=True),
    ]
    for t in threads:
        t.start()
    print("[victim] All services listening on 0.0.0.0 (HTTP 80/8088, HTTPS 443, Telnet 23/2323, SSH 22, MQTT 1883, DNS 53, NTP 123, C&C 4444/6667/8443)", flush=True)
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        STOP.set()


if __name__ == "__main__":
    main()
