from datetime import timedelta

import pytest
from django.core import mail
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from coletas.models import SolicitacaoColeta, StatusSolicitacao

pytestmark = pytest.mark.django_db


def _solicitar(client, oferta, **overrides):
    payload = {
        "data_retirada": (timezone.now() + timedelta(hours=2)).isoformat(),
        "observacao": "Vou de moto",
    }
    payload.update(overrides)
    return client.post(
        reverse("coletas:solicitar", args=[oferta.id]), payload, format="json"
    )


def test_nova_solicitacao_envia_email_ao_gerador(gerador, oferta, receptor):
    client = APIClient()
    client.force_authenticate(receptor)

    response = _solicitar(client, oferta)

    assert response.status_code == 201
    assert len(mail.outbox) == 1
    email = mail.outbox[0]
    assert email.to == [gerador.email]
    assert "Nova solicitação" in email.subject
    assert receptor.nome in email.body
    assert f"#{oferta.id}" in email.body


def test_aceite_envia_email_ao_receptor_aceito_e_aos_recusados(
    gerador, oferta, receptor, usuario_factory
):
    segundo = usuario_factory(
        email="segundo@example.com", nome="Segundo Receptor", perfil="RECEPTOR"
    )
    client = APIClient()
    client.force_authenticate(receptor)
    primeira = _solicitar(client, oferta).json()
    client.force_authenticate(segundo)
    _solicitar(client, oferta)
    mail.outbox.clear()

    client.force_authenticate(gerador)
    response = client.post(
        reverse("coletas:aceitar", args=[primeira["id"]]), format="json"
    )

    assert response.status_code == 200
    assert len(mail.outbox) == 2
    destinatarios = {email.to[0] for email in mail.outbox}
    assert destinatarios == {receptor.email, segundo.email}
    assuntos = {email.to[0]: email.subject for email in mail.outbox}
    assert "aceita" in assuntos[receptor.email]
    assert "recusada" in assuntos[segundo.email]


def test_recusa_envia_email_ao_receptor(gerador, oferta, receptor):
    client = APIClient()
    client.force_authenticate(receptor)
    solicitacao = _solicitar(client, oferta).json()
    mail.outbox.clear()

    client.force_authenticate(gerador)
    response = client.post(
        reverse("coletas:recusar", args=[solicitacao["id"]]), format="json"
    )

    assert response.status_code == 200
    assert len(mail.outbox) == 1
    assert mail.outbox[0].to == [receptor.email]
    assert "recusada" in mail.outbox[0].subject
    assert gerador.nome in mail.outbox[0].body


def test_email_nao_quebra_fluxo_sem_destinatario(gerador, oferta, receptor):
    gerador.email = ""
    gerador.save(update_fields=["email"])
    client = APIClient()
    client.force_authenticate(receptor)

    response = _solicitar(client, oferta)

    assert response.status_code == 201
    assert mail.outbox == []


def test_resposta_pendente_usa_rotulo_generico(gerador, oferta, receptor):
    from notificacoes.services import notificar_resposta_solicitacao

    solicitacao = SolicitacaoColeta.objects.create(
        oferta=oferta,
        receptor=receptor,
        data_retirada=timezone.now() + timedelta(hours=1),
    )
    mail.outbox.clear()

    notificar_resposta_solicitacao(solicitacao)

    assert solicitacao.status == StatusSolicitacao.PENDENTE
    assert len(mail.outbox) == 1
    assert "respondida" in mail.outbox[0].subject
