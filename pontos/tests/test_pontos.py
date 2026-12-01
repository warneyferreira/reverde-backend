import pytest
from django.urls import reverse
from rest_framework.test import APIClient

from pontos.models import PontoGeracao

pytestmark = pytest.mark.django_db


def _payload(**overrides):
    payload = {
        "nome": "Feira do Bairro",
        "tipo": "FEIRA",
        "endereco": "Rua das Flores, 123",
        "latitude": -5.0892,
        "longitude": -42.8019,
    }
    payload.update(overrides)
    return payload


def test_gerador_cria_ponto_com_coordenadas(gerador):
    client = APIClient()
    client.force_authenticate(gerador)

    response = client.post(reverse("pontos:list_create"), _payload(), format="json")

    assert response.status_code == 201
    body = response.json()
    assert body["nome"] == "Feira do Bairro"
    assert body["tipo"] == "FEIRA"
    assert body["endereco"] == "Rua das Flores, 123"
    assert body["latitude"] == pytest.approx(-5.0892)
    assert body["longitude"] == pytest.approx(-42.8019)
    ponto = PontoGeracao.objects.get(usuario=gerador)
    assert ponto.localizacao.srid == 4326
    assert ponto.localizacao.x == pytest.approx(-42.8019)


def test_lista_retorna_apenas_ponto_do_gerador_autenticado(gerador, ponto, usuario_factory):
    outro = usuario_factory(
        email="outro@example.com", nome="Outro Gerador", perfil="GERADOR"
    )
    PontoGeracao.objects.create(
        usuario=outro,
        nome="Mercado Central",
        tipo="MERCADO",
        endereco="Centro",
        localizacao=ponto.localizacao,
    )
    client = APIClient()
    client.force_authenticate(gerador)

    response = client.get(reverse("pontos:list_create"))

    assert response.status_code == 200
    assert [item["nome"] for item in response.json()] == [ponto.nome]


def test_gerador_nao_pode_criar_dois_pontos(gerador, ponto):
    client = APIClient()
    client.force_authenticate(gerador)

    response = client.post(reverse("pontos:list_create"), _payload(), format="json")

    assert response.status_code == 400
    assert response.json() == {
        "detail": ["Você já possui um ponto de geração cadastrado."]
    }
    assert PontoGeracao.objects.filter(usuario=gerador).count() == 1


def test_receptor_nao_pode_listar_nem_criar_pontos(receptor):
    client = APIClient()
    client.force_authenticate(receptor)

    listing = client.get(reverse("pontos:list_create"))
    creation = client.post(reverse("pontos:list_create"), _payload(), format="json")

    assert listing.status_code == 403
    assert creation.status_code == 403


def test_anonimo_recebe_401():
    response = APIClient().get(reverse("pontos:list_create"))

    assert response.status_code == 401


def test_coordenadas_invalidas_recebem_400(gerador):
    client = APIClient()
    client.force_authenticate(gerador)

    response = client.post(
        reverse("pontos:list_create"),
        _payload(latitude=91, longitude=-42),
        format="json",
    )

    assert response.status_code == 400
    assert "latitude" in response.json()


def test_tipo_invalido_recebe_400(gerador):
    client = APIClient()
    client.force_authenticate(gerador)

    response = client.post(
        reverse("pontos:list_create"), _payload(tipo="PRAIA"), format="json"
    )

    assert response.status_code == 400
    assert "tipo" in response.json()
