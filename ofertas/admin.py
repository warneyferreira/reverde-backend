from django.contrib import admin

from ofertas.models import Oferta


@admin.register(Oferta)
class OfertaAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "ponto",
        "tipo_residuo",
        "peso_estimado_kg",
        "status",
        "disponivel_ate",
        "criado_em",
    )
    list_filter = ("status", "tipo_residuo")
    search_fields = ("ponto__nome", "descricao", "ponto__usuario__email")
    readonly_fields = ("criado_em", "atualizado_em")
    date_hierarchy = "disponivel_ate"
    list_select_related = ("ponto",)
