FROM debian:bookworm-slim

ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
    python3 \
    tcpdump \
    nmap \
    hping3 \
    curl \
    dnsutils \
    openssl \
    iproute2 \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /lab
COPY *.py /lab/
RUN chmod +x /lab/*.py
