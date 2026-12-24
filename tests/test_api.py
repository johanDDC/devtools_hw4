import json
import os
import subprocess
import sys
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient

TEST_DATABASE_URL = "postgresql+asyncpg://memory_test:memory_test@127.0.0.1:55432/memory_test"
TEST_USERNAME = "test-user"
TEST_PASSWORD = "test-password"
TIMESTAMP = "2026-12-24 10:00:00"


@pytest.fixture(scope="session", autouse=True)
def prepare_database():
    environment = os.environ.copy()
    environment["DATABASE_URL"] = TEST_DATABASE_URL
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        env=environment,
        check=True,
    )


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", TEST_DATABASE_URL)
    monkeypatch.setenv("APP_USERNAME", TEST_USERNAME)
    monkeypatch.setenv("APP_PASSWORD", TEST_PASSWORD)
    monkeypatch.setenv("JWT_SECRET", "test-secret-with-at-least-32-bytes")
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.setenv("OPENROUTER_MODEL", "test-model")

    from app.main import app

    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def authorization(client):
    response = client.post("/login", json={"username": TEST_USERNAME, "password": TEST_PASSWORD})
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_info(client):
    response = client.get("/info")
    assert response.status_code == 200
    assert response.json() == {"description": "Сервис извлечения и хранения памяти о пользователе для чатовой LLM."}


def test_forward_extracts_and_saves_facts(client, authorization, monkeypatch):
    text = f"Тестовый факт {uuid4()}"

    async def openrouter_response(self, url, **kwargs):
        prompt = kwargs["json"]["messages"][0]["content"]
        assert TIMESTAMP in prompt
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={"choices": [{"message": {"content": json.dumps({"facts": [text]})}}]},
        )

    monkeypatch.setattr(httpx.AsyncClient, "post", openrouter_response)
    response = client.post(
        "/forward",
        headers=authorization,
        json={"timestamp": TIMESTAMP, "messages": [{"role": "user", "content": "Тестовый диалог"}]},
    )
    assert response.status_code == 200

    facts = response.json()["facts"]
    assert len(facts) == 1
    assert isinstance(facts[0]["id"], int)
    assert facts[0]["text"] == text
    assert facts[0]["timestamp"] == TIMESTAMP

    saved = client.get("/facts", headers=authorization)
    assert saved.status_code == 200
    assert facts[0] in saved.json()["facts"]


def test_forward_rejects_invalid_timestamp(client, authorization):
    response = client.post(
        "/forward",
        headers=authorization,
        json={"timestamp": "2026-02-30 10:00:00", "messages": [{"role": "user", "content": "Тест"}]},
    )
    assert response.status_code == 422


def test_facts_requires_authentication(client):
    response = client.get("/facts")
    assert response.status_code == 401
