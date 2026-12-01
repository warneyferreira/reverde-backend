from datetime import timedelta
from decimal import Decimal

import pytest
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from coletas.models import Coleta, SolicitacaoColeta, StatusSolicitacao
from ofertas.models import StatusOferta

pytestmark = pytest.mark.django_db


def _payload(oferta, **overrides):
    payload = {
        "data_retirada": min(
            timezone.now() + timedelta(hours=2), oferta.disponivel_ate
        ).isoformat(),
        "observacao": "Vou de moto com caixas",
    }
    payload.update(overrides)
    return payload


def _solicitar(client, oferta, **overrides):
    return client.post(
        reverse("coletas:solicitar", args=[oferta.id]),
        _payload(oferta, **overrides),
        format="json",
    )


def _aceitar_direto(oferta, receptor):
    solicitacao = SolicitacaoColeta.objects.create(
        oferta=oferta,
        receptor=receptor,
        data_retirada=timezone.now() + timedelta(hours=1),
    )
    solicitacao.status = StatusSolicitacao.ACEITA
    solicitacao.save(update_fields=["status"])
    oferta.status = StatusOferta.RESERVADA
    oferta.save(update_fields=["status"])
    return solicitacao


def test_receptor_solicita_coleta(receptor, oferta):
    client = APIClient()
    client.force_authenticate(receptor)

    response = _solicitar(client, oferta)

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "PENDENTE"
    assert body["receptor"] == {"id": receptor.id, "nome": receptor.nome}
    assert body["oferta"]["id"] == oferta.id
    assert body["contato_gerador"] is None
    assert body["coleta"] is None
    assert SolicitacaoColeta.objects.filter(oferta=oferta, receptor=receptor).exists()


def test_gerador_nao_solicita_coleta(gerador, oferta):
    client = APIClient()
    client.force_authenticate(gerador)

    response = _solicitar(client, oferta)

    assert response.status_code == 403


def test_anonimo_nao_solicita_coleta(oferta):
    response = APIClient().post(
        reverse("coletas:solicitar", args=[oferta.id]), {}, format="json"
    )

    assert response.status_code == 401


def test_data_de_retirada_precisa_ser_futura_e_dentro_do_prazo(receptor, oferta):
    client = APIClient()
    client.force_authenticate(receptor)

    passado = _solicitar(
        client,
        oferta,
        data_retirada=(timezone.now() - timedelta(hours=1)).isoformat(),
    )
    depois_do_prazo = _solicitar(
        client,
        oferta,
        data_retirada=(oferta.disponivel_ate + timedelta(hours=1)).isoformat(),
    )

    assert passado.status_code == 400
    assert "data_retirada" in passado.json()
    assert depois_do_prazo.status_code == 400
    assert "data_retirada" in depois_do_prazo.json()


def test_nao_solicita_oferta_indisponivel(receptor, oferta):
    oferta.status = StatusOferta.RESERVADA
    oferta.save(update_fields=["status"])
    client = APIClient()
    client.force_authenticate(receptor)

    response = _solicitar(client, oferta)

    assert response.status_code == 400
    assert response.json() == {
        "detail": "Esta oferta não está mais disponível para coleta."
    }


def test_nao_duplica_solicitacao_ativa(receptor, oferta):
    client = APIClient()
    client.force_authenticate(receptor)

    primeiro = _solicitar(client, oferta)
    segundo = _solicitar(client, oferta)

    assert primeiro.status_code == 201
    assert segundo.status_code == 400
    assert "detail" in segundo.json()


def test_lista_solicitacoes_por_perfil(receptor, gerador, oferta, usuario_factory):
    cliente_receptor = APIClient()
    cliente_receptor.force_authenticate(receptor)
    primeira = _solicitar(cliente_receptor, oferta)

    outro_receptor = usuario_factory(
        email="outro-receptor@example.com", nome="Outro Receptor", perfil="RECEPTOR"
    )
    cliente_outro = APIClient()
    cliente_outro.force_authenticate(outro_receptor)
    outra = _solicitar(cliente_outro, oferta)
    assert outra.status_code == 201

    cliente_gerador = APIClient()
    cliente_gerador.force_authenticate(gerador)
    do_gerador = cliente_gerador.get(reverse("coletas:list"))
    do_receptor = cliente_receptor.get(reverse("coletas:list"))
    do_outro = cliente_outro.get(reverse("coletas:list"))

    assert {item["id"] for item in do_gerador.json()} == {
        primeira.json()["id"],
        outra.json()["id"],
    }
    assert [item["id"] for item in do_receptor.json()] == [primeira.json()["id"]]
    assert [item["id"] for item in do_outro.json()] == [outra.json()["id"]]


def test_lista_filtra_por_status_e_rejeita_invalido(receptor, oferta):
    pendente = SolicitacaoColeta.objects.create(
        oferta=oferta,
        receptor=receptor,
        data_retirada=timezone.now() + timedelta(hours=1),
    )
    aceita = SolicitacaoColeta.objects.create(
        oferta=oferta,
        receptor=receptor,
        data_retirada=timezone.now() + timedelta(hours=2),
        status=StatusSolicitacao.ACEITA,
    )
    client = APIClient()
    client.force_authenticate(receptor)

    response = client.get(reverse("coletas:list"), {"status": "ACEITA"})
    invalido = client.get(reverse("coletas:list"), {"status": "FINALIZADA"})

    assert response.status_code == 200
    assert [item["id"] for item in response.json()] == [aceita.id]
    assert pendente.status == StatusSolicitacao.PENDENTE
    assert invalido.status_code == 400
    assert "status" in invalido.json()


def test_aceitar_recusa_as_demais_e_reserva_a_oferta(
    gerador, oferta, receptor, usuario_factory
):
    outro_receptor = usuario_factory(
        email="segundo@example.com", nome="Segundo Receptor", perfil="RECEPTOR"
    )
    cliente = APIClient()
    cliente.force_authenticate(receptor)
    primeira = _solicitar(cliente, oferta)
    cliente.force_authenticate(outro_receptor)
    segunda = _solicitar(cliente, oferta)

    cliente.force_authenticate(gerador)
    response = cliente.post(
        reverse("coletas:aceitar", args=[primeira.json()["id"]]), format="json"
    )

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ACEITA"
    assert body["oferta"]["status"] == "RESERVADA"
    assert body["contato_gerador"] is None

    oferta.refresh_from_db()
    assert oferta.status == StatusOferta.RESERVADA
    segunda_obj = SolicitacaoColeta.objects.get(pk=segunda.json()["id"])
    assert segunda_obj.status == StatusSolicitacao.RECUSADA

    cliente.force_authenticate(receptor)
    contato = cliente.get(reverse("coletas:list")).json()[0]["contato_gerador"]
    assert contato == {"nome": gerador.nome, "telefone": gerador.telefone}

    cliente.force_authenticate(outro_receptor)
    recusada = cliente.get(reverse("coletas:list")).json()[0]
    assert recusada["contato_gerador"] is None


def test_aceitar_exige_dono_e_status_pendente(gerador, oferta, receptor, usuario_factory):
    cliente = APIClient()
    cliente.force_authenticate(receptor)
    solicitacao = _solicitar(cliente, oferta).json()

    outro_gerador = usuario_factory(
        email="outro-gerador@example.com", nome="Outro Gerador", perfil="GERADOR"
    )
    cliente.force_authenticate(outro_gerador)
    alheio = cliente.post(
        reverse("coletas:aceitar", args=[solicitacao["id"]]), format="json"
    )
    assert alheio.status_code == 403

    cliente.force_authenticate(gerador)
    primeiro = cliente.post(
        reverse("coletas:aceitar", args=[solicitacao["id"]]), format="json"
    )
    segundo = cliente.post(
        reverse("coletas:aceitar", args=[solicitacao["id"]]), format="json"
    )
    assert primeiro.status_code == 200
    assert segundo.status_code == 400

    cliente.force_authenticate(receptor)
    pela_receptora = cliente.post(
        reverse("coletas:aceitar", args=[solicitacao["id"]]), format="json"
    )
    assert pela_receptora.status_code == 403


def test_recusar_solicitacao(gerador, oferta, receptor):
    cliente = APIClient()
    cliente.force_authenticate(receptor)
    solicitacao = _solicitar(cliente, oferta).json()

    cliente.force_authenticate(gerador)
    response = cliente.post(
        reverse("coletas:recusar", args=[solicitacao["id"]]), format="json"
    )
    repetida = cliente.post(
        reverse("coletas:recusar", args=[solicitacao["id"]]), format="json"
    )

    assert response.status_code == 200
    assert response.json()["status"] == "RECUSADA"
    assert repetida.status_code == 400
    oferta.refresh_from_db()
    assert oferta.status == StatusOferta.ABERTA


def test_recusar_exige_dono(gerador, oferta, receptor, usuario_factory):
    cliente = APIClient()
    cliente.force_authenticate(receptor)
    solicitacao = _solicitar(cliente, oferta).json()
    outro_gerador = usuario_factory(
        email="outro-gerador@example.com", nome="Outro Gerador", perfil="GERADOR"
    )
    cliente.force_authenticate(outro_gerador)

    response = cliente.post(
        reverse("coletas:recusar", args=[solicitacao["id"]]), format="json"
    )

    assert response.status_code == 403


def test_confirmar_coleta_pelo_gerador_cria_coleta_e_conclui_oferta(
    gerador, oferta, receptor
):
    solicitacao = _aceitar_direto(oferta, receptor)
    cliente = APIClient()
    cliente.force_authenticate(gerador)

    response = cliente.post(
        reverse("coletas:confirmar", args=[solicitacao.id]),
        {"peso_real_kg": 37.5},
        format="json",
    )

    assert response.status_code == 201
    body = response.json()
    assert body["peso_real_kg"] == pytest.approx(37.5)
    assert body["confirmada_em"]
    oferta.refresh_from_db()
    assert oferta.status == StatusOferta.CONCLUIDA
    coleta = Coleta.objects.get(solicitacao=solicitacao)
    assert coleta.peso_real_kg == Decimal("37.50")

    cliente.force_authenticate(receptor)
    listagem = cliente.get(reverse("coletas:list")).json()
    assert listagem[0]["status"] == "ACEITA"
    assert listagem[0]["coleta"]["peso_real_kg"] == pytest.approx(37.5)


def test_confirmar_coleta_pelo_receptor(gerador, oferta, receptor):
    solicitacao = _aceitar_direto(oferta, receptor)
    cliente = APIClient()
    cliente.force_authenticate(receptor)

    response = cliente.post(
        reverse("coletas:confirmar", args=[solicitacao.id]),
        {"peso_real_kg": 21},
        format="json",
    )

    assert response.status_code == 201
    assert Coleta.objects.filter(solicitacao=solicitacao).exists()


def test_confirmar_exige_solicitacao_aceita(gerador, oferta, receptor):
    solicitacao = SolicitacaoColeta.objects.create(
        oferta=oferta,
        receptor=receptor,
        data_retirada=timezone.now() + timedelta(hours=1),
    )
    cliente = APIClient()
    cliente.force_authenticate(gerador)

    response = cliente.post(
        reverse("coletas:confirmar", args=[solicitacao.id]),
        {"peso_real_kg": 10},
        format="json",
    )

    assert response.status_code == 400
    assert response.json() == {
        "detail": "Somente solicitações ACEITAS podem ser confirmadas."
    }


def test_confirmar_nao_pode_ser_repetida_e_exige_participante(
    gerador, oferta, receptor, usuario_factory
):
    solicitacao = _aceitar_direto(oferta, receptor)
    cliente = APIClient()
    cliente.force_authenticate(gerador)
    primeira = cliente.post(
        reverse("coletas:confirmar", args=[solicitacao.id]),
        {"peso_real_kg": 30},
        format="json",
    )
    segunda = cliente.post(
        reverse("coletas:confirmar", args=[solicitacao.id]),
        {"peso_real_kg": 30},
        format="json",
    )
    intruso = usuario_factory(
        email="intruso@example.com", nome="Intruso", perfil="RECEPTOR"
    )
    cliente.force_authenticate(intruso)
    terceira = cliente.post(
        reverse("coletas:confirmar", args=[solicitacao.id]),
        {"peso_real_kg": 30},
        format="json",
    )

    assert primeira.status_code == 201
    assert segunda.status_code == 400
    assert terceira.status_code == 403


def test_confirmar_rejeita_peso_invalido(gerador, oferta, receptor):
    solicitacao = _aceitar_direto(oferta, receptor)
    cliente = APIClient()
    cliente.force_authenticate(gerador)

    response = cliente.post(
        reverse("coletas:confirmar", args=[solicitacao.id]),
        {"peso_real_kg": 0},
        format="json",
    )

    assert response.status_code == 400
    assert "peso_real_kg" in response.json()


def test_receptor_ve_oferta_em_que_tem_solicitacao(gerador, oferta, receptor):
    solicitacao = _aceitar_direto(oferta, receptor)
    assert solicitacao.status == StatusSolicitacao.ACEITA
    cliente = APIClient()
    cliente.force_authenticate(receptor)

    response = cliente.get(reverse("ofertas:detail", args=[oferta.id]))

    assert response.status_code == 200
    assert response.json()["status"] == "RESERVADA"
