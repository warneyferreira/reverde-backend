import pytest
from django.contrib import admin
from django.test import Client
from django.urls import reverse
from rest_framework.test import APIClient

from coletas.models import Coleta, SolicitacaoColeta
from contas.models import Usuario
from ofertas.models import Oferta
from pontos.models import PontoGeracao

pytestmark = pytest.mark.django_db


def _executar_acao(client, acao, ids):
    return client.post(
        reverse("admin:contas_usuario_changelist"),
        {
            "action": acao,
            "_selected_action": [str(item_id) for item_id in ids],
        },
    )


def test_todos_os_modelos_estao_registrados():
    for modelo in (Usuario, PontoGeracao, Oferta, SolicitacaoColeta, Coleta):
        assert modelo in admin.site._registry


def test_admin_acessa_todas_as_listagens(admin_user):
    client = Client()
    client.force_login(admin_user)

    for nome in (
        "admin:contas_usuario_changelist",
        "admin:pontos_pontogeracao_changelist",
        "admin:ofertas_oferta_changelist",
        "admin:coletas_solicitacaocoleta_changelist",
        "admin:coletas_coleta_changelist",
    ):
        assert client.get(reverse(nome)).status_code == 200


def test_admin_so_aceita_staff(usuario_factory):
    comum = usuario_factory(email="comum@example.com", perfil="RECEPTOR")
    client = Client()
    client.force_login(comum)

    response = client.get(reverse("admin:index"))

    assert response.status_code == 302
    assert "/admin/login/" in response.url


def test_acao_validar_usuario(admin_user, usuario_factory):
    usuario = usuario_factory(email="pendente@example.com", perfil="GERADOR")
    client = Client()
    client.force_login(admin_user)

    response = _executar_acao(client, "validar_usuarios", [usuario.id])

    assert response.status_code == 302
    usuario.refresh_from_db()
    assert usuario.validado is True


def test_acao_bloquear_impede_login_e_preserva_superusuario(admin_user, usuario_factory):
    usuario = usuario_factory(email="bloquear@example.com", perfil="RECEPTOR")
    client = Client()
    client.force_login(admin_user)

    response = _executar_acao(
        client, "bloquear_usuarios", [usuario.id, admin_user.id]
    )

    assert response.status_code == 302
    usuario.refresh_from_db()
    admin_user.refresh_from_db()
    assert usuario.is_active is False
    assert admin_user.is_active is True

    login = APIClient().post(
        reverse("contas:token"),
        {"email": "bloquear@example.com", "password": "senha-forte-123"},
        format="json",
    )
    assert login.status_code == 401


def test_acao_desbloquear_usuario(admin_user, usuario_factory):
    usuario = usuario_factory(
        email="inativo@example.com", perfil="RECEPTOR", is_active=False
    )
    client = Client()
    client.force_login(admin_user)

    response = _executar_acao(client, "desbloquear_usuarios", [usuario.id])

    assert response.status_code == 302
    usuario.refresh_from_db()
    assert usuario.is_active is True


def test_admin_cria_usuario_com_senha_hasheada(admin_user):
    client = Client()
    client.force_login(admin_user)

    response = client.post(
        reverse("admin:contas_usuario_add"),
        {
            "email": "novo-admin@example.com",
            "nome": "Novo Usuário",
            "telefone": "86999998888",
            "perfil": "RECEPTOR",
            "validado": "on",
            "is_active": "on",
            "password1": "senha-forte-123",
            "password2": "senha-forte-123",
            "_save": "Salvar",
        },
    )

    assert response.status_code == 302
    usuario = Usuario.objects.get(email="novo-admin@example.com")
    assert usuario.check_password("senha-forte-123")
    assert usuario.perfil == "RECEPTOR"
    assert usuario.validado is True


def test_admin_altera_senha_pelo_formulario(admin_user, usuario_factory):
    usuario = usuario_factory(email="trocar@example.com", perfil="RECEPTOR")
    client = Client()
    client.force_login(admin_user)

    response = client.post(
        reverse("admin:contas_usuario_change", args=[usuario.id]),
        {
            "email": usuario.email,
            "nome": usuario.nome,
            "telefone": usuario.telefone,
            "perfil": usuario.perfil,
            "is_active": "on",
            "nova_senha": "senha-nova-456",
            "_save": "Salvar",
        },
    )

    assert response.status_code == 302
    usuario.refresh_from_db()
    assert usuario.check_password("senha-nova-456")
