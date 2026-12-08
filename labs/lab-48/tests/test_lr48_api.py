"""ЛР 48: автоматизированные проверки Cloud Application по HTTPS (httpx + pytest).

Окружение (задаётся оператором, секреты в Git не хранятся):
  CLOUDAPP_URL - база, по умолчанию https://cloudapp.test
  CLOUDAPP_CA  - путь к CA-сертификату учебного центра (labs/lab-42/deploy/nginx/tls/ca.crt)
Тесты только читают (GET), записи не создают и не удаляют.
"""

import os
import ssl

import httpx
import pytest


class ResolveTransport(httpx.BaseTransport):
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


@pytest.fixture
def client():
    url = os.environ.get("CLOUDAPP_URL", "https://cloudapp.test")
    ca = os.environ.get("CLOUDAPP_CA", "labs/lab-42/deploy/nginx/tls/ca.crt")
    assert url.startswith("https://"), "база должна быть HTTPS"
    context = ssl.create_default_context(cafile=ca)
    transport = ResolveTransport(httpx.HTTPTransport(verify=context, retries=1))
    with httpx.Client(
        base_url=url,
        transport=transport,
        timeout=10,
        trust_env=False,
        follow_redirects=False,
    ) as c:
        yield c


def test_tc001_status(client):
    response = client.get("/status")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_tc002_https(client):
    response = client.get("/status")
    assert response.url.scheme == "https"
    assert response.status_code == 200


def test_tc003_docs(client):
    response = client.get("/docs")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "swagger-ui" in response.text.lower()


def test_tc003_openapi(client):
    response = client.get("/openapi.json")
    assert response.status_code == 200
    schema = response.json()
    assert "openapi" in schema
    assert "/status" in schema["paths"]


def test_tc008_unauthenticated(client):
    response = client.get("/auth/me")
    assert response.status_code == 401
    assert "detail" in response.json()
