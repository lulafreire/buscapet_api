"""
Configuração da suíte de testes.

O ambiente é configurado ANTES de qualquer import da aplicação, para que
`config.py` e `models.py` usem um banco de testes isolado (o banco de
desenvolvimento não é tocado) e o rate limit não atrapalhe os testes.
"""

import os
import pathlib

TEST_DB = pathlib.Path(__file__).resolve().parent / "buscapet_test.db"

os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB.as_posix()}"
os.environ["AUTH_RATE_LIMIT"] = "1000/minute"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from main import app
from models import Base, User, db
from security import hash_password

ADMIN_EMAIL = "admin@buscapetest.com"
ADMIN_PASSWORD = "admin1234"


@pytest.fixture(scope="session", autouse=True)
def database():
    if TEST_DB.exists():
        TEST_DB.unlink()
    Base.metadata.create_all(db)
    yield db
    db.dispose()
    if TEST_DB.exists():
        TEST_DB.unlink()


@pytest.fixture()
def client():
    with TestClient(app) as test_client:
        yield test_client


def register_and_login(client: TestClient, name: str = "Usuária Teste") -> dict:
    """Cria um usuário novo (e-mail único) e devolve o header Authorization."""
    import uuid

    email = f"{uuid.uuid4().hex[:12]}@buscapetest.com"
    response = client.post(
        "/auth/register",
        json={"name": name, "email": email, "password": "senha1234"},
    )
    assert response.status_code == 200, response.text
    response = client.post(
        "/auth/login", json={"email": email, "password": "senha1234"}
    )
    assert response.status_code == 200, response.text
    tokens = response.json()
    return {
        "headers": {"Authorization": f"Bearer {tokens['access_token']}"},
        "refresh_token": tokens["refresh_token"],
        "email": email,
    }


@pytest.fixture()
def admin_auth(client) -> dict:
    """Garante um admin na base e devolve o header Authorization dele."""
    Session = sessionmaker(bind=db)
    session = Session()
    if not session.query(User).filter(User.email == ADMIN_EMAIL).first():
        session.add(
            User(
                name="Admin Teste",
                email=ADMIN_EMAIL,
                password_hash=hash_password(ADMIN_PASSWORD),
                admin=True,
            )
        )
        session.commit()
    session.close()

    response = client.post(
        "/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD}
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}
