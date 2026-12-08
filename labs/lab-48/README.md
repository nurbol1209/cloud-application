# Лабораторная работа № 48. Автоматизация тестирования

**Дисциплина:** Управление работами и разработка программного обеспечения облачных систем  
**Результат обучения:** РО 3.2. Эксплуатировать облачные системы  
**Тема:** pytest + httpx по HTTPS (TC-001, TC-002, TC-003×2, TC-008), повторяемость и чувствительность

## Цель работы

Перевести часть ручных проверок ЛР 46–47 в автоматизированные тесты: fixture-клиент с проверкой TLS по учебному CA, проверки кода и тела ответа, повторные запуски, контролируемый отказ (мутация ожидания) и восстановление.

## Среда

- Python 3.13+, Docker Desktop 29.9.3 (Linux containers), Windows 10.
- Стек из ЛР 39-42: проект `cloudapp-lr40` (app/db/notification/migrate), Nginx отдельным
  контейнером на `127.0.0.1:80/443`, приложение публикуется только на `127.0.0.1:8080`.
- Фактический LAB_IP в текущем запуске определён автоматически — `192.168.0.20/24`.

Используется корневое окружение проекта (`.venv` содержит pytest 9.2 + httpx). Отдельное `.venv-test` из задания не требуется, но путь к CA/`CLOUDAPP_URL` задаётся переменными окружения.

## Тесты

Файл [tests/test_lr48_api.py](tests/test_lr48_api.py): `test_tc001_status`, `test_tc002_https`, `test_tc003_docs`, `test_tc003_openapi`, `test_tc008_unauthenticated` — только GET, записи не создаются.

```bash
CLOUDAPP_URL=https://cloudapp.test CLOUDAPP_CA=labs/lab-42/deploy/nginx/tls/ca.crt \
  .venv/Scripts/python.exe -m pytest labs/lab-48/tests/test_lr48_api.py -v
```

## Результаты (факт запуска)

Выводы сохранены в `docs/lr48_run1.txt`, `lr48_run2.txt`, `lr48_controlled_fail.txt`, `lr48_final_run.txt`: два обычных запуска — **5 passed**; мутация 200→201 — **1 failed** (`assert 200 == 201`, демонстрационный отказ теста); после восстановления — снова **5 passed**. TC-003 пройден обеими функциями. Итоги — [docs/testing/automation-results.md](docs/testing/automation-results.md).

Отчёт: [docs/lr48_report.docx](docs/lr48_report.docx).
