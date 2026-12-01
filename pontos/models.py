from django.conf import settings
from django.contrib.gis.db import models


class TipoPonto(models.TextChoices):
    FEIRA = "FEIRA", "Feira"
    MERCADO = "MERCADO", "Mercado"
    CEASA = "CEASA", "Ceasa"
    OUTRO = "OUTRO", "Outro"


class PontoGeracao(models.Model):
    usuario = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="ponto",
        verbose_name="gerador",
    )
    nome = models.CharField("nome", max_length=150)
    tipo = models.CharField("tipo", max_length=10, choices=TipoPonto.choices)
    endereco = models.CharField("endereço", max_length=255)
    localizacao = models.PointField("localização", srid=4326)
    criado_em = models.DateTimeField("criado em", auto_now_add=True)

    class Meta:
        verbose_name = "ponto de geração"
        verbose_name_plural = "pontos de geração"
        ordering = ["nome"]

    def __str__(self):
        return f"{self.nome} ({self.get_tipo_display()})"
