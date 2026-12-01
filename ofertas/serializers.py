from django.utils import timezone
from rest_framework import serializers

from ofertas.models import Oferta, StatusOferta
from pontos.models import PontoGeracao
from pontos.serializers import PontoSerializer


class OfertaSerializer(serializers.ModelSerializer):
    ponto = PontoSerializer(read_only=True)
    distancia_km = serializers.SerializerMethodField()

    class Meta:
        model = Oferta
        fields = (
            "id",
            "ponto",
            "tipo_residuo",
            "peso_estimado_kg",
            "descricao",
            "disponivel_ate",
            "declaracao_separacao",
            "status",
            "distancia_km",
        )
        read_only_fields = ("id", "ponto", "status", "distancia_km")

    def validate_disponivel_ate(self, value):
        if value <= timezone.now():
            raise serializers.ValidationError(
                "O prazo de retirada deve estar no futuro."
            )
        return value

    def validate(self, attrs):
        declaracao = attrs.get("declaracao_separacao")
        if self.instance is None and declaracao is not True:
            raise serializers.ValidationError(
                {
                    "declaracao_separacao": [
                        "É obrigatório declarar que o resíduo está separado de "
                        "materiais não orgânicos."
                    ]
                }
            )
        if self.instance is not None and "declaracao_separacao" in attrs:
            if declaracao is not True:
                raise serializers.ValidationError(
                    {
                        "declaracao_separacao": [
                            "A oferta só pode existir com a declaração de separação."
                        ]
                    }
                )
        return attrs

    def get_distancia_km(self, obj):
        distancia = getattr(obj, "distancia_m", None)
        if distancia is None:
            return None
        return round(distancia.km, 2)

    def create(self, validated_data):
        request = self.context["request"]
        try:
            ponto = request.user.ponto
        except PontoGeracao.DoesNotExist as exc:
            raise serializers.ValidationError(
                {"detail": "Cadastre um ponto de geração antes de publicar ofertas."}
            ) from exc
        return Oferta.objects.create(ponto=ponto, **validated_data)


class ExpirarResponseSerializer(serializers.Serializer):
    expiradas = serializers.IntegerField()


class OfertaCanceladaSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=StatusOferta.choices)
