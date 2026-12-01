from decimal import Decimal

from django.contrib.gis.db import models
from django.core.validators import MaxValueValidator, MinValueValidator

from pontos.models import PontoGeracao


class TipoResiduo(models.TextChoices):
    FRUTAS = "FRUTAS", "Frutas"
    VERDURAS_LEGUMES = "VERDURAS_LEGUMES", "Verduras e legumes"
    CASCAS_FOLHAS = "CASCAS_FOLHAS", "Cascas e folhas"
    PODA = "PODA", "Restos de poda"
    OUTROS = "OUTROS", "Outros orgânicos"


class StatusOferta(models.TextChoices):
    ABERTA = "ABERTA", "Aberta"
    RESERVADA = "RESERVADA", "Reservada"
    CONCLUIDA = "CONCLUIDA", "Concluída"
    EXPIRADA = "EXPIRADA", "Expirada"
    CANCELADA = "CANCELADA", "Cancelada"


class Oferta(models.Model):
    ponto = models.ForeignKey(
        PontoGeracao,
        on_delete=models.CASCADE,
        related_name="ofertas",
        verbose_name="ponto de geração",
    )
    tipo_residuo = models.CharField(
        "tipo de resíduo", max_length=20, choices=TipoResiduo.choices
    )
    peso_estimado_kg = models.DecimalField(
        "peso estimado (kg)",
        max_digits=7,
        decimal_places=2,
        validators=[
            MinValueValidator(Decimal("0.01")),
            MaxValueValidator(Decimal("2000")),
        ],
    )
    descricao = models.TextField("descrição", blank=True, default="")
    disponivel_ate = models.DateTimeField("disponível até")
    declaracao_separacao = models.BooleanField("declaração de separação", default=False)
    status = models.CharField(
        "status", max_length=10, choices=StatusOferta.choices, default=StatusOferta.ABERTA
    )
    criado_em = models.DateTimeField("criada em", auto_now_add=True)
    atualizado_em = models.DateTimeField("atualizada em", auto_now=True)

    class Meta:
        verbose_name = "oferta"
        verbose_name_plural = "ofertas"
        ordering = ["-criado_em"]
        indexes = [
            models.Index(fields=["status", "disponivel_ate"]),
        ]

    def __str__(self):
        return f"{self.get_tipo_residuo_display()} - {self.peso_estimado_kg} kg"
