"""ЛР 47: ручное (скриптовое) выполнение TC-001..TC-010 через HTTPS стенда.

Учётные данные берутся только из переменных окружения:
  LR47_USERNAME / LR47_PASSWORD - учебная запись с services.read/write.
Токен никуда не пишется и в журнал не попадает (печатается только факт входа).
Записи создаются с маркером LR47 и удаляются в конце через API.
"""

import os
import ssl
import sys

import httpx

BASE = os.environ.get("CLOUDAPP_URL", "https://cloudapp.test")
CA = os.environ.get("CLOUDAPP_CA", "labs/lab-42/deploy/nginx/tls/ca.crt")
USERNAME = os.environ.get("LR47_USERNAME", "")
PASSWORD = os.environ.get("LR47_PASSWORD", "")

RESULTS = []


def record(tc: str, expected: str, actual: str, status: str, note: str = "") -> None:
    RESULTS.append((tc, expected, actual, status, note))
    print(
        f"{tc}: {status} | expected={expected} | actual={actual}"
        + (f" | {note}" if note else "")
    )


class _ResolveTransport(httpx.BaseTransport):
    """Соединение - на 127.0.0.1, а SNI/проверка имени - cloudapp.test.

    httpx extensions: {"sni_hostname": ...} пробрасывается в httpcore start_tls,
    поэтому сертификат проверяется именно для доменного имени (аналог curl --resolve).
    """

    def __init__(self, inner):
        self._inner = inner

    def handle_request(self, request):
        host = request.url.host
        request.url = request.url.copy_with(host="127.0.0.1")
        request.extensions = {**request.extensions, "sni_hostname": host}
        return self._inner.handle_request(request)

    def close(self):
        self._inner.close()


def main() -> int:
    ctx = ssl.create_default_context(cafile=CA)
    transport = _ResolveTransport(httpx.HTTPTransport(verify=ctx, retries=1))
    with httpx.Client(
        base_url=BASE,
        transport=transport,
        timeout=10,
        trust_env=False,
        follow_redirects=False,
    ) as c:
        # --- TC-001..TC-003 (без токена) ---
        r = c.get("/status")
        body = (
            r.json()
            if r.headers.get("content-type", "").startswith("application/json")
            else {}
        )
        ok = r.status_code == 200 and body.get("status") == "ok"
        record(
            "TC-001",
            "200 status=ok",
            f"{r.status_code} {body.get('status')}",
            "PASS" if ok else "FAIL",
        )

        r2 = c.get("/status")
        ok2 = r2.url.scheme == "https" and r2.status_code == 200
        record(
            "TC-002",
            "https 200 без -k",
            f"scheme={r2.url.scheme} code={r2.status_code}",
            "PASS" if ok2 else "FAIL",
        )

        rd = c.get("/docs")
        ok3a = rd.status_code == 200 and "swagger-ui" in rd.text.lower()
        record(
            "TC-003a", "200 swagger-ui", f"{rd.status_code}", "PASS" if ok3a else "FAIL"
        )
        ro = c.get("/openapi.json")
        schema = ro.json() if ro.status_code == 200 else {}
        ok3b = (
            ro.status_code == 200
            and "openapi" in schema
            and "/status" in schema.get("paths", {})
        )
        record(
            "TC-003b",
            "200 openapi + /status path",
            f"{ro.status_code}",
            "PASS" if ok3b else "FAIL",
        )

        # --- TC-008 до входа (без токена) ---
        rm = c.get("/auth/me")
        ok8 = rm.status_code == 401 and "detail" in (
            rm.json()
            if rm.headers.get("content-type", "").startswith("application/json")
            else {}
        )
        record(
            "TC-008",
            "401 + detail без токена",
            f"{rm.status_code}",
            "PASS" if ok8 else "FAIL",
        )

        if not USERNAME or not PASSWORD:
            for tc in ("TC-004", "TC-005", "TC-006", "TC-007", "TC-009", "TC-010"):
                record(
                    tc,
                    "требуется токен",
                    "нет LR47_USERNAME/LR47_PASSWORD",
                    "BLOCKED",
                    "задать учебную учётную запись",
                )
            print(
                "\nИтог: TC-001..003,008 выполнены; записьные тесты BLOCKED (нет учебной учётной записи)."
            )
            return 0

        login = c.post("/auth/login", json={"username": USERNAME, "password": PASSWORD})
        if login.status_code != 200:
            for tc in ("TC-004", "TC-005", "TC-006", "TC-007", "TC-009", "TC-010"):
                record(
                    tc,
                    "200 login",
                    f"login={login.status_code}",
                    "BLOCKED",
                    "учётная запись не подошла",
                )
            print("\nИтог: вход не выполнен, записьные тесты BLOCKED.")
            return 0
        token = login.json()["access_token"]
        auth = {"Authorization": f"Bearer {token}"}
        print("login: OK (токен не выводится)")

        created_ids = []
        try:
            # --- TC-005: создание по TD-01 ---
            payload = {
                "name": "LR47 Test Service",
                "type": "monitoring",
                "status": "running",
            }
            rc = c.post("/services", json=payload, headers=auth)
            created = (
                rc.json()
                if rc.headers.get("content-type", "").startswith("application/json")
                else {}
            )
            new_id = created.get("id")
            ok5 = rc.status_code == 201 and isinstance(new_id, int)
            record(
                "TC-005",
                "201 + id",
                f"{rc.status_code} id={new_id}",
                "PASS" if ok5 else "FAIL",
            )
            if ok5:
                created_ids.append(new_id)
                rg = c.get(f"/services/{new_id}", headers=auth)
                got = (
                    rg.json()
                    if rg.headers.get("content-type", "").startswith("application/json")
                    else {}
                )
                ok4 = (
                    rg.status_code == 200
                    and got.get("name") == payload["name"]
                    and got.get("status") == "running"
                )
                record(
                    "TC-004",
                    "200 совпадение полей",
                    f"{rg.status_code} name={got.get('name')!r}",
                    "PASS" if ok4 else "FAIL",
                )
            else:
                record(
                    "TC-004",
                    "200 по существующему id",
                    "нет созданной записи",
                    "BLOCKED",
                )

            # --- TC-009: фильтр статуса ---
            rf = c.get("/services", params={"status": "running"}, headers=auth)
            items = rf.json() if rf.status_code == 200 else []
            ok9 = rf.status_code == 200 and all(
                i.get("status") == "running" for i in items
            )
            record(
                "TC-009",
                "200, только running",
                f"{rf.status_code} n={len(items) if isinstance(items, list) else '?'}",
                "PASS" if ok9 else "FAIL",
            )

            # --- TC-006: несуществующий id (предварительно сверим со списком) ---
            rlist = c.get("/services", headers=auth)
            ids = {
                s.get("id") for s in (rlist.json() if rlist.status_code == 200 else [])
            }
            missing_id = 999999
            while missing_id in ids:
                missing_id += 1
            r404 = c.get(f"/services/{missing_id}", headers=auth)
            ok6 = r404.status_code == 404
            record(
                "TC-006",
                "404 Service not found",
                f"{r404.status_code} id={missing_id}",
                "PASS" if ok6 else "FAIL",
            )

            # --- TC-007: TD-02..TD-06 ---
            cases = [
                (
                    "TD-02",
                    {"name": "A", "type": "monitoring", "status": "running"},
                    422,
                ),
                ("TD-03", {"name": "LR47 NoStatus", "type": "monitoring"}, 422),
                (
                    "TD-04",
                    {
                        "name": "LR47 BadStatus",
                        "type": "monitoring",
                        "status": "paused",
                    },
                    422,
                ),
                (
                    "TD-05",
                    {"name": "AB", "type": "monitoring", "status": "running"},
                    201,
                ),
                (
                    "TD-06",
                    {"name": "X" * 101, "type": "monitoring", "status": "running"},
                    422,
                ),
            ]
            variant_results = []
            for td, data, expected_code in cases:
                rv = c.post("/services", json=data, headers=auth)
                v_ok = rv.status_code == expected_code
                variant_results.append(v_ok)
                if expected_code == 201 and rv.status_code == 201:
                    vid = rv.json().get("id")
                    if isinstance(vid, int):
                        created_ids.append(vid)
                record(
                    f"TC-007/{td}",
                    str(expected_code),
                    f"{rv.status_code}",
                    "PASS" if v_ok else "FAIL",
                )
            tc007 = "PASS" if all(variant_results) else "FAIL"
            record("TC-007", "все варианты TD-02..TD-06", "см. варианты выше", tc007)

            # --- TC-010: DELETE учебной записи ---
            if created_ids:
                victim = created_ids[0]
                rd2 = c.delete(f"/services/{victim}", headers=auth)
                rg2 = c.get(f"/services/{victim}", headers=auth)
                ok10 = rd2.status_code == 200 and rg2.status_code == 404
                record(
                    "TC-010",
                    "DELETE 200, затем GET 404",
                    f"del={rd2.status_code} get={rg2.status_code} id={victim}",
                    "PASS" if ok10 else "FAIL",
                )
                created_ids.remove(victim)
            else:
                record(
                    "TC-010",
                    "DELETE 200, затем GET 404",
                    "нет учебной записи",
                    "BLOCKED",
                )
        finally:
            # Очистка оставшихся учебных записей через API (если API разрешает)
            for cid in created_ids:
                try:
                    c.delete(f"/services/{cid}", headers=auth)
                except Exception:
                    pass
            print(f"cleanup: удалено учебных записей через API: {len(created_ids)}")

        # Итоговая сводка (по TC, без двойного учёта вариантов)
        by_tc = {}
        for tc, _e, _a, st, _n in RESULTS:
            base_tc = (
                tc.split("/")[0]
                .replace("TC-003a", "TC-003")
                .replace("TC-003b", "TC-003")
            )
            by_tc.setdefault(base_tc, []).append(st)
        print("\nСводка по TC:")
        for tc in sorted(by_tc):
            sts = by_tc[tc]
            final = (
                "FAIL" if "FAIL" in sts else ("BLOCKED" if "BLOCKED" in sts else "PASS")
            )
            print(f"  {tc}: {final} ({', '.join(sts)})")
        return 0


if __name__ == "__main__":
    sys.exit(main())
