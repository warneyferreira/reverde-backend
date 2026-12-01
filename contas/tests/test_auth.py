import pytest
from django.contrib.auth import authenticate, get_user_model
from django.urls import reverse
from rest_framework.test import APIClient

pytestmark = pytest.mark.django_db


def _register_payload(**overrides):
    payload = {
        "nome": "Maria da Feira",
        "email": "maria@example.com",
        "telefone": "86988887777",
        "password": "senha-forte-123",
        "perfil": "GERADOR",
    }
    payload.update(overrides)
    return payload


def test_register_creates_user_and_returns_contract_fields():
    response = APIClient().post(
        reverse("contas:register"), _register_payload(), format="json"
    )

    assert response.status_code == 201
    assert response.json() == {
        "id": response.json()["id"],
        "nome": "Maria da Feira",
        "email": "maria@example.com",
        "telefone": "86988887777",
        "perfil": "GERADOR",
        "validado": False,
    }
    usuario = get_user_model().objects.get(email="maria@example.com")
    assert usuario.check_password("senha-forte-123")
    assert not usuario.check_password("senha-forte-123-hash")


def test_register_lowercases_email_and_rejects_duplicate():
    client = APIClient()
    first = client.post(
        reverse("contas:register"),
        _register_payload(email="Maria@Example.com"),
        format="json",
    )
    assert first.status_code == 201
    assert first.json()["email"] == "maria@example.com"

    duplicate = client.post(
        reverse("contas:register"),
        _register_payload(email="MARIA@example.com"),
        format="json",
    )
    assert duplicate.status_code == 400
    assert "email" in duplicate.json()


def test_register_rejects_admin_profile():
    response = APIClient().post(
        reverse("contas:register"),
        _register_payload(perfil="ADMIN"),
        format="json",
    )

    assert response.status_code == 400
    assert "perfil" in response.json()


def test_register_rejects_weak_password():
    response = APIClient().post(
        reverse("contas:register"),
        _register_payload(password="12345678"),
        format="json",
    )

    assert response.status_code == 400
    assert "password" in response.json()


def test_token_returns_access_and_refresh_for_registered_user(usuario_factory):
    usuario_factory(
        email="receptor@example.com", password="senha-forte-123", perfil="RECEPTOR"
    )

    response = APIClient().post(
        reverse("contas:token"),
        {"email": "RECEPTOR@example.com", "password": "senha-forte-123"},
        format="json",
    )

    assert response.status_code == 200
    assert set(response.json()) == {"access", "refresh"}


def test_token_rejects_wrong_password(usuario_factory):
    usuario_factory(email="receptor@example.com", password="senha-forte-123")

    response = APIClient().post(
        reverse("contas:token"),
        {"email": "receptor@example.com", "password": "errada"},
        format="json",
    )

    assert response.status_code == 401
    assert response.json() == {"detail": "E-mail ou senha inválidos."}


def test_token_rejects_blocked_user(usuario_factory):
    usuario_factory(
        email="bloqueado@example.com",
        password="senha-forte-123",
        is_active=False,
    )

    response = APIClient().post(
        reverse("contas:token"),
        {"email": "bloqueado@example.com", "password": "senha-forte-123"},
        format="json",
    )

    assert response.status_code == 401


def test_me_requires_authentication():
    response = APIClient().get(reverse("contas:me"))

    assert response.status_code == 401


def test_me_returns_authenticated_user(gerador):
    client = APIClient()
    client.force_authenticate(gerador)

    response = client.get(reverse("contas:me"))

    assert response.status_code == 200
    assert response.json() == {
        "id": gerador.id,
        "nome": gerador.nome,
        "email": gerador.email,
        "telefone": gerador.telefone,
        "perfil": "GERADOR",
        "validado": False,
    }


def test_token_refresh_returns_new_access(usuario_factory):
    usuario_factory(email="refresh@example.com", password="senha-forte-123")
    login = APIClient().post(
        reverse("contas:token"),
        {"email": "refresh@example.com", "password": "senha-forte-123"},
        format="json",
    )

    response = APIClient().post(
        reverse("contas:token_refresh"),
        {"refresh": login.json()["refresh"]},
        format="json",
    )

    assert response.status_code == 200
    assert "access" in response.json()


def test_create_superuser_sets_admin_profile_and_validation():
    usuario = get_user_model().objects.create_superuser(
        email="Admin@Example.com",
        password="senha-forte-123",
        nome="Administrador",
        telefone="86999990000",
    )

    assert usuario.email == "admin@example.com"
    assert usuario.perfil == "ADMIN"
    assert usuario.validado is True
    assert usuario.is_staff is True
    assert usuario.is_superuser is True
    assert authenticate(email="admin@example.com", password="senha-forte-123") == usuario
