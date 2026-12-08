# Автоматизация тестирования (ЛР 48)

- Дата: 09.12.2026. Стенд: `https://cloudapp.test` (Nginx + учебный CA из ЛР 42, проверка TLS включена, без `-k`/`verify=False`).
- Набор: `tests/test_lr48_api.py` — 5 функций (`test_tc001_status`, `test_tc002_https`, `test_tc003_docs`, `test_tc003_openapi`, `test_tc008_unauthenticated`), только GET, записи не создаются.
- Запуск 1 (-v) и запуск 2 (-q): **5 passed** — см. `docs/lr48_run1.txt`, `docs/lr48_run2.txt`.
- Контролируемый отказ: ожидание 200→201 в TC-001 дало **1 failed** (`AssertionError: assert 200 == 201`) — см. `docs/lr48_controlled_fail.txt`; ожидание возвращено, итоговый запуск снова **5 passed** (`docs/lr48_final_run.txt`).
- TC-003 состоит из двух функций; обе пройдены. Ошибок окружения (ERROR/SKIPPED) в итоговых запусках нет.
- Дефектов приложения не обнаружено: контролируемый FAILED — демонстрация чувствительности теста, а не отказ стенда.
- Запуск из корня репозитория: `.venv/Scripts/python.exe -m pytest labs/lab-48/tests/test_lr48_api.py -v` при заданных `CLOUDAPP_URL`/`CLOUDAPP_CA`.
