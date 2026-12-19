# -*- coding: utf-8 -*-
"""
BLUE TEAM — REAL TCP/UDP INLINE NETWORK SENSOR & VICTIM IoT GATEWAY (MÁY 1)
Đứng chắn trước thiết bị IoT (DUT-SmartCam-Pro-X1), tiếp nhận kết nối TCP/UDP/HTTP thật
từ mạng LAN hoặc localhost, tự đo đạc đặc trưng luồng mạng ở tầng socket (không dùng
scapy/Npcap/Admin), chuyển nội bộ sang AI NIDS Guardian (127.0.0.1:5000) và thực thi:
- HTTP 403 / 503 Fail-Closed ở cổng HTTP 8088 (không rò rỉ điểm AI hay nhãn phân loại).
- TCP RST (SO_LINGER abortive close) ở cổng Telnet 2323 và các cổng IoT/C&C cảm biến.
- Silent Drop ở cổng UDP 1230.
"""

import argparse
import json
import os
import random
import socket
import struct
import sys
import threading
import time
import urllib.request
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from live_demo.ssrf_guard import safe_urlopen, validate_target_url  # noqa: E402
from live_demo.victim_iot_server import render_iot_portal_html  # noqa: E402

MAX_BODY_BYTES = 1_048_576
ALLOWED_USER_ACTIONS = {"sync_ntp", "send_mqtt", "toggle_lock"}
DEFAULT_SENSOR_PORTS = (2222, 5555, 7547, 8080, 37215, 52869, 4444, 6667, 8443)
CNC_PORTS = {4444, 6667, 8443}


def _hard_reset_socket(conn: socket.socket) -> None:
    """Đóng kết nối kiểu TCP RST (SO_LINGER l_onoff=1, l_linger=0) để Red Team nhận reset thật."""
    try:
        linger_fmt = "HH" if os.name == "nt" else "ii"
        conn.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack(linger_fmt, 1, 0))
    except Exception:
        pass
    try:
        conn.close()
    except Exception:
        pass


def _recv_line(conn: socket.socket, timeout: float = 0.35, max_bytes: int = 256):
    """Đọc tối đa 1 dòng hoặc đến khi hết timeout; trả về (text, total_bytes, closed_or_timeout).
    Ngoài timeout từng byte, áp deadline tuyệt đối 5.0s cho cả dòng để một
    client chậm không giữ slot semaphore hàng phút (ponytail round-2 #12)."""
    deadline = time.monotonic() + 5.0
    conn.settimeout(timeout)
    buf = bytearray()
    total = 0
    while len(buf) < max_bytes:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            break
        conn.settimeout(min(timeout, remaining))
        try:
            chunk = conn.recv(1)
        except socket.timeout:
            break
        except OSError:
            break
        if not chunk:
            break
        total += len(chunk)
        if chunk == b"\n":
            break
        if chunk != b"\r":
            buf.extend(chunk)
    return buf.decode("utf-8", errors="replace").strip(), total


class _BoundedThreadingHTTPServer(ThreadingHTTPServer):
    """ThreadingHTTPServer with a hard cap on concurrent request threads
    (ponytail round-2 #5). When the cap (64) is hit, the connection is
    closed immediately instead of spawning another thread, so a flood of
    slow connections cannot exhaust threads/memory."""
    _request_semaphore = threading.BoundedSemaphore(64)

    def process_request(self, request, client_address):
        if not self._request_semaphore.acquire(blocking=False):
            try:
                request.close()
            except Exception:
                pass
            return
        try:
            super().process_request(request, client_address)
        except Exception:
            self._request_semaphore.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self._request_semaphore.release()


class IoTSensorNode:
    """Nút cảm biến mạng thực + Thiết bị IoT nạn nhân có start()/stop() sạch cho CLI và PyTest."""

    def __init__(
        self,
        bind_host: str = "0.0.0.0",
        http_port: int = 8088,
        telnet_port: int = 2323,
        sensor_ports=DEFAULT_SENSOR_PORTS,
        udp_port: int = 1230,
        guardian_url: str = "http://127.0.0.1:5000",
        enable_telemetry: bool = True,
        sync_interval: float = 0.5,
    ):
        self.bind_host = bind_host
        self.http_port = _parse_port(http_port, allow_zero=True)
        self.telnet_port = _parse_port(telnet_port, allow_zero=True)
        self.sensor_ports = _parse_ports(sensor_ports)
        self.udp_port = _parse_port(udp_port, allow_zero=True)
        self.guardian_url = validate_target_url(guardian_url, literal_only=True)
        self.enable_telemetry = bool(enable_telemetry)
        self.sync_interval = max(0.05, float(sync_interval))

        self.state_lock = threading.Lock()
        self.device_state = {
            "device_name": "DUT-SmartCam-Pro-X1",
            "firmware": "v2.4.8-arm64 (Linux Embedded)",
            "status": "ONLINE (Protected by Inline Sensor)",
            "camera_mode": "Đang ghi hình HD 1080p",
            "door_lock": "ĐÃ KHÓA (Locked)",
            "temperature": 26.5,
            "humidity": 62.0,
            "telemetry_sent": 0,
            "last_update": datetime.now().strftime("%H:%M:%S"),
        }

        self.blacklist_lock = threading.Lock()
        self.blocked_ips = set()
        self._block_gen = 0
        self._conn_sem = threading.Semaphore(64)

        self._stop_event = threading.Event()
        self._http_server = None
        self._sockets = []
        self._threads = []

        self.actual_http_port = 0
        self.actual_telnet_port = 0
        self.bound_sensor_ports = []
        self.actual_udp_port = 0

    def is_blocked(self, ip: str) -> bool:
        with self.blacklist_lock:
            return ip in self.blocked_ips

    def _mark_blocked(self, ip: str) -> None:
        with self.blacklist_lock:
            self.blocked_ips.add(ip)
            self._block_gen += 1

    def inspect_flow(self, flow_data: dict) -> dict:
        """Gửi flow đo từ socket sang Guardian nội bộ (127.0.0.1) và đồng bộ trạng thái block."""
        src_ip = str(flow_data.get("src_ip", "")).split()[0].strip()
        try:
            url = f"{self.guardian_url}/api/inspect_flow"
            req = urllib.request.Request(
                url,
                data=json.dumps(flow_data).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with safe_urlopen(req, timeout=2.0, literal_only=True) as resp:
                verdict = json.loads(resp.read().decode("utf-8"))
        except Exception as exc:
            return {
                "action": "GUARDIAN_UNREACHABLE",
                "note": str(exc),
            }

        if verdict.get("action") == "BLOCK" and src_ip:
            self._mark_blocked(src_ip)
        return verdict

    def _sync_blacklist_once(self) -> None:
        with self.blacklist_lock:
            gen_before = self._block_gen
        try:
            req = urllib.request.Request(f"{self.guardian_url}/api/stats", method="GET")
            with safe_urlopen(req, timeout=1.5, literal_only=True) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            remote_blocked = set(str(ip) for ip in (data.get("blocked_ips") or {}).keys())
            with self.blacklist_lock:
                if self._block_gen == gen_before:
                    self.blocked_ips = remote_blocked
        except Exception:
            pass

    def _blacklist_sync_loop(self) -> None:
        while not self._stop_event.is_set():
            self._sync_blacklist_once()
            self._stop_event.wait(self.sync_interval)

    def _auto_telemetry_loop(self) -> None:
        # Telemetry chỉ cập nhật counter/nhiệt độ local; KHÔNG tạo flow giả
        # qua inspect_flow nữa (ponytail round-2 #11) — flow giả làm phồng
        # counter của Guardian và xoay log dashboard 120 dòng trong ~8 phút.
        # Lưu lượng thật (HTTP/Telnet/TCP/UDP) vẫn qua inspect_flow bình thường.
        while not self._stop_event.wait(4.0):
            with self.state_lock:
                self.device_state["telemetry_sent"] += 1
                self.device_state["temperature"] = round(random.uniform(25.0, 27.8), 1)
                self.device_state["last_update"] = datetime.now().strftime("%H:%M:%S")

    def _make_http_handler(self):
        node = self

        class SensorHTTPHandler(BaseHTTPRequestHandler):
            # Socket timeout per connection (ponytail round-2 #5).
            timeout = 10

            def log_message(self, format, *args):
                pass

            def _send_json(self, payload: dict, status: int = 200):
                body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def _send_plain(self, text: str, status: int):
                body = text.encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def _header_byte_len(self) -> int:
                raw_req = f"{self.requestline}\r\n".encode("latin-1", errors="ignore")
                raw_hdrs = "".join(f"{k}: {v}\r\n" for k, v in self.headers.items()).encode(
                    "latin-1", errors="ignore"
                )
                return len(raw_req) + len(raw_hdrs) + 2

            def do_GET(self):
                path = urlparse(self.path).path
                if path == "/api/status":
                    with node.state_lock:
                        snap = dict(node.device_state)
                    self._send_json(snap, status=200)
                    return

                # Only the portal paths may create a guardian flow; any other
                # GET path (favicon, robots, mistyped) returns 404 without a
                # guardian round-trip (ponytail round-2 #19).
                if path not in ("/", "/index.html"):
                    self._send_plain("404 Not Found", status=404)
                    return

                src_ip = self.client_address[0]
                src_port = int(self.client_address[1])
                orig_bytes = max(64, self._header_byte_len())
                resp_bytes = 2200
                orig_pkts = max(3, orig_bytes // 500 + 3)
                resp_pkts = 5
                flow = {
                    "src_ip": src_ip,
                    "id.orig_p": src_port,
                    "id.resp_p": node.actual_http_port or node.http_port,
                    "proto": "tcp",
                    "duration": 0.05,
                    "orig_bytes": orig_bytes,
                    "resp_bytes": resp_bytes,
                    "orig_pkts": orig_pkts,
                    "orig_ip_bytes": orig_bytes + orig_pkts * 52,
                    "resp_pkts": resp_pkts,
                    "resp_ip_bytes": resp_bytes + resp_pkts * 52,
                    "conn_state": "SF",
                    "history": "ShADadFf",
                }
                verdict = node.inspect_flow(flow)
                if verdict.get("action") == "BLOCK":
                    self._send_plain("403 Forbidden - Access Denied", status=403)
                    return
                if verdict.get("action") == "GUARDIAN_UNREACHABLE":
                    self._send_plain("503 Service Unavailable", status=503)
                    return

                with node.state_lock:
                    ds = dict(node.device_state)
                html = render_iot_portal_html(
                    ds,
                    node.actual_http_port,
                    node.actual_telnet_port,
                    title="Blue Team IoT Device Portal — DUT-SmartCam-Pro-X1",
                    heading_suffix="Inline Network Sensor",
                    badge_text="● INLINE SENSOR ACTIVE",
                    telemetry_note="Cảm biến mạng thật: HTTP/Telnet/TCP/UDP",
                )
                body = html.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_POST(self):
                src_ip = self.client_address[0]
                src_port = int(self.client_address[1])
                parsed = urlparse(self.path)

                try:
                    length = int(self.headers.get("Content-Length", "0"))
                except (ValueError, TypeError):
                    self._send_json({"error": "Invalid Content-Length"}, status=400)
                    return
                if length < 0:
                    self._send_json({"error": "Negative Content-Length"}, status=400)
                    return
                if length > MAX_BODY_BYTES:
                    self._send_json({"error": "Payload Too Large"}, status=413)
                    return
                if length > 0:
                    _ = self.rfile.read(length)

                if parsed.path == "/api/user_action":
                    qs = parse_qs(parsed.query, keep_blank_values=True)
                    vals = qs.get("act", [])
                    act = vals[0] if len(vals) == 1 else ""
                elif parsed.path.startswith("/api/user_action/"):
                    act = parsed.path[len("/api/user_action/"):]
                else:
                    self._send_json({"error": "Not found"}, status=404)
                    return

                if act not in ALLOWED_USER_ACTIONS:
                    self._send_json(
                        {"error": f"Invalid action; allowed: {sorted(ALLOWED_USER_ACTIONS)}"},
                        status=400,
                    )
                    return

                orig_bytes = max(90, self._header_byte_len() + length)
                resp_bytes = 180
                orig_pkts = max(3, orig_bytes // 500 + 3)
                resp_pkts = 4
                flow = {
                    "src_ip": src_ip,
                    "id.orig_p": src_port,
                    "id.resp_p": node.actual_http_port or node.http_port,
                    "proto": "tcp",
                    "duration": 0.08,
                    "orig_bytes": orig_bytes,
                    "resp_bytes": resp_bytes,
                    "orig_pkts": orig_pkts,
                    "orig_ip_bytes": orig_bytes + orig_pkts * 52,
                    "resp_pkts": resp_pkts,
                    "resp_ip_bytes": resp_bytes + resp_pkts * 52,
                    "conn_state": "SF",
                    "history": "ShADadFf",
                }
                verdict = node.inspect_flow(flow)
                if verdict.get("action") == "BLOCK":
                    self._send_json({"status": "blocked", "error": "403 Forbidden"}, status=403)
                    return
                if verdict.get("action") == "GUARDIAN_UNREACHABLE":
                    self._send_json({"status": "degraded", "error": "503 Service Unavailable"}, status=503)
                    return

                with node.state_lock:
                    node.device_state["telemetry_sent"] += 1
                    node.device_state["temperature"] = round(random.uniform(24.5, 28.5), 1)
                    node.device_state["humidity"] = round(random.uniform(55.0, 68.0), 1)
                    node.device_state["last_update"] = datetime.now().strftime("%H:%M:%S")
                    if act == "toggle_lock":
                        node.device_state["door_lock"] = (
                            "ĐANG MỞ (Unlocked)"
                            if "KHÓA" in node.device_state["door_lock"]
                            else "ĐÃ KHÓA (Locked)"
                        )
                    sent_cnt = node.device_state["telemetry_sent"]

                self._send_json(
                    {
                        "status": "ok",
                        "action": act,
                        "telemetry_sent": sent_cnt,
                        "message": f"Đã thực thi {act} thành công",
                    },
                    status=200,
                )

        return SensorHTTPHandler

    @staticmethod
    def _s0_flow(src_ip: str, src_port: int, dst_port: int, duration: float = 0.0) -> dict:
        return {
            "src_ip": src_ip,
            "id.orig_p": src_port,
            "id.resp_p": dst_port,
            "proto": "tcp",
            "duration": duration,
            "orig_bytes": 0,
            "resp_bytes": 0,
            "orig_pkts": 1,
            "orig_ip_bytes": 60,
            "resp_pkts": 0,
            "resp_ip_bytes": 0,
            "conn_state": "S0",
            "history": "S",
        }

    def _handle_telnet_client(self, conn: socket.socket, addr, dst_port: int) -> None:
        t0 = time.perf_counter()
        src_ip = str(addr[0])
        src_port = int(addr[1])

        if self.is_blocked(src_ip):
            _hard_reset_socket(conn)
            self.inspect_flow(self._s0_flow(src_ip, src_port, dst_port))
            return

        banner = b"DUT-SmartCam-Pro-X1 Login: "
        prompt_pw = b"Password: "
        fail_msg = b"Login incorrect\r\n"
        resp_bytes = 0
        try:
            conn.settimeout(0.5)
            conn.sendall(banner)
            resp_bytes += len(banner)
            username, user_bytes = _recv_line(conn, timeout=0.35)
            if user_bytes == 0:
                flow = self._s0_flow(
                    src_ip,
                    src_port,
                    dst_port,
                    duration=round(max(0.0, time.perf_counter() - t0), 3),
                )
                verdict = self.inspect_flow(flow)
                if verdict.get("action") == "BLOCK":
                    _hard_reset_socket(conn)
                else:
                    conn.close()
                return

            conn.sendall(prompt_pw)
            resp_bytes += len(prompt_pw)
            password, pass_bytes = _recv_line(conn, timeout=0.35)
            conn.sendall(fail_msg)
            resp_bytes += len(fail_msg)

            orig_bytes = user_bytes + pass_bytes
            orig_pkts = max(4, orig_bytes // 64 + 4)
            resp_pkts = max(3, resp_bytes // 64 + 3)
            duration = round(max(0.01, time.perf_counter() - t0), 3)
            print(
                f"[SENSOR TELNET:{dst_port}] auth attempt from {src_ip}:{src_port} "
                f"user={username!r} bytes={orig_bytes}"
            )
            flow = {
                "src_ip": src_ip,
                "id.orig_p": src_port,
                "id.resp_p": dst_port,
                "proto": "tcp",
                "duration": duration,
                "orig_bytes": orig_bytes,
                "resp_bytes": resp_bytes,
                "orig_pkts": orig_pkts,
                "orig_ip_bytes": orig_bytes + orig_pkts * 52,
                "resp_pkts": resp_pkts,
                "resp_ip_bytes": resp_bytes + resp_pkts * 52,
                "conn_state": "RSTO",
                "history": "ShADar",
            }
            verdict = self.inspect_flow(flow)
            if verdict.get("action") == "BLOCK":
                _hard_reset_socket(conn)
            else:
                conn.close()
        except Exception:
            _hard_reset_socket(conn)

    def _handle_decoy_client(self, conn: socket.socket, addr, dst_port: int) -> None:
        t0 = time.perf_counter()
        src_ip = str(addr[0])
        src_port = int(addr[1])

        if self.is_blocked(src_ip):
            _hard_reset_socket(conn)
            self.inspect_flow(self._s0_flow(src_ip, src_port, dst_port))
            return

        orig_bytes = 0
        try:
            conn.settimeout(0.06)
            deadline = t0 + 0.10
            while time.perf_counter() < deadline and orig_bytes < 65536:
                try:
                    chunk = conn.recv(8192)
                except socket.timeout:
                    break
                if not chunk:
                    break
                orig_bytes += len(chunk)
                if dst_port in CNC_PORTS and chunk.endswith(b"\n"):
                    break
                conn.settimeout(0.015)
        except Exception:
            pass

        duration = round(max(0.0, time.perf_counter() - t0), 3)
        if orig_bytes == 0:
            verdict = self.inspect_flow(self._s0_flow(src_ip, src_port, dst_port, duration=duration))
            if verdict.get("action") == "BLOCK":
                _hard_reset_socket(conn)
            else:
                try:
                    conn.close()
                except Exception:
                    pass
            return

        if dst_port in CNC_PORTS:
            orig_pkts = max(3, (orig_bytes + 511) // 512 + 2)
            resp_bytes = 4
            resp_pkts = 3
            flow = {
                "src_ip": src_ip,
                "id.orig_p": src_port,
                "id.resp_p": dst_port,
                "proto": "tcp",
                "duration": max(duration, 0.05),
                "orig_bytes": orig_bytes,
                "resp_bytes": resp_bytes,
                "orig_pkts": orig_pkts,
                "orig_ip_bytes": orig_bytes + orig_pkts * 52,
                "resp_pkts": resp_pkts,
                "resp_ip_bytes": resp_bytes + resp_pkts * 52,
                "conn_state": "SF",
                "history": "ShADadFf",
            }
            verdict = self.inspect_flow(flow)
            if verdict.get("action") == "BLOCK":
                _hard_reset_socket(conn)
            else:
                try:
                    conn.sendall(b"ACK\n")
                    conn.close()
                except Exception:
                    _hard_reset_socket(conn)
            return

        orig_pkts = max(3, (orig_bytes + 1399) // 1400 + 2)
        flow = {
            "src_ip": src_ip,
            "id.orig_p": src_port,
            "id.resp_p": dst_port,
            "proto": "tcp",
            "duration": duration,
            "orig_bytes": orig_bytes,
            "resp_bytes": 0,
            "orig_pkts": orig_pkts,
            "orig_ip_bytes": orig_bytes + orig_pkts * 52,
            "resp_pkts": 1,
            "resp_ip_bytes": 52,
            "conn_state": "RSTO",
            "history": "ShADr",
        }
        verdict = self.inspect_flow(flow)
        if verdict.get("action") == "BLOCK":
            _hard_reset_socket(conn)
        else:
            try:
                conn.close()
            except Exception:
                pass

    def _tcp_accept_loop(self, srv: socket.socket, dst_port: int, is_telnet: bool) -> None:
        handler_fn = self._handle_telnet_client if is_telnet else self._handle_decoy_client

        def _run_bounded(client_conn: socket.socket, client_addr) -> None:
            try:
                handler_fn(client_conn, client_addr, dst_port)
            finally:
                self._conn_sem.release()

        while not self._stop_event.is_set():
            try:
                conn, addr = srv.accept()
            except socket.timeout:
                # Listening socket has a 0.5s timeout so the loop can observe
                # _stop_event (ponytail round-2 #13).
                continue
            except OSError:
                break
            if not self._conn_sem.acquire(blocking=False):
                _hard_reset_socket(conn)
                continue
            try:
                t = threading.Thread(target=_run_bounded, args=(conn, addr), daemon=True)
                t.start()
            except Exception:
                self._conn_sem.release()
                _hard_reset_socket(conn)

    def _udp_sensor_loop(self, sock: socket.socket, dst_port: int) -> None:
        while not self._stop_event.is_set():
            try:
                data, addr = sock.recvfrom(4096)
            except socket.timeout:
                continue
            except OSError:
                break
            src_ip, src_port = str(addr[0]), int(addr[1])
            nbytes = len(data)
            flow = {
                "src_ip": src_ip,
                "id.orig_p": src_port,
                "id.resp_p": dst_port,
                "proto": "udp",
                "duration": 0.01,
                "orig_bytes": nbytes,
                "resp_bytes": nbytes,
                "orig_pkts": 1,
                "orig_ip_bytes": nbytes + 28,
                "resp_pkts": 1,
                "resp_ip_bytes": nbytes + 28,
                "conn_state": "SF",
                "history": "Dd",
            }
            if self.is_blocked(src_ip):
                # Silent drop: no guardian round-trip for an already-blocked
                # IP (ponytail round-2 #14).
                continue
            verdict = self.inspect_flow(flow)
            if verdict.get("action") == "ALLOW":
                try:
                    sock.sendto(b"UDP-OK\n", addr)
                except OSError:
                    pass

    def _bind_tcp_listener(self, port: int, is_telnet: bool):
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            srv.bind((self.bind_host, port))
            srv.listen(64)
            # Listening-socket timeout so _tcp_accept_loop can observe
            # _stop_event on restart (ponytail round-2 #13).
            srv.settimeout(0.5)
            bound_port = int(srv.getsockname()[1])
            self._sockets.append(srv)
            t = threading.Thread(
                target=self._tcp_accept_loop,
                args=(srv, bound_port, is_telnet),
                daemon=True,
            )
            t.start()
            self._threads.append(t)
            return bound_port
        except OSError as exc:
            print(f"[!] Cảnh báo: không thể mở TCP sensor port {port}: {exc}")
            try:
                srv.close()
            except Exception:
                pass
            return None

    def start(self) -> None:
        # Clear the stop flag so a start() after stop() restarts every loop
        # (ponytail round-2 #13); otherwise TCP/UDP/sync/telemetry loops
        # would exit immediately while HTTP still served.
        self._stop_event.clear()
        # 1. HTTP Victim Portal
        handler_cls = self._make_http_handler()
        self._http_server = _BoundedThreadingHTTPServer((self.bind_host, self.http_port), handler_cls)
        self.actual_http_port = int(self._http_server.server_address[1])
        t_http = threading.Thread(target=self._http_server.serve_forever, daemon=True)
        t_http.start()
        self._threads.append(t_http)

        # 2. Telnet IoT Service (2323)
        bound_telnet = self._bind_tcp_listener(self.telnet_port, is_telnet=True)
        self.actual_telnet_port = bound_telnet or 0

        # 3. Decoy IoT/C&C TCP Sensor Ports
        self.bound_sensor_ports = []
        for port in self.sensor_ports:
            if port in (self.actual_http_port, self.actual_telnet_port):
                continue
            bp = self._bind_tcp_listener(port, is_telnet=False)
            if bp is not None:
                self.bound_sensor_ports.append(bp)

        # 4. UDP Sensor Socket
        if self.udp_port > 0:
            udp_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            udp_sock.settimeout(0.5)
            try:
                udp_sock.bind((self.bind_host, self.udp_port))
                self.actual_udp_port = int(udp_sock.getsockname()[1])
                self._sockets.append(udp_sock)
                t_udp = threading.Thread(
                    target=self._udp_sensor_loop,
                    args=(udp_sock, self.actual_udp_port),
                    daemon=True,
                )
                t_udp.start()
                self._threads.append(t_udp)
            except OSError as exc:
                print(f"[!] Cảnh báo: không thể mở UDP sensor port {self.udp_port}: {exc}")
                try:
                    udp_sock.close()
                except Exception:
                    pass

        # 5. Blacklist Sync Thread
        self._sync_blacklist_once()
        t_sync = threading.Thread(target=self._blacklist_sync_loop, daemon=True)
        t_sync.start()
        self._threads.append(t_sync)

        # 6. Periodic Benign Telemetry
        if self.enable_telemetry:
            t_tel = threading.Thread(target=self._auto_telemetry_loop, daemon=True)
            t_tel.start()
            self._threads.append(t_tel)

    def stop(self) -> None:
        self._stop_event.set()
        if self._http_server is not None:
            try:
                self._http_server.shutdown()
                self._http_server.server_close()
            except Exception:
                pass
            self._http_server = None
        for sock in self._sockets:
            try:
                sock.close()
            except Exception:
                pass
        self._sockets.clear()
        for t in self._threads:
            t.join(timeout=1.5)
        self._threads.clear()


def _parse_port(val, allow_zero: bool = False) -> int:
    """Validate a single port number (ponytail round-2 #6). Port 0 is only
    allowed when allow_zero=True (ephemeral bind / disabled UDP)."""
    if isinstance(val, bool):
        raise ValueError("Invalid port: must be an integer")
    try:
        port = int(val)
    except (TypeError, ValueError):
        raise ValueError(f"Invalid port: {val!r} (must be an integer)") from None
    lo = 0 if allow_zero else 1
    if not (lo <= port <= 65535):
        raise ValueError(f"Port out of range ({lo}..65535): {port}")
    return port


def _parse_cli_port(val) -> int:
    """argparse type for CLI ports: 0..65535 (0 = ephemeral / disabled)."""
    return _parse_port(val, allow_zero=True)


def _parse_ports(raw):
    """Parse a comma-separated port list (or an already-parsed tuple) into
    a tuple of ints, validating each port is in 1..65535 (ponytail round-2 #6)."""
    if isinstance(raw, (tuple, list)):
        ports = list(raw)
    else:
        ports = []
        for tok in str(raw or "").split(","):
            tok = tok.strip()
            if tok:
                ports.append(tok)
    return tuple(_parse_port(p) for p in ports)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Blue Team Inline IoT Network Sensor & Victim Gateway"
    )
    parser.add_argument("--host", type=str, default="0.0.0.0", help="Host bind sensor (mặc định: 0.0.0.0)")
    parser.add_argument("--http-port", "--port", dest="http_port", type=_parse_cli_port, default=8088, help="Cổng IoT HTTP Portal (mặc định: 8088)")
    parser.add_argument("--telnet-port", type=_parse_cli_port, default=2323, help="Cổng Telnet IoT (mặc định: 2323)")
    parser.add_argument(
        "--sensor-ports",
        type=_parse_ports,
        default=",".join(str(p) for p in DEFAULT_SENSOR_PORTS),
        help="Danh sách cổng TCP cảm biến bổ sung phân tách bởi dấu phẩy",
    )
    parser.add_argument("--udp-port", type=_parse_cli_port, default=1230, help="Cổng UDP cảm biến (0 để tắt, mặc định: 1230)")
    parser.add_argument(
        "--guardian-url",
        type=str,
        default="http://127.0.0.1:5000",
        help="URL nội bộ Trạm gác AI NIDS Guardian (mặc định: http://127.0.0.1:5000)",
    )
    parser.add_argument(
        "--no-telemetry",
        action="store_true",
        help="Tắt luồng telemetry tự động mỗi 4 giây",
    )
    args = parser.parse_args()

    node = IoTSensorNode(
        bind_host=args.host,
        http_port=args.http_port,
        telnet_port=args.telnet_port,
        sensor_ports=args.sensor_ports,
        udp_port=args.udp_port,
        guardian_url=args.guardian_url,
        enable_telemetry=not args.no_telemetry,
    )
    node.start()

    print("=" * 72)
    print(" BLUE TEAM — INLINE IoT NETWORK SENSOR & VICTIM GATEWAY")
    print(f" - IoT Web Portal (HTTP)   : http://{args.host}:{node.actual_http_port}")
    print(f" - IoT Telnet Service      : TCP {node.actual_telnet_port}")
    print(f" - Monitored Sensor Ports  : {node.bound_sensor_ports} | UDP: {node.actual_udp_port}")
    print(f" - Internal AI Guardian    : {node.guardian_url} (Fail-Closed)")
    print("=" * 72)

    try:
        while True:
            time.sleep(1.0)
    except KeyboardInterrupt:
        print("\n[*] Đang tắt Blue Team IoT Network Sensor...")
    finally:
        node.stop()


if __name__ == "__main__":
    main()
