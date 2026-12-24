FROM debian:bookworm-slim

ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
    python3 \
    nmap \
    hping3 \
    hydra \
    netcat-openbsd \
    curl \
    dnsutils \
    openssl \
    iptables \
    iproute2 \
    tcpdump \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /lab
COPY red_tool_console.py /lab/red_tool_console.py
COPY victim_portal_server.py /lab/victim_portal_server.py
RUN printf "123456\nadmin\nroot\nvizxv\nxc3511\nsupport\n" > /lab/mini_pass.txt
