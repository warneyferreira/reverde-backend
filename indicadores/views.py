import calendar
from datetime import date, datetime, time, timedelta

from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from coletas.models import Coleta
from indicadores.serializers import IndicadoresSerializer


def _mes_corrente():
    hoje = timezone.localdate()
    ultimo_dia = calendar.monthrange(hoje.year, hoje.month)[1]
    return hoje.replace(day=1), hoje.replace(day=ultimo_dia)


def _parse_data(valor, campo, padrao):
    if not valor:
        return padrao
    try:
        return date.fromisoformat(valor)
    except ValueError as exc:
        raise ValidationError(
            {campo: ["Use uma data válida no formato YYYY-MM-DD."]}
        ) from exc


class IndicadoresView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        parameters=[
            OpenApiParameter(
                name="inicio",
                type=str,
                description="Data inicial inclusiva (YYYY-MM-DD). Padrão: início do mês atual.",
            ),
            OpenApiParameter(
                name="fim",
                type=str,
                description="Data final inclusiva (YYYY-MM-DD). Padrão: fim do mês atual.",
            ),
        ],
        responses={200: IndicadoresSerializer},
    )
    def get(self, request):
        inicio_padrao, fim_padrao = _mes_corrente()
        params = request.query_params
        inicio = _parse_data(params.get("inicio"), "inicio", inicio_padrao)
        fim = _parse_data(params.get("fim"), "fim", fim_padrao)
        if inicio > fim:
            raise ValidationError(
                {"detail": "A data inicial não pode ser posterior à data final."}
            )

        tz = timezone.get_current_timezone()
        inicio_dt = timezone.make_aware(datetime.combine(inicio, time.min), tz)
        fim_dt = timezone.make_aware(
            datetime.combine(fim + timedelta(days=1), time.min), tz
        )

        coletas = Coleta.objects.filter(
            confirmada_em__gte=inicio_dt, confirmada_em__lt=fim_dt
        ).select_related("solicitacao__oferta__ponto")

        total_kg = 0
        total_coletas = 0
        por_ponto = {}
        por_semana = {}
        for coleta in coletas.iterator():
            kg = coleta.peso_real_kg
            total_kg += kg
            total_coletas += 1

            dia = timezone.localtime(coleta.confirmada_em).date()
            segunda = dia - timedelta(days=dia.weekday())
            por_semana[segunda] = por_semana.get(segunda, 0) + kg

            ponto = coleta.solicitacao.oferta.ponto
            registro = por_ponto.setdefault(
                ponto.id, {"ponto_id": ponto.id, "nome": ponto.nome, "kg": 0}
            )
            registro["kg"] += kg

        semanas = []
        segunda = inicio - timedelta(days=inicio.weekday())
        ultima_segunda = fim - timedelta(days=fim.weekday())
        while segunda <= ultima_segunda:
            semanas.append(
                {
                    "semana": segunda.isoformat(),
                    "kg": round(float(por_semana.get(segunda, 0)), 2),
                }
            )
            segunda += timedelta(days=7)

        ranking = sorted(
            por_ponto.values(), key=lambda item: (-item["kg"], item["nome"])
        )[:10]
        for item in ranking:
            item["kg"] = round(float(item["kg"]), 2)

        return Response(
            {
                "total_kg": round(float(total_kg), 2),
                "total_coletas": total_coletas,
                "total_pontos": len(por_ponto),
                "kg_por_semana": semanas,
                "ranking_pontos": ranking,
            }
        )
