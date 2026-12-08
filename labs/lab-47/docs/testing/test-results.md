# Результаты тестирования (ЛР 47)

Стенд: `https://cloudapp.test` (Nginx + учебный CA, без `-k`), фактический API — Services (`POST /services` 201). Учебная запись `lr47admin` (administrator) для записи, `lr47viewer` (viewer) для проверки 403. Пароли и токены в документ не включаются. Источник доказательств: `docs/lr47_evidence.txt` (вывод `scripts/lr47/run_lab47.py`).

| ID | Ожидалось | Факт | Статус |
|---|---|---|---|
| TC-001 | 200, `status="ok"` | 200 ok | PASS |
| TC-002 | HTTPS 200 без `-k` | scheme=https code=200 | PASS |
| TC-003a | `/docs` 200 swagger-ui | 200 | PASS |
| TC-003b | `/openapi.json` 200, путь `/status` | 200 | PASS |
| TC-004 | GET существующей записи 200 | 200, поля совпали | PASS |
| TC-005 | POST TD-01 → 201 + GET 200 | 201 id=4, GET 200 | PASS |
| TC-006 | GET отсутствующего id → 404 | 404 | PASS |
| TC-007/TD-02 | 422 (name 1 симв.) | 422 | PASS |
| TC-007/TD-03 | 422 (нет status) | 422 | PASS |
| TC-007/TD-04 | 422 (status=paused) | 422 | PASS |
| TC-007/TD-05 | 201 (name ровно 2 симв.) | 201 | PASS |
| TC-007/TD-06 | 422 (name 101 симв.) | 422 | PASS |
| TC-008 | GET /auth/me без токена → 401+detail | 401 | PASS |
| TC-009 (СРСП) | Фильтр status=running | 200, только running | PASS |
| TC-010 (СРСП) | DELETE → GET 404 | del=200 get=404 | PASS |
| СРСП 403 | viewer POST /services → 403 | 403 | PASS |

Итог по TC-001…TC-008: PASS 8/8 (100% среди завершённых). Дефекты: не обнаружены (`defects.md` фиксирует отсутствие). Учебные сервисы удалены через API; остались только исходные 3 записи.
