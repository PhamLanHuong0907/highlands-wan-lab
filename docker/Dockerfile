FROM ubuntu:24.04

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y --no-install-recommends \
    frr frr-pythontools \
    strongswan strongswan-swanctl charon-systemd \
    keepalived \
    openssh-server \
    snmpd snmp \
    rsyslog \
    chrony \
    dnsmasq \
    isc-dhcp-relay \
    isc-dhcp-client \
    vsftpd ftp \
    iperf3 \
    nftables iptables \
    iproute2 iputils-ping iputils-arping traceroute \
    curl wget netcat-openbsd dnsutils telnet \
    tcpdump net-tools ethtool bridge-utils vlan \
    python3 procps kmod \
    && rm -rf /var/lib/apt/lists/*

# Enable FRR daemons (zebra, ospfd)
RUN sed -i 's/^ospfd=no/ospfd=yes/' /etc/frr/daemons \
    && sed -i 's/^staticd=no/staticd=yes/' /etc/frr/daemons

# Create admin user for SSH tests (KB9)
RUN useradd -m -s /bin/bash admin \
    && echo "admin:Highlands@2026" | chpasswd \
    && mkdir -p /run/sshd /var/run/frr /var/log/highlands

# Configure SSH (disable root login, allow password auth for admin lab testing)
RUN sed -i 's/^#PermitRootLogin.*/PermitRootLogin no/' /etc/ssh/sshd_config \
    && sed -i 's/^#PasswordAuthentication.*/PasswordAuthentication yes/' /etc/ssh/sshd_config

COPY entrypoint.sh /usr/local/bin/entrypoint.sh
RUN chmod +x /usr/local/bin/entrypoint.sh

ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
