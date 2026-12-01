from django.contrib.gis.geos import Point
from rest_framework import serializers

from pontos.models import PontoGeracao


class PontoSerializer(serializers.ModelSerializer):
    latitude = serializers.FloatField(min_value=-90, max_value=90)
    longitude = serializers.FloatField(min_value=-180, max_value=180)

    class Meta:
        model = PontoGeracao
        fields = ("id", "nome", "tipo", "endereco", "latitude", "longitude")

    def validate(self, attrs):
        request = self.context.get("request")
        if (
            self.instance is None
            and request is not None
            and PontoGeracao.objects.filter(usuario=request.user).exists()
        ):
            raise serializers.ValidationError(
                {"detail": "Você já possui um ponto de geração cadastrado."}
            )
        return attrs

    def to_representation(self, instance):
        return {
            "id": instance.id,
            "nome": instance.nome,
            "tipo": instance.tipo,
            "endereco": instance.endereco,
            "latitude": instance.localizacao.y,
            "longitude": instance.localizacao.x,
        }

    def create(self, validated_data):
        latitude = validated_data.pop("latitude")
        longitude = validated_data.pop("longitude")
        return PontoGeracao.objects.create(
            localizacao=Point(longitude, latitude, srid=4326), **validated_data
        )
