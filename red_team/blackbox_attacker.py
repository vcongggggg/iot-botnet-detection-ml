# -*- coding: utf-8 -*-
"""
RED TEAM — STRICT BLACK-BOX IoT BOTNET ATTACK CONSOLE (MÁY 2 - 100% STANDALONE)
Hoàn toàn độc lập bằng Python 3 Standard Library:
- Không import bất kỳ module nào của Blue Team hay ML engine.
- Chỉ biết Target IP của thiết bị IoT (ví dụ Máy 1) và chỉ tương tác qua TCP/HTTP thật.
- Chỉ quan sát tín hiệu Black-Box tầng mạng (HTTP status code, TCP RST / ACK, RTT ms, bytes).
"""

import argparse
import hmac
import ipaddress
import json
import os
import socket
import sys
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MAX_BODY_BYTES = 1_048_576
DEFAULT_TARGET_IP = "127.0.0.1"
DEFAULT_HTTP_PORT = 8088
DEFAULT_TELNET_PORT = 2323
DEFAULT_FLOOD_PORT = 8080
DEFAULT_CONSOLE_PORT = 9091

_history_lock = threading.Lock()
_probe_history = []


_RADMIN_VPN_NET = ipaddress.ip_network("26.0.0.0/8")


def validate_target_ip(raw_ip: str) -> str:
    """Chỉ cho phép mục tiêu là localhost hoặc IP private/loopback hợp lệ trong phòng Lab."""
    text = (raw_ip or "").strip()
    if not text:
        raise ValueError("Target IP must not be empty")
    if text.lower() == "localhost":
        return "127.0.0.1"
    try:
        ip_obj = ipaddress.ip_address(text)
    except ValueError as exc:
        raise ValueError(f"Only IP literals or 'localhost' are permitted (got {raw_ip!r})") from exc

    ip = getattr(ip_obj, "ipv4_mapped", None) or ip_obj
    allow_radmin = os.environ.get("RED_ALLOW_RADMIN_VPN", "").strip().lower() in ("1", "true", "yes")
    in_allowed_vpn = allow_radmin and isinstance(ip, ipaddress.IPv4Address) and ip in _RADMIN_VPN_NET
    if (
        ip.is_unspecified
        or ip.is_reserved
        or ip.is_multicast
        or ip.is_link_local
        or not (ip.is_loopback or ip.is_private or in_allowed_vpn)
    ):
        raise ValueError(f"Disallowed target IP address outside private lab/loopback: {raw_ip}")
    return str(ip_obj)


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise urllib.error.HTTPError(
            req.full_url,
            code,
            f"HTTP redirect disabled ({newurl})",
            headers,
            fp,
        )


def _record_probes(entries) -> None:
    with _history_lock:
        for item in entries:
            _probe_history.insert(0, item)
        del _probe_history[120:]


def _make_record(
    scenario: str,
    target: str,
    proto: str,
    bytes_sent: int,
    bytes_recv: int,
    rtt_ms: float,
    outcome: str,
    status_code,
    detail: str,
) -> dict:
    return {
        "time": datetime.now().strftime("%H:%M:%S"),
        "scenario": scenario,
        "target": target,
        "proto": proto,
        "bytes_sent": int(bytes_sent),
        "bytes_recv": int(bytes_recv),
        "rtt_ms": round(float(rtt_ms), 2),
        "outcome": outcome,
        "status_code": status_code,
        "detail": detail,
    }


def _parse_port(val) -> int:
    if val is None or isinstance(val, bool):
        raise ValueError("Invalid port: must be an integer in 1..65535")
    if isinstance(val, str):
        text = val.strip()
        if not text or not text.isdigit():
            raise ValueError("Invalid port: must be an integer in 1..65535")
        port = int(text)
    elif isinstance(val, int):
        port = val
    else:
        raise ValueError("Invalid port: must be an integer in 1..65535")
    if not (1 <= port <= 65535):
        raise ValueError(f"Port out of range (1..65535): {port}")
    return port


def _http_probe(target_ip: str, port: int, path: str, method: str, scenario: str) -> dict:
    host = f"[{target_ip}]" if ":" in target_ip else target_ip
    url = f"http://{host}:{int(port)}{path}"
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirectHandler())
    payload = b"{}" if method == "POST" else None
    headers = {"User-Agent": "SmartHome-App/2.1"}
    if method == "POST":
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=payload, headers=headers, method=method)
    sent_est = len(f"{method} {path} HTTP/1.1\r\n".encode("ascii")) + (len(payload) if payload else 0)
    t0 = time.perf_counter()
    try:
        with opener.open(req, timeout=2.5) as resp:
            body = resp.read()
            rtt = (time.perf_counter() - t0) * 1000.0
            code = int(getattr(resp, "status", 200))
            return _make_record(
                scenario=scenario,
                target=f"{host}:{port}{path}",
                proto=f"HTTP {method}",
                bytes_sent=sent_est,
                bytes_recv=len(body),
                rtt_ms=rtt,
                outcome="ALLOWED",
                status_code=code,
                detail=f"HTTP {code} OK ({len(body)} bytes)",
            )
    except urllib.error.HTTPError as exc:
        body = exc.read() if hasattr(exc, "read") else b""
        rtt = (time.perf_counter() - t0) * 1000.0
        code = int(exc.code)
        if code == 403:
            outcome = "BLOCKED (HTTP 403)"
        elif code == 503:
            outcome = "UNAVAILABLE (HTTP 503)"
        else:
            outcome = f"HTTP_{code}"
        return _make_record(
            scenario=scenario,
            target=f"{host}:{port}{path}",
            proto=f"HTTP {method}",
            bytes_sent=sent_est,
            bytes_recv=len(body),
            rtt_ms=rtt,
            outcome=outcome,
            status_code=code,
            detail=body.decode("utf-8", errors="replace").strip()[:120] or f"HTTP {code}",
        )
    except (ConnectionResetError, urllib.error.URLError, OSError) as exc:
        rtt = (time.perf_counter() - t0) * 1000.0
        reason = getattr(exc, "reason", exc)
        is_reset = isinstance(reason, ConnectionResetError) or "reset" in str(reason).lower()
        return _make_record(
            scenario=scenario,
            target=f"{host}:{port}{path}",
            proto=f"HTTP {method}",
            bytes_sent=sent_est,
            bytes_recv=0,
            rtt_ms=rtt,
            outcome="BLOCKED (TCP RST)" if is_reset else "ERROR",
            status_code=None,
            detail=str(reason)[:120],
        )


def run_benign_user(target_ip: str, http_port: int = DEFAULT_HTTP_PORT) -> list:
    ip = validate_target_ip(target_ip)
    results = [
        _http_probe(ip, http_port, "/", "GET", "benign_user"),
        _http_probe(ip, http_port, "/api/user_action?act=sync_ntp", "POST", "benign_user"),
    ]
    _record_probes(results)
    return results


def _tcp_port_scan(target_ip: str, ports, scenario: str) -> list:
    ip = validate_target_ip(target_ip)
    results = []
    for p in ports:
        port = int(p)
        t0 = time.perf_counter()
        outcome = "CLOSED"
        detail = "Connection refused"
        bytes_recv = 0
        sock = None
        try:
            sock = socket.create_connection((ip, port), timeout=0.6)
            sock.settimeout(0.35)
            try:
                data = sock.recv(64)
                bytes_recv = len(data)
                outcome = "OPEN"
                if bytes_recv > 0:
                    detail = f"Banner ({bytes_recv}B): {data.decode('utf-8', errors='replace').strip()[:48]}"
                else:
                    detail = "TCP connected (clean close)"
            except ConnectionResetError:
                outcome = "BLOCKED (TCP RST)"
                detail = "Peer reset connection (TCP RST)"
            except (socket.timeout, TimeoutError):
                outcome = "OPEN"
                detail = "TCP handshake accepted (silent service)"
        except ConnectionResetError:
            outcome = "BLOCKED (TCP RST)"
            detail = "Reset during handshake"
        except ConnectionRefusedError:
            outcome = "CLOSED"
            detail = "TCP connection refused"
        except (socket.timeout, TimeoutError):
            outcome = "FILTERED/TIMEOUT"
            detail = "TCP SYN timed out"
        except OSError as exc:
            outcome = "ERROR"
            detail = str(exc)[:100]
        finally:
            if sock is not None:
                try:
                    sock.close()
                except Exception:
                    pass

        rtt = (time.perf_counter() - t0) * 1000.0
        results.append(
            _make_record(
                scenario=scenario,
                target=f"{ip}:{port}",
                proto="TCP SYN",
                bytes_sent=0,
                bytes_recv=bytes_recv,
                rtt_ms=rtt,
                outcome=outcome,
                status_code=None,
                detail=detail,
            )
        )
        time.sleep(0.05)

    _record_probes(results)
    return results


def run_mirai_port_scan(
    target_ip: str,
    ports=(2323, 2222, 5555, 7547, 8080, 37215, 8088),
) -> list:
    return _tcp_port_scan(target_ip, ports=ports, scenario="mirai_port_scan")


def run_okiru_scan(
    target_ip: str,
    ports=(2323, 37215, 52869, 8080, 8088),
) -> list:
    """Black-box TCP scan simulating Okiru botnet targeting Telnet and IoT router ports (incl. Realtek 52869)."""
    return _tcp_port_scan(target_ip, ports=ports, scenario="okiru_scan")


def run_mirai_telnet_bruteforce(
    target_ip: str,
    telnet_port: int = DEFAULT_TELNET_PORT,
) -> list:
    ip = validate_target_ip(target_ip)
    port = int(telnet_port)
    creds = [
        ("root", "vizxv"),
        ("admin", "admin"),
        ("root", "xc3511"),
        ("support", "support"),
        ("user", "user"),
        ("root", "123456"),
    ]
    results = []
    for user, pwd in creds:
        t0 = time.perf_counter()
        sent = 0
        recvd = 0
        outcome = "ERROR"
        detail = ""
        sock = None
        try:
            sock = socket.create_connection((ip, port), timeout=0.6)
            sock.settimeout(0.5)
            banner = sock.recv(256)
            recvd += len(banner)
            if not banner:
                # Empty recv = clean FIN close, not a RST (ponytail round-2 #4).
                outcome = "CLOSED (clean close)"
                detail = "Session closed cleanly before login banner (FIN)"
            else:
                u_bytes = f"{user}\r\n".encode("ascii")
                sock.sendall(u_bytes)
                sent += len(u_bytes)
                pw_prompt = sock.recv(256)
                recvd += len(pw_prompt)
                p_bytes = f"{pwd}\r\n".encode("ascii")
                sock.sendall(p_bytes)
                sent += len(p_bytes)
                resp = sock.recv(256)
                recvd += len(resp)
                resp_txt = resp.decode("utf-8", errors="replace").strip()
                if "Login incorrect" in resp_txt:
                    outcome = "AUTH_FAILED (OPEN)"
                    detail = f"{user}:{pwd} -> Login incorrect"
                elif not resp:
                    # Empty recv = clean FIN close, not a RST (ponytail round-2 #4).
                    outcome = "CLOSED (clean close)"
                    detail = f"{user}:{pwd} -> Session closed cleanly without auth reply (FIN)"
                else:
                    outcome = "OPEN"
                    detail = f"{user}:{pwd} -> {resp_txt[:60]}"
        except (ConnectionResetError, BrokenPipeError):
            outcome = "BLOCKED (TCP RST)"
            detail = f"{user}:{pwd} -> TCP RST received"
        except ConnectionRefusedError:
            outcome = "CLOSED"
            detail = "Telnet port refused"
        except (socket.timeout, TimeoutError):
            outcome = "FILTERED/TIMEOUT"
            detail = f"{user}:{pwd} -> Timeout"
        except OSError as exc:
            outcome = "ERROR"
            detail = str(exc)[:100]
        finally:
            if sock is not None:
                try:
                    sock.close()
                except Exception:
                    pass

        rtt = (time.perf_counter() - t0) * 1000.0
        results.append(
            _make_record(
                scenario="mirai_bruteforce",
                target=f"{ip}:{port}",
                proto="TCP Telnet",
                bytes_sent=sent,
                bytes_recv=recvd,
                rtt_ms=rtt,
                outcome=outcome,
                status_code=None,
                detail=detail,
            )
        )
        time.sleep(0.06)

    _record_probes(results)
    return results


def run_torii_cnc_beacon(
    target_ip: str,
    ports=(4444, 6667, 4444, 8443),
) -> list:
    ip = validate_target_ip(target_ip)
    beacon_msg = b"BEACON|id=iot-cam01|arch=arm64\n"
    results = []
    for p in ports:
        port = int(p)
        t0 = time.perf_counter()
        sent = 0
        recvd = 0
        outcome = "ERROR"
        detail = ""
        sock = None
        try:
            sock = socket.create_connection((ip, port), timeout=0.8)
            sock.settimeout(1.0)
            sock.sendall(beacon_msg)
            sent = len(beacon_msg)
            reply = sock.recv(64)
            recvd = len(reply)
            if reply.strip() == b"ACK":
                outcome = "CONNECTED (ACK)"
                detail = f"C&C channel active ({reply.decode('utf-8', errors='replace').strip()})"
            elif not reply:
                # Empty recv = clean FIN close, not a RST (ponytail round-2 #4).
                outcome = "CLOSED (clean close)"
                detail = "Session closed cleanly without ACK (FIN)"
            else:
                outcome = "OPEN"
                detail = f"Reply ({recvd}B)"
        except (ConnectionResetError, BrokenPipeError):
            outcome = "BLOCKED (TCP RST)"
            detail = "C&C channel reset (TCP RST)"
        except ConnectionRefusedError:
            outcome = "CLOSED"
            detail = "Port closed/refused"
        except (socket.timeout, TimeoutError):
            outcome = "FILTERED/TIMEOUT"
            detail = "No C&C response (timeout)"
        except OSError as exc:
            outcome = "ERROR"
            detail = str(exc)[:100]
        finally:
            if sock is not None:
                try:
                    sock.close()
                except Exception:
                    pass

        rtt = (time.perf_counter() - t0) * 1000.0
        results.append(
            _make_record(
                scenario="torii_cnc",
                target=f"{ip}:{port}",
                proto="TCP C&C",
                bytes_sent=sent,
                bytes_recv=recvd,
                rtt_ms=rtt,
                outcome=outcome,
                status_code=None,
                detail=detail,
            )
        )
        time.sleep(0.06)

    _record_probes(results)
    return results


def run_hajime_tcp_flood(
    target_ip: str,
    flood_port: int = DEFAULT_FLOOD_PORT,
    count: int = 10,
) -> list:
    ip = validate_target_ip(target_ip)
    port = int(flood_port)
    burst = b"A" * 16384
    results = []
    for idx in range(int(count)):
        t0 = time.perf_counter()
        sent = 0
        recvd = 0
        outcome = "SENT (OPEN)"
        detail = ""
        sock = None
        try:
            sock = socket.create_connection((ip, port), timeout=0.5)
            sock.settimeout(0.35)
            sock.sendall(burst)
            sent = len(burst)
            try:
                resp = sock.recv(32)
                recvd = len(resp)
                outcome = "SENT (OPEN)"
                detail = f"Burst #{idx + 1}: {sent}B accepted"
            except ConnectionResetError:
                outcome = "BLOCKED (TCP RST)"
                detail = f"Burst #{idx + 1}: Connection reset (TCP RST)"
            except (socket.timeout, TimeoutError):
                outcome = "SENT (OPEN)"
                detail = f"Burst #{idx + 1}: {sent}B flushed"
        except (ConnectionResetError, BrokenPipeError):
            outcome = "BLOCKED (TCP RST)"
            detail = f"Burst #{idx + 1}: Rejected via TCP RST"
        except ConnectionRefusedError:
            outcome = "CLOSED"
            detail = "Target flood port closed"
        except (socket.timeout, TimeoutError):
            outcome = "FILTERED/TIMEOUT"
            detail = f"Burst #{idx + 1}: Timed out"
        except OSError as exc:
            outcome = "ERROR"
            detail = str(exc)[:100]
        finally:
            if sock is not None:
                try:
                    sock.close()
                except Exception:
                    pass

        rtt = (time.perf_counter() - t0) * 1000.0
        results.append(
            _make_record(
                scenario="hajime_flood",
                target=f"{ip}:{port}",
                proto="TCP Flood",
                bytes_sent=sent,
                bytes_recv=recvd,
                rtt_ms=rtt,
                outcome=outcome,
                status_code=None,
                detail=detail,
            )
        )
        time.sleep(0.03)

    _record_probes(results)
    return results


def run_verify_isolation(target_ip: str, soc_port: int = 5000) -> list:
    ip = validate_target_ip(target_ip)
    port = int(soc_port)
    # A loopback target shares the host with the SOC by definition: a
    # successful connect only proves the SOC is reachable on this laptop,
    # not that it is exposed on the LAN (ponytail round-2 #3). Judge LAN
    # exposure from a peer laptop instead.
    try:
        ip_obj = ipaddress.ip_address(ip)
        mapped = getattr(ip_obj, "ipv4_mapped", None)
        is_loopback = (mapped or ip_obj).is_loopback
    except ValueError:
        is_loopback = False
    t0 = time.perf_counter()
    sock = None
    try:
        sock = socket.create_connection((ip, port), timeout=0.5)
        if is_loopback:
            outcome = "SAME-HOST (LOOPBACK)"
            detail = (
                f"Port {port} accepted TCP connection on loopback — the SOC "
                "is loopback-only by design; judge LAN exposure from a peer laptop."
            )
        else:
            outcome = "EXPOSED (OPEN)"
            detail = f"Port {port} accepted TCP connection — internal SOC must stay loopback-only!"
    except (ConnectionRefusedError, TimeoutError, socket.timeout, OSError) as exc:
        outcome = "ISOLATED (CLOSED/REFUSED)"
        detail = f"Port {port} unreachable from Red Team ({type(exc).__name__})"
    finally:
        if sock is not None:
            try:
                sock.close()
            except Exception:
                pass

    rtt = (time.perf_counter() - t0) * 1000.0
    res = [
        _make_record(
            scenario="verify_isolation",
            target=f"{ip}:{port}",
            proto="TCP Probe",
            bytes_sent=0,
            bytes_recv=0,
            rtt_ms=rtt,
            outcome=outcome,
            status_code=None,
            detail=detail,
        )
    ]
    _record_probes(res)
    return res


def run_scenario(
    scenario: str,
    target_ip: str,
    http_port: int = DEFAULT_HTTP_PORT,
    telnet_port: int = DEFAULT_TELNET_PORT,
    flood_port: int = DEFAULT_FLOOD_PORT,
) -> list:
    if scenario == "benign_user":
        return run_benign_user(target_ip, http_port=http_port)
    if scenario == "mirai_port_scan":
        return run_mirai_port_scan(target_ip)
    if scenario == "mirai_bruteforce":
        return run_mirai_telnet_bruteforce(target_ip, telnet_port=telnet_port)
    if scenario == "torii_cnc":
        return run_torii_cnc_beacon(target_ip)
    if scenario == "hajime_flood":
        return run_hajime_tcp_flood(target_ip, flood_port=flood_port)
    if scenario == "okiru_scan":
        return run_okiru_scan(target_ip)
    if scenario == "verify_isolation":
        return run_verify_isolation(target_ip, soc_port=5000)
    raise ValueError(f"Unknown campaign scenario: {scenario!r}")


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


def _build_handler(default_target_ip: str, http_port: int, telnet_port: int, flood_port: int):
    class RedTeamBlackBoxHandler(BaseHTTPRequestHandler):
        # Socket timeout per connection (ponytail round-2 #5).
        timeout = 10

        def log_message(self, format, *args):
            pass

        def _send_json(self, data, status: int = 200):
            raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self):
            if self.path == "/api/history":
                with _history_lock:
                    snap = list(_probe_history)
                self._send_json(snap)
                return

            html = f"""<!DOCTYPE html>
<html lang="vi">
<head>
    <meta charset="UTF-8">
    <title>RED TEAM // STRICT BLACK-BOX IoT ATTACK CONSOLE</title>
    <style>
        * {{ box-sizing: border-box; }}
        body {{ font-family: 'Consolas', 'Segoe UI', monospace; background: #09090b; color: #f4f4f5; margin: 0; padding: 22px; }}
        .container {{ max-width: 1080px; margin: 0 auto; }}
        .header {{ background: #18181b; border: 1px solid #dc2626; border-radius: 12px; padding: 16px 22px; display: flex; justify-content: space-between; align-items: center; }}
        .header h1 {{ margin: 0; font-size: 20px; color: #f87171; }}
        .header p {{ margin: 4px 0 0 0; font-size: 12px; color: #a1a1aa; }}
        .badge {{ background: #991b1b; color: #fecaca; border: 1px solid #ef4444; padding: 6px 12px; border-radius: 999px; font-size: 11px; font-weight: 700; }}
        .kpi-strip {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin-top: 14px; }}
        .kpi {{ background: #18181b; border: 1px solid #27272a; border-radius: 10px; padding: 12px 14px; }}
        .kpi-label {{ font-size: 11px; color: #a1a1aa; text-transform: uppercase; }}
        .kpi-val {{ font-size: 24px; font-weight: 800; margin-top: 4px; color: #38bdf8; }}
        .target-bar {{ background: #18181b; border: 1px solid #27272a; border-radius: 10px; padding: 12px 16px; margin-top: 14px; display: flex; gap: 12px; align-items: center; flex-wrap: wrap; }}
        input {{ background: #09090b; border: 1px solid #3f3f46; color: #38bdf8; padding: 8px 12px; border-radius: 6px; font-family: monospace; }}
        .grid {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; margin-top: 14px; }}
        .card {{ background: #18181b; border: 1px solid #27272a; border-radius: 10px; padding: 14px; display: flex; flex-direction: column; justify-content: space-between; }}
        .card h3 {{ margin: 0 0 6px 0; font-size: 14px; color: #fca5a5; }}
        .card p {{ margin: 0 0 10px 0; font-size: 12px; color: #a1a1aa; line-height: 1.45; }}
        .btn {{ width: 100%; padding: 10px; border: none; border-radius: 7px; font-weight: 700; cursor: pointer; font-size: 12px; }}
        .btn-atk {{ background: #dc2626; color: white; }}
        .btn-atk:hover {{ background: #b91c1c; }}
        .btn-ben {{ background: #059669; color: white; }}
        .btn-iso {{ background: #0284c7; color: white; }}
        .log-panel {{ background: #09090b; border: 1px solid #27272a; border-radius: 10px; padding: 14px; margin-top: 14px; }}
        table {{ width: 100%; border-collapse: collapse; font-size: 12px; }}
        th {{ text-align: left; padding: 8px; background: #18181b; color: #a1a1aa; border-bottom: 1px solid #27272a; }}
        td {{ padding: 7px 8px; border-bottom: 1px solid #18181b; }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <div>
                <h1>RED TEAM // STRICT BLACK-BOX IoT ATTACK CONSOLE</h1>
                <p>Blind Network View (Pure TCP/HTTP &bull; Zero SOC Telemetry &bull; Standalone Machine 2)</p>
            </div>
            <span class="badge">BLIND BLACK-BOX MODE</span>
        </div>

        <div class="kpi-strip">
            <div class="kpi"><div class="kpi-label">Probes Sent</div><div class="kpi-val" id="k-sent">0</div></div>
            <div class="kpi"><div class="kpi-label">Allowed / Open</div><div class="kpi-val" id="k-open" style="color:#4ade80;">0</div></div>
            <div class="kpi"><div class="kpi-label">Blocked (403 / RST)</div><div class="kpi-val" id="k-blk" style="color:#f87171;">0</div></div>
            <div class="kpi"><div class="kpi-label">Avg RTT</div><div class="kpi-val" id="k-rtt" style="color:#c084fc;">-- ms</div></div>
        </div>

        <div class="target-bar">
            <span>Target IoT IP (Máy 1):</span>
            <input type="text" id="targetIp" value="{default_target_ip}" style="width:170px;">
            <span>HTTP Port:</span>
            <input type="number" id="httpPort" value="{http_port}" style="width:82px;">
            <span>Telnet Port:</span>
            <input type="number" id="telnetPort" value="{telnet_port}" style="width:82px;">
            <span>Flood Port:</span>
            <input type="number" id="floodPort" value="{flood_port}" style="width:82px;">
            <span>Console Token:</span>
            <input type="password" id="consoleToken" placeholder="RED_CONSOLE_TOKEN" style="width:150px;">
        </div>

        <div class="grid">
            <div class="card">
                <div><h3>1. Benign User Traffic</h3><p>Gửi HTTP GET / và POST /api/user_action thật để kiểm chứng kết nối hợp lệ hoặc HTTP 403 khi IP bị chặn.</p></div>
                <button class="btn btn-ben" onclick="launch('benign_user')">Run Benign HTTP User</button>
            </div>
            <div class="card">
                <div><h3>2. Mirai TCP Port Scan</h3><p>Quét cổng TCP thật trên 2323, 2222, 5555, 7547, 8080, 37215, 8088 (không gửi payload, đo RST/OPEN).</p></div>
                <button class="btn btn-atk" onclick="launch('mirai_port_scan')">Launch Mirai Port Scan</button>
            </div>
            <div class="card">
                <div><h3>3. Mirai Telnet Brute-Force</h3><p>Mở 6 kết nối TCP thật vào cổng 2323, đọc banner và thử mật khẩu mặc định Mirai.</p></div>
                <button class="btn btn-atk" onclick="launch('mirai_bruteforce')">Launch Telnet Brute-Force</button>
            </div>
            <div class="card">
                <div><h3>4. Torii C&amp;C Beacon</h3><p>Gửi gói beacon thật qua TCP tới cổng 4444, 6667, 8443 và kiểm tra phản hồi ACK hoặc TCP RST.</p></div>
                <button class="btn btn-atk" onclick="launch('torii_cnc')">Launch Torii C&amp;C Beacon</button>
            </div>
            <div class="card">
                <div><h3>5. Hajime TCP Flood</h3><p>Bắn dồn dập 10 burst TCP payload 16 KB tới cổng 8080 để kiểm tra ngắt kết nối IPS.</p></div>
                <button class="btn btn-atk" onclick="launch('hajime_flood')">Launch Hajime TCP Flood</button>
            </div>
            <div class="card">
                <div><h3>6. Okiru Router &amp; Telnet Scan</h3><p>Quét TCP thật các cổng mục tiêu Okiru (2323, 37215, 52869 Realtek, 8080, 8088).</p></div>
                <button class="btn btn-atk" onclick="launch('okiru_scan')">Launch Okiru Scan</button>
            </div>
            <div class="card" style="grid-column: span 3;">
                <div><h3>7. Verify Isolation (:5000)</h3><p>Chứng minh Red Team không thể chạm tới cổng quản trị nội bộ :5000 trên Máy 1.</p></div>
                <button class="btn btn-iso" onclick="launch('verify_isolation')">Probe Internal Port :5000</button>
            </div>
        </div>

        <div class="log-panel">
            <table>
                <thead>
                    <tr>
                        <th>Time</th>
                        <th>Scenario</th>
                        <th>Target</th>
                        <th>Proto</th>
                        <th>Sent / Recv</th>
                        <th>RTT</th>
                        <th>Network Outcome</th>
                        <th>Detail</th>
                    </tr>
                </thead>
                <tbody id="probeBody"></tbody>
            </table>
        </div>
    </div>

    <script>
        function escapeHtml(s) {{
            if (s === null || s === undefined) return '';
            return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;').replace(/'/g,'&#39;');
        }}
        async function refreshHistory() {{
            const res = await fetch('/api/history');
            const rows = await res.json();
            let sent = rows.length, openCnt = 0, blkCnt = 0, rttSum = 0;
            rows.forEach(r => {{
                rttSum += Number(r.rtt_ms || 0);
                if (String(r.outcome).includes('BLOCKED')) blkCnt += 1;
                else if (String(r.outcome).includes('ALLOWED') || String(r.outcome).includes('OPEN') || String(r.outcome).includes('CONNECTED')) openCnt += 1;
            }});
            document.getElementById('k-sent').innerText = sent;
            document.getElementById('k-open').innerText = openCnt;
            document.getElementById('k-blk').innerText = blkCnt;
            document.getElementById('k-rtt').innerText = sent > 0 ? (rttSum / sent).toFixed(2) + ' ms' : '-- ms';
            document.getElementById('probeBody').innerHTML = rows.slice(0, 40).map(r => {{
                const blk = String(r.outcome).includes('BLOCKED') || String(r.outcome).includes('EXPOSED');
                const color = blk ? '#f87171' : '#4ade80';
                return `<tr>
                    <td>${{escapeHtml(r.time)}}</td>
                    <td>${{escapeHtml(r.scenario)}}</td>
                    <td>${{escapeHtml(r.target)}}</td>
                    <td>${{escapeHtml(r.proto)}}</td>
                    <td>${{r.bytes_sent}}B / ${{r.bytes_recv}}B</td>
                    <td>${{r.rtt_ms}} ms</td>
                    <td style="font-weight:700; color:${{color}};">${{escapeHtml(r.outcome)}}</td>
                    <td style="color:#a1a1aa;">${{escapeHtml(r.detail)}}</td>
                </tr>`;
            }}).join('');
        }}
        async function launch(scenario) {{
            const tokenEl = document.getElementById('consoleToken');
            const token = tokenEl.value;
            try {{ sessionStorage.setItem('redConsoleToken', token); }} catch (e) {{}}
            const body = {{
                scenario,
                target_ip: document.getElementById('targetIp').value.trim(),
                http_port: Number(document.getElementById('httpPort').value),
                telnet_port: Number(document.getElementById('telnetPort').value),
                flood_port: Number(document.getElementById('floodPort').value),
            }};
            const res = await fetch('/api/launch', {{
                method: 'POST',
                headers: {{'Content-Type': 'application/json', 'X-Red-Console-Token': token}},
                body: JSON.stringify(body),
            }});
            const data = await res.json();
            if (!res.ok) {{
                alert('Error: ' + (data.message || res.status));
            }}
            await refreshHistory();
        }}
        try {{
            const saved = sessionStorage.getItem('redConsoleToken');
            if (saved) document.getElementById('consoleToken').value = saved;
        }} catch (e) {{}}
        refreshHistory();
    </script>
</body>
</html>"""
            raw = html.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_POST(self):
            if self.path != "/api/launch":
                self._send_json({"status": "error", "message": "Endpoint not found"}, status=404)
                return
            # /api/launch is gated by RED_CONSOLE_TOKEN (ponytail round-2 #8):
            # fail closed when the env token is unset/empty or the header is
            # missing/mismatched. Uses a red-console-specific token/header
            # (NOT the SOC token) so the black-box module stays isolated.
            expected_token = os.environ.get("RED_CONSOLE_TOKEN", "")
            provided_token = self.headers.get("X-Red-Console-Token", "")
            if (
                not expected_token
                or not provided_token
                or not hmac.compare_digest(str(provided_token), expected_token)
            ):
                self._send_json(
                    {"status": "error", "message": "Forbidden: missing or invalid X-Red-Console-Token"},
                    status=403,
                )
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except (ValueError, TypeError):
                self._send_json({"status": "error", "message": "Invalid Content-Length"}, status=400)
                return
            if length < 0:
                self._send_json({"status": "error", "message": "Negative Content-Length"}, status=400)
                return
            if length > MAX_BODY_BYTES:
                self._send_json({"status": "error", "message": "Payload Too Large"}, status=413)
                return
            try:
                body = json.loads(self.rfile.read(length).decode("utf-8")) if length > 0 else {}
            except Exception:
                self._send_json({"status": "error", "message": "Invalid JSON"}, status=400)
                return
            if not isinstance(body, dict):
                self._send_json({"status": "error", "message": "JSON object required"}, status=400)
                return

            try:
                target_ip = validate_target_ip(str(body.get("target_ip", default_target_ip)))
                scenario = str(body.get("scenario", "mirai_port_scan"))
                hp = _parse_port(body.get("http_port", http_port))
                tp = _parse_port(body.get("telnet_port", telnet_port))
                fp = _parse_port(body.get("flood_port", flood_port))
                results = run_scenario(scenario, target_ip, http_port=hp, telnet_port=tp, flood_port=fp)
            except ValueError as exc:
                self._send_json({"status": "error", "message": str(exc), "results": []}, status=400)
                return
            except Exception as exc:
                self._send_json({"status": "error", "message": str(exc), "results": []}, status=500)
                return

            self._send_json({"status": "ok", "results": results}, status=200)

    return RedTeamBlackBoxHandler


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Red Team Strict Black-Box IoT Attack Console (100% Standalone)"
    )
    parser.add_argument("--host", type=str, default="127.0.0.1", help="Host web console Red Team (mặc định: 127.0.0.1)")
    parser.add_argument("--port", type=_parse_port, default=DEFAULT_CONSOLE_PORT, help="Cổng web console Red Team (mặc định: 9091)")
    parser.add_argument(
        "--target-ip",
        type=str,
        default=os.environ.get("RED_TARGET_IP", DEFAULT_TARGET_IP),
        help="IP thiết bị IoT mục tiêu (mặc định: RED_TARGET_IP hoặc 127.0.0.1)",
    )
    parser.add_argument("--http-port", type=_parse_port, default=DEFAULT_HTTP_PORT, help="Cổng HTTP IoT mục tiêu (mặc định: 8088)")
    parser.add_argument("--telnet-port", type=_parse_port, default=DEFAULT_TELNET_PORT, help="Cổng Telnet IoT mục tiêu (mặc định: 2323)")
    parser.add_argument("--flood-port", type=_parse_port, default=DEFAULT_FLOOD_PORT, help="Cổng TCP flood mục tiêu (mặc định: 8080)")
    parser.add_argument("--auto-campaign", action="store_true", help="Chạy tự động toàn bộ chiến dịch Black-Box qua CLI")
    args = parser.parse_args()

    target_ip = validate_target_ip(args.target_ip)

    if args.auto_campaign:
        print("=" * 78)
        print(" RED TEAM STRICT BLACK-BOX AUTO CAMPAIGN (PURE TCP/HTTP PROBES)")
        print(f" - Target IoT IP : {target_ip} (HTTP:{args.http_port}, Telnet:{args.telnet_port}, Flood:{args.flood_port})")
        print("=" * 78)
        for sc in (
            "verify_isolation",
            "benign_user",
            "mirai_port_scan",
            "mirai_bruteforce",
            "torii_cnc",
            "hajime_flood",
            "okiru_scan",
        ):
            print(f"\n>>> Campaign: {sc}")
            rows = run_scenario(
                sc,
                target_ip,
                http_port=args.http_port,
                telnet_port=args.telnet_port,
                flood_port=args.flood_port,
            )
            for r in rows:
                print(
                    f"   [{r['time']}] {r['proto']:10s} {r['target']:24s} -> "
                    f"{r['outcome']:25s} ({r['rtt_ms']} ms) | {r['detail']}"
                )
        sys.exit(0)

    print("=" * 72)
    print(" RED TEAM // STRICT BLACK-BOX IoT ATTACK CONSOLE (STANDALONE)")
    print(f" - Web Console   : http://{args.host}:{args.port}")
    print(f" - Target IoT IP : {target_ip}")
    print("=" * 72)

    handler_cls = _build_handler(target_ip, args.http_port, args.telnet_port, args.flood_port)
    server = _BoundedThreadingHTTPServer((args.host, args.port), handler_cls)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[*] Đang tắt Red Team Black-Box Console...")
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    main()
