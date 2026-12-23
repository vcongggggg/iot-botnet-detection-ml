"""Shared SmartCam IoT Portal HTML renderer (live_demo victim helper).

Ponytail audit round 2, finding #1 (2026-12-08): the old Victim IoT server
(HTTP :8088 + Telnet :2323 + auto-telemetry) was DELETED from this module.
It leaked the AI verdict (prediction + confidence) in /api/user_action
responses, logged Telnet passwords in clear text, and its Telnet handler
never called inspect_flow. The Blue Team inline sensor
(blue_team/iot_network_sensor.py, IoTSensorNode) is now the only victim
implementation; it serves the same portal without leaking verdicts.

This module now only keeps render_iot_portal_html(), imported by the
Blue Team sensor. Do not re-add server code here.
"""


def render_iot_portal_html(
    ds: dict,
    http_port: int,
    telnet_port: int,
    title: str = "Smart Home IoT Portal - Giao Diện Người Sử Dụng",
    heading_suffix: str = "Giao diện Người Sử Dụng",
    badge_text: str = "● ĐANG HOẠT ĐỘNG (PROTECTED BY AI NIDS)",
    telemetry_note: str = "Giao thức: MQTT / HTTP / NTP (Benign)",
) -> str:
    """Render shared SmartCam IoT Portal HTML shared by live_demo Victim and Blue Team Sensor."""
    return f"""<!DOCTYPE html>
<html lang="vi">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{title}</title>
    <style>
        :root {{
            --bg: #f5f5f2;
            --surface: #ffffff;
            --surface-2: #efefea;
            --border: #dcdcd5;
            --text: #18181b;
            --muted: #62626b;
            --dim: #8a8a93;
            --accent: #0f766e;
            --accent-soft: #ecfdf5;
            --accent-border: #99f6e4;
            --sans: 'Inter', 'SF Pro Text', 'Segoe UI', system-ui, -apple-system, sans-serif;
            --mono: 'JetBrains Mono', 'Cascadia Mono', 'Consolas', ui-monospace, monospace;
        }}
        * {{ box-sizing: border-box; }}
        html, body {{ margin: 0; padding: 0; }}
        body {{
            font-family: var(--sans);
            background: var(--bg);
            color: var(--text);
            padding: 32px 20px;
            font-size: 13.5px;
            line-height: 1.45;
            -webkit-font-smoothing: antialiased;
        }}
        .container {{ max-width: 920px; margin: 0 auto; }}
        .header {{
            background: var(--surface);
            border: 1px solid var(--border);
            border-radius: 8px;
            padding: 18px 22px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            gap: 16px;
            flex-wrap: wrap;
        }}
        .brand {{ display: flex; align-items: center; gap: 14px; }}
        .icon-box {{
            width: 40px;
            height: 40px;
            border-radius: 8px;
            background: var(--surface-2);
            border: 1px solid var(--border);
            display: grid;
            place-items: center;
            color: var(--text);
            flex-shrink: 0;
        }}
        .header h1 {{
            margin: 0;
            font-size: 17px;
            font-weight: 650;
            letter-spacing: -0.02em;
        }}
        .meta {{
            margin: 4px 0 0 0;
            color: var(--muted);
            font-size: 12px;
            display: flex;
            align-items: center;
            gap: 8px;
            flex-wrap: wrap;
        }}
        .meta code {{
            font-family: var(--mono);
            font-size: 11px;
            background: var(--surface-2);
            padding: 1px 6px;
            border-radius: 4px;
            color: var(--text);
        }}
        .status-pill {{
            display: inline-flex;
            align-items: center;
            gap: 7px;
            background: var(--accent-soft);
            color: var(--accent);
            border: 1px solid var(--accent-border);
            padding: 5px 11px;
            border-radius: 5px;
            font-family: var(--mono);
            font-weight: 600;
            font-size: 11px;
            letter-spacing: 0.03em;
            white-space: nowrap;
        }}
        .status-dot {{
            width: 6px;
            height: 6px;
            border-radius: 50%;
            background: var(--accent);
        }}
        .telemetry-strip {{
            margin-top: 16px;
            display: grid;
            grid-template-columns: repeat(3, minmax(0, 1fr));
            background: var(--surface);
            border: 1px solid var(--border);
            border-radius: 8px;
            overflow: hidden;
        }}
        .metric {{
            padding: 20px 22px;
            border-right: 1px solid var(--border);
        }}
        .metric:last-child {{ border-right: none; }}
        .metric-label {{
            font-size: 11px;
            color: var(--dim);
            text-transform: uppercase;
            letter-spacing: 0.06em;
            font-weight: 600;
        }}
        .metric-val {{
            font-family: var(--mono);
            font-variant-numeric: tabular-nums;
            font-size: 26px;
            font-weight: 600;
            letter-spacing: -0.02em;
            color: var(--text);
            margin: 8px 0 4px;
        }}
        .metric-val.state {{
            font-size: 19px;
            color: var(--accent);
        }}
        .metric-sub {{
            font-size: 12px;
            color: var(--muted);
        }}
        .panel {{
            background: var(--surface);
            border: 1px solid var(--border);
            border-radius: 8px;
            margin-top: 16px;
            overflow: hidden;
        }}
        .panel-head {{
            padding: 13px 22px;
            border-bottom: 1px solid var(--border);
            display: flex;
            justify-content: space-between;
            align-items: center;
            gap: 12px;
        }}
        .panel-head h2 {{
            margin: 0;
            font-size: 13px;
            font-weight: 600;
        }}
        .panel-head span {{
            font-size: 11.5px;
            color: var(--dim);
        }}
        .panel-body {{
            padding: 18px 22px;
            display: flex;
            gap: 10px;
            flex-wrap: wrap;
            align-items: center;
        }}
        .btn {{
            display: inline-flex;
            align-items: center;
            gap: 7px;
            height: 36px;
            padding: 0 15px;
            border-radius: 6px;
            border: 1px solid var(--border);
            background: var(--surface);
            color: var(--text);
            font-family: var(--sans);
            font-size: 12.5px;
            font-weight: 500;
            cursor: pointer;
            transition: background 0.15s, border-color 0.15s;
        }}
        .btn:hover {{ background: var(--surface-2); border-color: #c2c2ba; }}
        .btn:active {{ transform: translateY(1px); }}
        .btn-primary {{
            background: #18181b;
            border-color: #18181b;
            color: #fff;
        }}
        .btn-primary:hover {{ background: #27272a; border-color: #27272a; }}
        .status-bar {{
            padding: 10px 22px;
            border-top: 1px solid var(--border);
            background: #fafaf7;
            font-family: var(--mono);
            font-size: 11.5px;
            color: var(--muted);
            min-height: 38px;
            display: flex;
            align-items: center;
        }}
        .status-bar.ok {{ color: var(--accent); }}
        .status-bar.err {{ color: #be123c; background: #fff1f2; }}
        .footnote {{
            margin-top: 14px;
            font-size: 11.5px;
            color: var(--dim);
            display: flex;
            justify-content: space-between;
            flex-wrap: wrap;
            gap: 8px;
        }}
        @media (max-width: 720px) {{
            .telemetry-strip {{ grid-template-columns: 1fr; }}
            .metric {{ border-right: none; border-bottom: 1px solid var(--border); }}
            .metric:last-child {{ border-bottom: none; }}
        }}
    </style>
</head>
<body>
    <div class="container">
        <header class="header">
            <div class="brand">
                <div class="icon-box" aria-hidden="true">
                    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M14.5 4h-5L7 7H4a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V9a2 2 0 0 0-2-2h-3l-2.5-3z"/><circle cx="12" cy="13" r="3"/></svg>
                </div>
                <div>
                    <h1>{ds['device_name']} &middot; {heading_suffix}</h1>
                    <p class="meta">
                        <span>Firmware <code>{ds['firmware']}</code></span>
                        <span>HTTP <code>:{http_port}</code></span>
                        <span>Telnet <code>:{telnet_port}</code></span>
                    </p>
                </div>
            </div>
            <span class="status-pill"><span class="status-dot"></span>{badge_text.lstrip("● ")}</span>
        </header>

        <section class="telemetry-strip" aria-label="Device Telemetry">
            <div class="metric">
                <div class="metric-label">Environment</div>
                <div class="metric-val" id="temp">{ds['temperature']} &deg;C / {ds['humidity']}%</div>
                <div class="metric-sub">Updated <span id="time" style="font-family:var(--mono);">{ds['last_update']}</span></div>
            </div>
            <div class="metric">
                <div class="metric-label">Door Lock &amp; Camera</div>
                <div class="metric-val state" id="lock">{ds['door_lock']}</div>
                <div class="metric-sub">{ds['camera_mode']}</div>
            </div>
            <div class="metric">
                <div class="metric-label">Telemetry Packets</div>
                <div class="metric-val" id="cnt">{ds['telemetry_sent']}</div>
                <div class="metric-sub">{telemetry_note}</div>
            </div>
        </section>

        <section class="panel">
            <div class="panel-head">
                <h2>Device Actions</h2>
                <span>Generates normal device traffic</span>
            </div>
            <div class="panel-body">
                <button class="btn btn-primary" onclick="sendNormalAction('sync_ntp')">
                    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg>
                    Sync NTP (UDP 123)
                </button>
                <button class="btn" onclick="sendNormalAction('send_mqtt')">
                    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12.55a11 11 0 0 1 14.08 0"/><path d="M1.42 9a16 16 0 0 1 21.16 0"/><path d="M8.53 16.11a6 6 0 0 1 6.95 0"/><line x1="12" y1="20" x2="12.01" y2="20"/></svg>
                    Publish MQTT (TCP 1883)
                </button>
                <button class="btn" onclick="sendNormalAction('toggle_lock')">
                    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="11" width="18" height="11" rx="2" ry="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/></svg>
                    Toggle Door Lock
                </button>
            </div>
            <div class="status-bar" id="msg">Ready.</div>
        </section>

        <div class="footnote">
            <span>Embedded Appliance Portal &middot; Fail-closed access control</span>
            <span>Auto-refresh 2s</span>
        </div>
    </div>
    <script>
        async function sendNormalAction(act) {{
            const msgEl = document.getElementById('msg');
            try {{
                const res = await fetch('/api/user_action?act=' + encodeURIComponent(act), {{method: 'POST'}});
                const data = await res.json().catch(() => ({{}}));
                msgEl.innerText = data.message || data.error || ('HTTP ' + res.status);
                msgEl.className = res.ok ? 'status-bar ok' : 'status-bar err';
                if (res.ok) refreshStatus();
            }} catch (e) {{
                msgEl.innerText = 'Connection error: ' + e.message;
                msgEl.className = 'status-bar err';
            }}
        }}
        async function refreshStatus() {{
            try {{
                const res = await fetch('/api/status');
                if (!res.ok) return;
                const d = await res.json();
                document.getElementById('temp').innerText = d.temperature + ' °C / ' + d.humidity + '%';
                document.getElementById('lock').innerText = d.door_lock;
                document.getElementById('cnt').innerText = d.telemetry_sent;
                document.getElementById('time').innerText = d.last_update;
            }} catch (e) {{}}
        }}
        setInterval(refreshStatus, 2000);
    </script>
</body>
</html>"""


if __name__ == '__main__':
    raise SystemExit(
        'live_demo/victim_iot_server.py no longer runs a server '
        '(ponytail round-2 #1). Use blue_team/iot_network_sensor.py '
        '(IoTSensorNode) instead.'
    )
