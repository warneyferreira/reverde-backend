from rest_framework import serializers


class KgPorSemanaSerializer(serializers.Serializer):
    semana = serializers.DateField()
    kg = serializers.FloatField()


class RankingPontoSerializer(serializers.Serializer):
    ponto_id = serializers.IntegerField()
    nome = serializers.CharField()
    kg = serializers.FloatField()


class IndicadoresSerializer(serializers.Serializer):
    total_kg = serializers.FloatField()
    total_coletas = serializers.IntegerField()
    total_pontos = serializers.IntegerField()
    kg_por_semana = KgPorSemanaSerializer(many=True)
    ranking_pontos = RankingPontoSerializer(many=True)
