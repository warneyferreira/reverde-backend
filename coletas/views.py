from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import generics, status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from coletas.models import Coleta, SolicitacaoColeta, StatusSolicitacao
from coletas.serializers import (
    ColetaSerializer,
    SolicitacaoCreateSerializer,
    SolicitacaoSerializer,
)
from contas.models import Perfil
from contas.permissions import IsReceptor
from notificacoes.services import (
    notificar_nova_solicitacao,
    notificar_resposta_solicitacao,
)
from ofertas.models import Oferta, StatusOferta


class SolicitarColetaView(APIView):
    permission_classes = [IsAuthenticated, IsReceptor]

    @extend_schema(
        request=SolicitacaoCreateSerializer,
        responses={201: SolicitacaoSerializer},
    )
    def post(self, request, oferta_id):
        with transaction.atomic():
            oferta = get_object_or_404(
                Oferta.objects.select_for_update().select_related(
                    "ponto", "ponto__usuario"
                ),
                pk=oferta_id,
            )
            if (
                oferta.status != StatusOferta.ABERTA
                or oferta.disponivel_ate <= timezone.now()
            ):
                raise ValidationError(
                    {"detail": "Esta oferta não está mais disponível para coleta."}
                )
            serializer = SolicitacaoCreateSerializer(
                data=request.data,
                context={"request": request, "oferta": oferta},
            )
            serializer.is_valid(raise_exception=True)
            solicitacao = SolicitacaoColeta.objects.create(
                oferta=oferta,
                receptor=request.user,
                **serializer.validated_data,
            )

        notificar_nova_solicitacao(solicitacao)

        return Response(
            SolicitacaoSerializer(solicitacao, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )


class SolicitacaoListView(generics.ListAPIView):
    serializer_class = SolicitacaoSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        queryset = SolicitacaoColeta.objects.select_related(
            "oferta",
            "oferta__ponto",
            "oferta__ponto__usuario",
            "receptor",
            "coleta",
        )
        if user.perfil == Perfil.GERADOR:
            queryset = queryset.filter(oferta__ponto__usuario=user)
        elif user.perfil == Perfil.RECEPTOR:
            queryset = queryset.filter(receptor=user)

        status_param = self.request.query_params.get("status")
        if status_param:
            if status_param not in StatusSolicitacao.values:
                raise ValidationError({"status": ["Status de solicitação inválido."]})
            queryset = queryset.filter(status=status_param)
        return queryset.order_by("-criada_em")


class _SolicitacaoGeradorView(APIView):
    permission_classes = [IsAuthenticated]

    def get_solicitacao(self, pk, lock=True):
        queryset = SolicitacaoColeta.objects.select_related(
            "oferta", "oferta__ponto", "oferta__ponto__usuario", "receptor"
        )
        if lock:
            queryset = queryset.select_for_update()
        return get_object_or_404(queryset, pk=pk)

    def check_owner(self, request, solicitacao):
        if solicitacao.oferta.ponto.usuario_id != request.user.id:
            raise PermissionDenied(
                "Apenas o gerador dono da oferta pode responder à solicitação."
            )


class AceitarSolicitacaoView(_SolicitacaoGeradorView):
    @extend_schema(request=None, responses={200: SolicitacaoSerializer})
    def post(self, request, pk):
        recusadas = []
        with transaction.atomic():
            solicitacao = self.get_solicitacao(pk)
            self.check_owner(request, solicitacao)
            if solicitacao.status != StatusSolicitacao.PENDENTE:
                raise ValidationError(
                    {"detail": "Somente solicitações PENDENTES podem ser aceitas."}
                )
            oferta = Oferta.objects.select_for_update().get(pk=solicitacao.oferta_id)
            if oferta.status != StatusOferta.ABERTA:
                raise ValidationError({"detail": "A oferta não está mais ABERTA."})
            if oferta.disponivel_ate <= timezone.now():
                raise ValidationError({"detail": "Oferta expirada."})

            agora = timezone.now()
            recusadas = list(
                SolicitacaoColeta.objects.select_for_update()
                .filter(oferta=oferta, status=StatusSolicitacao.PENDENTE)
                .exclude(pk=solicitacao.pk)
                .select_related("oferta__ponto__usuario", "receptor")
            )
            if recusadas:
                SolicitacaoColeta.objects.filter(
                    pk__in=[item.pk for item in recusadas]
                ).update(status=StatusSolicitacao.RECUSADA, atualizada_em=agora)
            for recusada in recusadas:
                recusada.status = StatusSolicitacao.RECUSADA
            solicitacao.status = StatusSolicitacao.ACEITA
            solicitacao.save(update_fields=["status", "atualizada_em"])
            oferta.status = StatusOferta.RESERVADA
            oferta.save(update_fields=["status", "atualizado_em"])
            solicitacao.oferta = oferta

        notificar_resposta_solicitacao(solicitacao)
        for recusada in recusadas:
            notificar_resposta_solicitacao(recusada)

        return Response(
            SolicitacaoSerializer(solicitacao, context={"request": request}).data
        )


class RecusarSolicitacaoView(_SolicitacaoGeradorView):
    @extend_schema(request=None, responses={200: SolicitacaoSerializer})
    def post(self, request, pk):
        with transaction.atomic():
            solicitacao = self.get_solicitacao(pk)
            self.check_owner(request, solicitacao)
            if solicitacao.status != StatusSolicitacao.PENDENTE:
                raise ValidationError(
                    {"detail": "Somente solicitações PENDENTES podem ser recusadas."}
                )
            solicitacao.status = StatusSolicitacao.RECUSADA
            solicitacao.save(update_fields=["status", "atualizada_em"])

        notificar_resposta_solicitacao(solicitacao)

        return Response(
            SolicitacaoSerializer(solicitacao, context={"request": request}).data
        )


class ConfirmarColetaView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=ColetaSerializer, responses={201: ColetaSerializer})
    def post(self, request, pk):
        with transaction.atomic():
            solicitacao = get_object_or_404(
                SolicitacaoColeta.objects.select_for_update().select_related(
                    "oferta", "oferta__ponto"
                ),
                pk=pk,
            )
            usuario = request.user
            if usuario.id not in (
                solicitacao.receptor_id,
                solicitacao.oferta.ponto.usuario_id,
            ):
                raise PermissionDenied(
                    "Apenas o gerador da oferta ou o receptor da solicitação "
                    "podem confirmar a coleta."
                )
            if solicitacao.status != StatusSolicitacao.ACEITA:
                raise ValidationError(
                    {"detail": "Somente solicitações ACEITAS podem ser confirmadas."}
                )
            if Coleta.objects.filter(solicitacao=solicitacao).exists():
                raise ValidationError({"detail": "Esta coleta já foi confirmada."})

            serializer = ColetaSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            coleta = serializer.save(solicitacao=solicitacao)

            oferta = Oferta.objects.select_for_update().get(pk=solicitacao.oferta_id)
            oferta.status = StatusOferta.CONCLUIDA
            oferta.save(update_fields=["status", "atualizado_em"])

        return Response(ColetaSerializer(coleta).data, status=status.HTTP_201_CREATED)
