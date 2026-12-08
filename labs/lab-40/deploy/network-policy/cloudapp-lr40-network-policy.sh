#!/bin/sh
# ЛР 40: идемпотентное применение политики CLOUDAPP-LR40 в DOCKER-USER.
# Использование: cloudapp-lr40-network-policy.sh apply|remove|status
set -eu

ENV_FILE="${CLOUDAPP_NETWORK_POLICY_ENV:-/etc/cloud-application/network-policy.env}"
if [ -f "$ENV_FILE" ]; then
    # shellcheck disable=SC1090
    . "$ENV_FILE"
fi
: "${LAB_IF:?LAB_IF не задан (см. network-policy.env.example)}"
: "${VM_LAB_IP:?VM_LAB_IP не задан}"
: "${CLIENT_IP:?CLIENT_IP не задан}"
APP_HOST_PORT="${APP_HOST_PORT:-8080}"

IPTABLES="${IPTABLES:-/usr/sbin/iptables}"
CHAIN=CLOUDAPP-LR40

jump_exists() {
    $IPTABLES -C DOCKER-USER \
        -i "$LAB_IF" -p tcp \
        -m conntrack --ctorigdst "$VM_LAB_IP" --ctorigdstport "$APP_HOST_PORT" \
        -j "$CHAIN" 2>/dev/null
}

apply_policy() {
    $IPTABLES -N "$CHAIN" 2>/dev/null || true
    $IPTABLES -F "$CHAIN"
    $IPTABLES -A "$CHAIN" -s "$CLIENT_IP/32" -j ACCEPT
    $IPTABLES -A "$CHAIN" -j DROP
    if ! jump_exists; then
        $IPTABLES -I DOCKER-USER 1 \
            -i "$LAB_IF" -p tcp \
            -m conntrack --ctorigdst "$VM_LAB_IP" --ctorigdstport "$APP_HOST_PORT" \
            -j "$CHAIN"
    fi
    echo "policy applied: $CHAIN ACCEPT $CLIENT_IP -> DROP others (dst $VM_LAB_IP:$APP_HOST_PORT via $LAB_IF)"
}

remove_policy() {
    while jump_exists; do
        $IPTABLES -D DOCKER-USER 1 2>/dev/null || break
    done
    $IPTABLES -F "$CHAIN" 2>/dev/null || true
    echo "policy removed: $CHAIN"
}

case "${1:-status}" in
    apply) apply_policy ;;
    remove) remove_policy ;;
    status)
        $IPTABLES -S DOCKER-USER 2>/dev/null || echo "DOCKER-USER недоступна"
        $IPTABLES -L "$CHAIN" -n -v --line-numbers 2>/dev/null || echo "chain $CHAIN отсутствует"
        ;;
    *) echo "Usage: $0 {apply|remove|status}"; exit 1 ;;
esac
