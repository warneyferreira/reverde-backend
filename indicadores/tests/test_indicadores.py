import calendar
from datetime import date, datetime, time, timedelta
from decimal import Decimal

import pytest
from django.contrib.gis.geos import Point
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from coletas.models import Coleta, SolicitacaoColeta, StatusSolicitacao
from ofertas.models import Oferta, StatusOferta
from pontos.models import PontoGeracao

pytestmark = pytest.mark.django_db


def _consciente(ano, mes, dia, hora=12, minuto=0):
    return timezone.make_aware(
        datetime.combine(date(ano, mes, dia), time(hora, minuto)),
        timezone.get_current_timezone(),
    )


def _criar_ponto(usuario_factory, email, nome):
    gerador = usuario_factory(email=email, nome=nome, perfil="GERADOR")
    return PontoGeracao.objects.create(
        usuario=gerador,
        nome=nome,
        tipo="FEIRA",
        endereco="Teresina",
        localizacao=Point(-42.8019, -5.0892, srid=4326),
    )


def _criar_coleta(ponto, receptor, peso, quando):
    oferta = Oferta.objects.create(
        ponto=ponto,
        tipo_residuo="FRUTAS",
        peso_estimado_kg=Decimal("100.00"),
        descricao="Sobras",
        disponivel_ate=quando + timedelta(days=1),
        declaracao_separacao=True,
        status=StatusOferta.CONCLUIDA,
    )
    solicitacao = SolicitacaoColeta.objects.create(
        oferta=oferta,
        receptor=receptor,
        data_retirada=quando,
        status=StatusSolicitacao.ACEITA,
    )
    coleta = Coleta.objects.create(
        solicitacao=solicitacao, peso_real_kg=Decimal(str(peso))
    )
    Coleta.objects.filter(pk=coleta.pk).update(confirmada_em=quando)
    coleta.refresh_from_db()
    return coleta


def test_painel_sem_parametros_usa_mes_corrente(gerador, ponto, receptor):
    agora = timezone.now()
    _criar_coleta(ponto, receptor, "10.50", agora)
    _criar_coleta(ponto, receptor, "5.25", agora)
    _criar_coleta(ponto, receptor, "100", agora - timedelta(days=40))
    client = APIClient()
    client.force_authenticate(receptor)

    response = client.get(reverse("indicadores:list"))

    assert response.status_code == 200
    body = response.json()
    assert body["total_kg"] == pytest.approx(15.75)
    assert body["total_coletas"] == 2
    assert body["total_pontos"] == 1
    assert sum(item["kg"] for item in body["kg_por_semana"]) == pytest.approx(15.75)

    semanas = [date.fromisoformat(item["semana"]) for item in body["kg_por_semana"]]
    hoje = timezone.localdate()
    ultimo_dia = date(
        hoje.year, hoje.month, calendar.monthrange(hoje.year, hoje.month)[1]
    )
    assert semanas == sorted(semanas)
    assert all(dia.weekday() == 0 for dia in semanas)
    assert semanas[0] <= hoje.replace(day=1)
    assert semanas[-1] <= ultimo_dia


def test_periodo_inclusivo_e_apenas_coletas_confirmadas(receptor, ponto):
    inicio = date(2026, 11, 2)
    antes = _consciente(2026, 11, 2, 0, 0)
    ultimo_instante = _consciente(2026, 11, 8, 23, 59)
    depois = _consciente(2026, 11, 9, 0, 0)
    _criar_coleta(ponto, receptor, "1.25", antes)
    _criar_coleta(ponto, receptor, "2.75", ultimo_instante)
    _criar_coleta(ponto, receptor, "80", depois)
    client = APIClient()
    client.force_authenticate(receptor)

    response = client.get(
        reverse("indicadores:list"),
        {"inicio": "2026-11-02", "fim": "2026-11-08"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["total_kg"] == pytest.approx(4.0)
    assert body["total_coletas"] == 2
    assert body["kg_por_semana"] == [{"semana": inicio.isoformat(), "kg": 4.0}]


def test_semanas_sem_coleta_entram_com_zero(receptor, ponto):
    _criar_coleta(ponto, receptor, "7", _consciente(2026, 10, 12, 10, 0))
    client = APIClient()
    client.force_authenticate(receptor)

    response = client.get(
        reverse("indicadores:list"),
        {"inicio": "2026-10-05", "fim": "2026-10-25"},
    )

    assert response.status_code == 200
    assert response.json()["kg_por_semana"] == [
        {"semana": "2026-10-05", "kg": 0.0},
        {"semana": "2026-10-12", "kg": 7.0},
        {"semana": "2026-10-19", "kg": 0.0},
    ]


def test_ranking_agrega_por_ponto_e_ordena(receptor, ponto, usuario_factory):
    segundo = _criar_ponto(usuario_factory, "p2@example.com", "Segundo Ponto")
    _criar_coleta(ponto, receptor, "5", _consciente(2026, 10, 6, 9, 0))
    _criar_coleta(ponto, receptor, "7", _consciente(2026, 10, 7, 9, 0))
    _criar_coleta(segundo, receptor, "10", _consciente(2026, 10, 8, 9, 0))
    client = APIClient()
    client.force_authenticate(receptor)

    response = client.get(
        reverse("indicadores:list"),
        {"inicio": "2026-10-01", "fim": "2026-10-31"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["total_pontos"] == 2
    assert body["ranking_pontos"] == [
        {"ponto_id": ponto.id, "nome": ponto.nome, "kg": 12.0},
        {"ponto_id": segundo.id, "nome": "Segundo Ponto", "kg": 10.0},
    ]


def test_ranking_limita_a_dez_pontos(receptor, usuario_factory):
    for indice in range(1, 12):
        ponto = _criar_ponto(
            usuario_factory,
            f"ranking-{indice}@example.com",
            f"Ponto {indice:02d}",
        )
        _criar_coleta(
            ponto,
            receptor,
            str(indice),
            _consciente(2026, 10, 5 + indice, 9, 0),
        )
    client = APIClient()
    client.force_authenticate(receptor)

    response = client.get(
        reverse("indicadores:list"),
        {"inicio": "2026-10-01", "fim": "2026-10-31"},
    )

    assert response.status_code == 200
    ranking = response.json()["ranking_pontos"]
    assert len(ranking) == 10
    assert ranking[0]["kg"] == pytest.approx(11.0)
    assert ranking[-1]["kg"] == pytest.approx(2.0)


def test_solicitacoes_sem_coleta_nao_entram_nos_indicadores(receptor, ponto):
    oferta = Oferta.objects.create(
        ponto=ponto,
        tipo_residuo="FRUTAS",
        peso_estimado_kg=Decimal("50"),
        descricao="",
        disponivel_ate=timezone.now() + timedelta(days=2),
        declaracao_separacao=True,
    )
    SolicitacaoColeta.objects.create(
        oferta=oferta,
        receptor=receptor,
        data_retirada=timezone.now() + timedelta(days=1),
        status=StatusSolicitacao.ACEITA,
    )
    client = APIClient()
    client.force_authenticate(receptor)

    response = client.get(reverse("indicadores:list"))

    assert response.status_code == 200
    body = response.json()
    assert body["total_kg"] == 0.0
    assert body["total_coletas"] == 0
    assert body["total_pontos"] == 0
    assert body["ranking_pontos"] == []
    assert body["kg_por_semana"]
    assert all(item["kg"] == 0 for item in body["kg_por_semana"])


def test_datas_invalidas_recebem_400(receptor):
    client = APIClient()
    client.force_authenticate(receptor)

    formato = client.get(reverse("indicadores:list"), {"inicio": "01/11/2026"})
    invertido = client.get(
        reverse("indicadores:list"), {"inicio": "2026-11-10", "fim": "2026-11-01"}
    )

    assert formato.status_code == 400
    assert "inicio" in formato.json()
    assert invertido.status_code == 400
    assert invertido.json()["detail"] == (
        "A data inicial não pode ser posterior à data final."
    )


def test_painel_exige_autenticacao():
    response = APIClient().get(reverse("indicadores:list"))

    assert response.status_code == 401
