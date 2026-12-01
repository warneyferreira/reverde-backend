from datetime import timedelta
from decimal import Decimal

import pytest
from django.contrib.gis.geos import Point
from django.core.management import call_command
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from ofertas.models import Oferta, StatusOferta
from ofertas.services import expirar_ofertas_vencidas
from pontos.models import PontoGeracao

pytestmark = pytest.mark.django_db


def _payload(**overrides):
    payload = {
        "tipo_residuo": "FRUTAS",
        "peso_estimado_kg": 40,
        "descricao": "Mamão e banana maduros",
        "disponivel_ate": (timezone.now() + timedelta(days=1)).isoformat(),
        "declaracao_separacao": True,
    }
    payload.update(overrides)
    return payload


def _criar_oferta(ponto, **overrides):
    defaults = {
        "tipo_residuo": "FRUTAS",
        "peso_estimado_kg": Decimal("40.00"),
        "descricao": "Mamão e banana maduros",
        "disponivel_ate": timezone.now() + timedelta(days=1),
        "declaracao_separacao": True,
        "status": StatusOferta.ABERTA,
    }
    defaults.update(overrides)
    return Oferta.objects.create(ponto=ponto, **defaults)


def _outro_ponto(usuario_factory, latitude=-5.0892, longitude=-42.8019):
    gerador = usuario_factory(
        email=f"outro-{latitude}@example.com", nome="Outro Gerador", perfil="GERADOR"
    )
    return PontoGeracao.objects.create(
        usuario=gerador,
        nome="Outro Ponto",
        tipo="MERCADO",
        endereco="Outro endereço",
        localizacao=Point(longitude, latitude, srid=4326),
    )


def test_gerador_publica_oferta_aberta_com_ponto(gerador, ponto):
    client = APIClient()
    client.force_authenticate(gerador)

    response = client.post(reverse("ofertas:list_create"), _payload(), format="json")

    assert response.status_code == 201
    body = response.json()
    assert body["ponto"]["id"] == ponto.id
    assert body["ponto"]["latitude"] == pytest.approx(-5.0892)
    assert body["ponto"]["longitude"] == pytest.approx(-42.8019)
    assert body["tipo_residuo"] == "FRUTAS"
    assert body["peso_estimado_kg"] == pytest.approx(40.0)
    assert body["status"] == "ABERTA"
    assert body["distancia_km"] is None
    assert Oferta.objects.filter(ponto=ponto).count() == 1


def test_gerador_sem_ponto_nao_publica(gerador):
    client = APIClient()
    client.force_authenticate(gerador)

    response = client.post(reverse("ofertas:list_create"), _payload(), format="json")

    assert response.status_code == 400
    assert response.json() == {
        "detail": "Cadastre um ponto de geração antes de publicar ofertas."
    }


def test_receptor_nao_publica_oferta(receptor, ponto):
    client = APIClient()
    client.force_authenticate(receptor)

    response = client.post(reverse("ofertas:list_create"), _payload(), format="json")

    assert response.status_code == 403


@pytest.mark.parametrize(
    ("overrides", "campo"),
    [
        ({"peso_estimado_kg": 0}, "peso_estimado_kg"),
        ({"peso_estimado_kg": 2000.01}, "peso_estimado_kg"),
        (
            {"disponivel_ate": (timezone.now() - timedelta(minutes=1)).isoformat()},
            "disponivel_ate",
        ),
        ({"declaracao_separacao": False}, "declaracao_separacao"),
    ],
)
def test_validacoes_da_oferta(gerador, ponto, overrides, campo):
    client = APIClient()
    client.force_authenticate(gerador)

    response = client.post(
        reverse("ofertas:list_create"), _payload(**overrides), format="json"
    )

    assert response.status_code == 400
    assert campo in response.json()
    assert Oferta.objects.count() == 0


def test_declaracao_de_separacao_e_obrigatoria(gerador, ponto):
    payload = _payload()
    payload.pop("declaracao_separacao")
    client = APIClient()
    client.force_authenticate(gerador)

    response = client.post(reverse("ofertas:list_create"), payload, format="json")

    assert response.status_code == 400
    assert "declaracao_separacao" in response.json()


def test_lista_padrao_so_ofertas_abertas_e_nao_vencidas(gerador, ponto, receptor):
    aberta = _criar_oferta(ponto)
    _criar_oferta(ponto, status=StatusOferta.RESERVADA)
    _criar_oferta(ponto, status=StatusOferta.CANCELADA)
    _criar_oferta(
        ponto,
        disponivel_ate=timezone.now() - timedelta(hours=1),
    )
    client = APIClient()
    client.force_authenticate(receptor)

    response = client.get(reverse("ofertas:list_create"))

    assert response.status_code == 200
    assert [item["id"] for item in response.json()] == [aberta.id]


def test_lista_filtra_por_tipo(gerador, ponto, receptor):
    _criar_oferta(ponto, tipo_residuo="FRUTAS")
    verduras = _criar_oferta(ponto, tipo_residuo="VERDURAS_LEGUMES")
    client = APIClient()
    client.force_authenticate(receptor)

    response = client.get(reverse("ofertas:list_create"), {"tipo": "VERDURAS_LEGUMES"})

    assert response.status_code == 200
    assert [item["id"] for item in response.json()] == [verduras.id]


def test_lista_rejeita_tipo_invalido(receptor):
    client = APIClient()
    client.force_authenticate(receptor)

    response = client.get(reverse("ofertas:list_create"), {"tipo": "METAL"})

    assert response.status_code == 400
    assert "tipo" in response.json()


def test_busca_por_raio_e_distancia(gerador, ponto, receptor, usuario_factory):
    perto = _criar_oferta(ponto)
    longe = _outro_ponto(usuario_factory, latitude=-5.2, longitude=-42.9)
    _criar_oferta(longe)
    client = APIClient()
    client.force_authenticate(receptor)

    response = client.get(
        reverse("ofertas:list_create"),
        {"lat": -5.0892, "lng": -42.8019, "raio_km": 5},
    )

    assert response.status_code == 200
    assert [item["id"] for item in response.json()] == [perto.id]
    assert response.json()[0]["distancia_km"] == pytest.approx(0.0, abs=0.05)


def test_busca_sem_raio_calcula_distancia_e_ordena(receptor, gerador, ponto, usuario_factory):
    _criar_oferta(ponto)
    mais_longe = _outro_ponto(usuario_factory, latitude=-5.2, longitude=-42.9)
    _criar_oferta(mais_longe)
    client = APIClient()
    client.force_authenticate(receptor)

    response = client.get(
        reverse("ofertas:list_create"), {"lat": -5.0892, "lng": -42.8019}
    )

    assert response.status_code == 200
    distancias = [item["distancia_km"] for item in response.json()]
    assert distancias == sorted(distancias)
    assert all(distancia is not None for distancia in distancias)


def test_busca_rejeita_parametros_geograficos_incompletos(receptor):
    client = APIClient()
    client.force_authenticate(receptor)

    sem_lng = client.get(reverse("ofertas:list_create"), {"lat": -5.0})
    so_raio = client.get(reverse("ofertas:list_create"), {"raio_km": 5})
    raio_invalido = client.get(
        reverse("ofertas:list_create"), {"lat": -5.0, "lng": -42.0, "raio_km": 0}
    )

    assert sem_lng.status_code == 400
    assert so_raio.status_code == 400
    assert raio_invalido.status_code == 400


def test_minhas_retorna_todas_as_ofertas_do_gerador(
    gerador, ponto, receptor, usuario_factory
):
    aberta = _criar_oferta(ponto)
    cancelada = _criar_oferta(ponto, status=StatusOferta.CANCELADA)
    outro_ponto = _outro_ponto(usuario_factory)
    _criar_oferta(outro_ponto)
    client = APIClient()
    client.force_authenticate(gerador)

    response = client.get(reverse("ofertas:list_create"), {"minhas": "true"})

    assert response.status_code == 200
    assert {item["id"] for item in response.json()} == {aberta.id, cancelada.id}

    client.force_authenticate(receptor)
    proibido = client.get(reverse("ofertas:list_create"), {"minhas": "true"})
    assert proibido.status_code == 403


def test_retrieve_visibilidade_por_perfil(gerador, ponto, receptor, usuario_factory):
    cancelada = _criar_oferta(ponto, status=StatusOferta.CANCELADA)
    aberta = _criar_oferta(ponto)
    client = APIClient()
    client.force_authenticate(gerador)

    dono = client.get(reverse("ofertas:detail", args=[cancelada.id]))
    assert dono.status_code == 200

    outro = _outro_ponto(usuario_factory)
    client.force_authenticate(outro.usuario)
    alheia = client.get(reverse("ofertas:detail", args=[cancelada.id]))
    assert alheia.status_code == 404

    client.force_authenticate(receptor)
    assert client.get(reverse("ofertas:detail", args=[aberta.id])).status_code == 200
    assert (
        client.get(reverse("ofertas:detail", args=[cancelada.id])).status_code == 404
    )


def test_patch_so_pelo_dono_e_com_oferta_aberta(gerador, ponto, receptor, usuario_factory):
    oferta = _criar_oferta(ponto)
    client = APIClient()
    client.force_authenticate(gerador)

    atualizada = client.patch(
        reverse("ofertas:detail", args=[oferta.id]),
        {"descricao": "Nova descrição", "peso_estimado_kg": 55},
        format="json",
    )
    assert atualizada.status_code == 200
    assert atualizada.json()["descricao"] == "Nova descrição"
    assert atualizada.json()["peso_estimado_kg"] == pytest.approx(55.0)

    oferta.status = StatusOferta.RESERVADA
    oferta.save(update_fields=["status"])
    bloqueada = client.patch(
        reverse("ofertas:detail", args=[oferta.id]),
        {"descricao": "Outra"},
        format="json",
    )
    assert bloqueada.status_code == 400

    outra = _criar_oferta(ponto)
    client.force_authenticate(receptor)
    sem_permissao = client.patch(
        reverse("ofertas:detail", args=[outra.id]),
        {"descricao": "Invasão"},
        format="json",
    )
    assert sem_permissao.status_code == 403

    client.force_authenticate(usuario_factory(perfil="GERADOR", email="x@example.com"))
    inexistente = client.patch(
        reverse("ofertas:detail", args=[outra.id]),
        {"descricao": "Invasão"},
        format="json",
    )
    assert inexistente.status_code == 404


def test_patch_rejeita_declaracao_falsa(gerador, ponto):
    oferta = _criar_oferta(ponto)
    client = APIClient()
    client.force_authenticate(gerador)

    response = client.patch(
        reverse("ofertas:detail", args=[oferta.id]),
        {"declaracao_separacao": False},
        format="json",
    )

    assert response.status_code == 400
    assert "declaracao_separacao" in response.json()


def test_delete_cancela_oferta(gerador, ponto):
    oferta = _criar_oferta(ponto)
    client = APIClient()
    client.force_authenticate(gerador)

    response = client.delete(reverse("ofertas:detail", args=[oferta.id]))

    assert response.status_code == 204
    oferta.refresh_from_db()
    assert oferta.status == StatusOferta.CANCELADA


def test_delete_exige_status_aberta(gerador, ponto):
    oferta = _criar_oferta(ponto, status=StatusOferta.RESERVADA)
    client = APIClient()
    client.force_authenticate(gerador)

    response = client.delete(reverse("ofertas:detail", args=[oferta.id]))

    assert response.status_code == 400


def test_servico_e_comando_expiram_somente_abertas_vencidas(gerador, ponto):
    vencida = _criar_oferta(
        ponto, disponivel_ate=timezone.now() - timedelta(minutes=5)
    )
    _criar_oferta(ponto)
    reservada_vencida = _criar_oferta(
        ponto,
        disponivel_ate=timezone.now() - timedelta(minutes=5),
        status=StatusOferta.RESERVADA,
    )

    assert expirar_ofertas_vencidas() == 1

    vencida.refresh_from_db()
    reservada_vencida.refresh_from_db()
    assert vencida.status == StatusOferta.EXPIRADA
    assert reservada_vencida.status == StatusOferta.RESERVADA
    call_command("expirar_ofertas")


def test_endpoint_de_expiracao_exige_cron_token(settings, gerador, ponto):
    settings.CRON_TOKEN = "segredo"
    vencida = _criar_oferta(
        ponto, disponivel_ate=timezone.now() - timedelta(minutes=5)
    )
    client = APIClient()

    sem_token = client.post(reverse("ofertas:expirar"))
    token_errado = client.post(reverse("ofertas:expirar"), HTTP_X_CRON_TOKEN="errado")
    correto = client.post(reverse("ofertas:expirar"), HTTP_X_CRON_TOKEN="segredo")

    assert sem_token.status_code == 403
    assert token_errado.status_code == 403
    assert correto.status_code == 200
    assert correto.json() == {"expiradas": 1}
    vencida.refresh_from_db()
    assert vencida.status == StatusOferta.EXPIRADA
