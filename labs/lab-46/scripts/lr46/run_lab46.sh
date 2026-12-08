#!/usr/bin/env bash
# ЛР 46: пробные проверки TC-001 и TC-006 + проверка комплектности документации.
set -uo pipefail
LAB_DIR=$(cd "$(dirname "$0")/../.." && pwd -W 2>/dev/null || pwd)
EVIDENCE="$LAB_DIR/docs/lr46_evidence.txt"
mkdir -p "$LAB_DIR/docs"
cd "$LAB_DIR" || exit 1
exec > >(tee "$EVIDENCE") 2>&1
CA="$LAB_DIR/../lab-42/deploy/nginx/tls/ca.crt"
run() { printf '\n$ %s\n' "$*"; set +e; "$@"; local rc=$?; set -e; printf '[exit=%s]\n' "$rc"; return 0; }
section() { printf '\n\n========== %s ==========\n' "$*"; }

section "1. Комплект тестовой документации"
run ls -la docs/testing/
for f in test-plan.md test-cases.md test-data.md test-results.md; do test -s "docs/testing/$f" && echo "$f: OK" || echo "$f: MISSING"; done
run grep -c "TC-001" docs/testing/test-cases.md || true
run grep -n "REQ-0" docs/testing/test-plan.md | head -n 12

section "2. Пробный TC-001 (HTTPS /status по учебному CA)"
run curl --ssl-no-revoke --noproxy '*' --cacert "$CA" --max-time 5 -s --resolve cloudapp.test:443:127.0.0.1 https://cloudapp.test/status
run curl --ssl-no-revoke --noproxy '*' --cacert "$CA" --max-time 5 -s -o /dev/null -w 'code=%{http_code} scheme=%{scheme} size=%{size_download}\n' --resolve cloudapp.test:443:127.0.0.1 https://cloudapp.test/status

section "3. Пробный TC-006 без токена (ожидается 401; с токеном в LR47 - 404)"
run curl --ssl-no-revoke --noproxy '*' --cacert "$CA" --max-time 5 -s -o /dev/null -w 'anon code=%{http_code}\n' --resolve cloudapp.test:443:127.0.0.1 https://cloudapp.test/services/999999
printf '\nВ ЛР47 с токеном admin тот же запрос даёт 404 (PASS). Здесь фиксируется предусловие авторизации.\n'
printf 'Остальные TC намеренно NOT RUN до ЛР 47 (см. docs/testing/test-results.md).\n'
