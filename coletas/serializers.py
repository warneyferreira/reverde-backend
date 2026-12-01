from django.utils import timezone
from rest_framework import serializers

from coletas.models import Coleta, SolicitacaoColeta, StatusSolicitacao
from ofertas.models import Oferta
from ofertas.serializers import OfertaSerializer


class ReceptorResumoSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    nome = serializers.CharField()


class ColetaSerializer(serializers.ModelSerializer):
    class Meta:
        model = Coleta
        fields = ("id", "peso_real_kg", "confirmada_em")
        read_only_fields = ("id", "confirmada_em")


class ContatoGeradorSerializer(serializers.Serializer):
    nome = serializers.CharField()
    telefone = serializers.CharField()


class SolicitacaoSerializer(serializers.ModelSerializer):
    oferta = OfertaSerializer(read_only=True)
    receptor = ReceptorResumoSerializer(read_only=True)
    contato_gerador = serializers.SerializerMethodField()
    coleta = serializers.SerializerMethodField()

    class Meta:
        model = SolicitacaoColeta
        fields = (
            "id",
            "oferta",
            "receptor",
            "data_retirada",
            "observacao",
            "status",
            "contato_gerador",
            "coleta",
        )
        read_only_fields = fields

    def get_contato_gerador(self, obj) -> dict | None:
        request = self.context.get("request")
        user = getattr(request, "user", None)
        if (
            user is not None
            and user.is_authenticated
            and user.id == obj.receptor_id
            and obj.status == StatusSolicitacao.ACEITA
        ):
            gerador = obj.oferta.ponto.usuario
            return {"nome": gerador.nome, "telefone": gerador.telefone}
        return None

    def get_coleta(self, obj) -> dict | None:
        try:
            coleta = obj.coleta
        except Coleta.DoesNotExist:
            return None
        return ColetaSerializer(coleta).data


class SolicitacaoCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = SolicitacaoColeta
        fields = ("data_retirada", "observacao")

    def validate(self, attrs):
        request = self.context["request"]
        oferta: Oferta = self.context["oferta"]
        data_retirada = attrs["data_retirada"]

        if data_retirada <= timezone.now():
            raise serializers.ValidationError(
                {"data_retirada": ["A data de retirada deve estar no futuro."]}
            )
        if data_retirada > oferta.disponivel_ate:
            raise serializers.ValidationError(
                {
                    "data_retirada": [
                        "A data de retirada não pode ultrapassar o prazo da oferta."
                    ]
                }
            )
        if SolicitacaoColeta.objects.filter(
            oferta=oferta,
            receptor=request.user,
            status__in=(StatusSolicitacao.PENDENTE, StatusSolicitacao.ACEITA),
        ).exists():
            raise serializers.ValidationError(
                {"detail": "Você já possui uma solicitação ativa para esta oferta."}
            )
        return attrs
