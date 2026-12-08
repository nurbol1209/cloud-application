#!/usr/bin/env bash
# ЛР 43: воспроизводимая политика UFW для HTTP(80)/HTTPS(443).
# НЕ очищает правила, НЕ меняет SSH, НЕ включает выключенный firewall сам:
# apply требует уже активный UFW. Использование: apply|remove|status
set -Eeuo pipefail

CONFIG="${CLOUDAPP_LR43_ENV:-/etc/cloud-application/network-policy-lr43.env}"
UFW="${UFW:-/usr/sbin/ufw}"

if [[ "$(id -u)" -ne 0 ]]; then
    echo "Run this script as root" >&2
    exit 1
fi
[[ -r "$CONFIG" ]] || { echo "Configuration file not found: $CONFIG" >&2; exit 1; }
[[ -x "$UFW" ]] || { echo "UFW is not installed" >&2; exit 1; }

# shellcheck disable=SC1090
source "$CONFIG"
: "${LAB_IF:?Interface is not configured}"
: "${VM_LAB_IP:?Server IP is not configured}"
: "${CLIENT_IP:?Client IP is not configured}"

if ! ip link show "$LAB_IF" >/dev/null 2>&1; then
    echo "Network interface not found: $LAB_IF" >&2
    exit 1
fi
if ! ip -4 -o addr show dev "$LAB_IF" | awk '{print $4}' | cut -d/ -f1 | grep -Fxq "$VM_LAB_IP"; then
    echo "Server IP $VM_LAB_IP does not belong to $LAB_IF" >&2
    exit 1
fi

has_rule() {
    LC_ALL=C "$UFW" status numbered | grep -Fq "$1"
}

apply_policy() {
    if ! LC_ALL=C "$UFW" status | grep -q '^Status: active'; then
        echo "UFW is inactive. Review management access first, then: ufw enable" >&2
        exit 1
    fi
    # Порядок: сначала deny-остальные, затем allow-клиент в голову - итог:
    # allow(client) выше deny(any) для каждого порта. Повторный apply идемпотентен
    # по смыслу: старые LR43-правила сначала снимаются.
    remove_policy >/dev/null 2>&1 || true
    "$UFW" insert 1 deny in on "$LAB_IF" from any to "$VM_LAB_IP" port 80 proto tcp comment 'LR43 deny HTTP others'
    "$UFW" insert 1 deny in on "$LAB_IF" from any to "$VM_LAB_IP" port 443 proto tcp comment 'LR43 deny HTTPS others'
    "$UFW" insert 1 allow in on "$LAB_IF" from "$CLIENT_IP" to "$VM_LAB_IP" port 80 proto tcp comment 'LR43 allow HTTP client'
    "$UFW" insert 1 allow in on "$LAB_IF" from "$CLIENT_IP" to "$VM_LAB_IP" port 443 proto tcp comment 'LR43 allow HTTPS client'
    echo "Cloud Application LR43 policy applied"
    "$UFW" status numbered
}

remove_policy() {
    "$UFW" --force delete allow in on "$LAB_IF" from "$CLIENT_IP" to "$VM_LAB_IP" port 443 proto tcp || true
    "$UFW" --force delete allow in on "$LAB_IF" from "$CLIENT_IP" to "$VM_LAB_IP" port 80 proto tcp || true
    "$UFW" --force delete deny in on "$LAB_IF" from any to "$VM_LAB_IP" port 443 proto tcp || true
    "$UFW" --force delete deny in on "$LAB_IF" from any to "$VM_LAB_IP" port 80 proto tcp || true
    echo "LR43 network policy removed"
}

case "${1:-status}" in
    apply) apply_policy ;;
    remove) remove_policy ;;
    status) "$UFW" status numbered ;;
    *) echo "Usage: $0 {apply|remove|status}" >&2; exit 1 ;;
esac
