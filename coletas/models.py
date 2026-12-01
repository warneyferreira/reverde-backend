from decimal import Decimal

from django.conf import settings
from django.contrib.gis.db import models
from django.core.validators import MinValueValidator

from ofertas.models import Oferta


class StatusSolicitacao(models.TextChoices):
    PENDENTE = "PENDENTE", "Pendente"
    ACEITA = "ACEITA", "Aceita"
    RECUSADA = "RECUSADA", "Recusada"
    CANCELADA = "CANCELADA", "Cancelada"


class SolicitacaoColeta(models.Model):
    oferta = models.ForeignKey(
        Oferta,
        on_delete=models.CASCADE,
        related_name="solicitacoes",
        verbose_name="oferta",
    )
    receptor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="solicitacoes",
        verbose_name="receptor",
    )
    data_retirada = models.DateTimeField("data de retirada")
    observacao = models.TextField("observação", blank=True, default="")
    status = models.CharField(
        "status",
        max_length=10,
        choices=StatusSolicitacao.choices,
        default=StatusSolicitacao.PENDENTE,
    )
    criada_em = models.DateTimeField("criada em", auto_now_add=True)
    atualizada_em = models.DateTimeField("atualizada em", auto_now=True)

    class Meta:
        verbose_name = "solicitação de coleta"
        verbose_name_plural = "solicitações de coleta"
        ordering = ["-criada_em"]
        indexes = [
            models.Index(fields=["status"]),
            models.Index(fields=["oferta", "status"]),
        ]

    def __str__(self):
        return f"Solicitação #{self.pk} - {self.receptor.nome}"


class Coleta(models.Model):
    solicitacao = models.OneToOneField(
        SolicitacaoColeta,
        on_delete=models.CASCADE,
        related_name="coleta",
        verbose_name="solicitação",
    )
    peso_real_kg = models.DecimalField(
        "peso real (kg)",
        max_digits=8,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    confirmada_em = models.DateTimeField("confirmada em", auto_now_add=True)

    class Meta:
        verbose_name = "coleta"
        verbose_name_plural = "coletas"
        ordering = ["-confirmada_em"]

    def __str__(self):
        return f"Coleta #{self.pk} - {self.peso_real_kg} kg"
