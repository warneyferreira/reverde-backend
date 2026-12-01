from django.contrib import admin

from coletas.models import Coleta, SolicitacaoColeta


class ColetaInline(admin.StackedInline):
    model = Coleta
    extra = 0
    max_num = 1
    readonly_fields = ("confirmada_em",)


@admin.register(SolicitacaoColeta)
class SolicitacaoColetaAdmin(admin.ModelAdmin):
    list_display = ("id", "oferta", "receptor", "data_retirada", "status", "criada_em")
    list_filter = ("status",)
    search_fields = (
        "receptor__nome",
        "receptor__email",
        "oferta__ponto__nome",
    )
    readonly_fields = ("criada_em", "atualizada_em")
    list_select_related = ("oferta", "receptor")
    inlines = (ColetaInline,)


@admin.register(Coleta)
class ColetaAdmin(admin.ModelAdmin):
    list_display = ("id", "solicitacao", "peso_real_kg", "confirmada_em")
    search_fields = (
        "solicitacao__receptor__nome",
        "solicitacao__oferta__ponto__nome",
    )
    readonly_fields = ("confirmada_em",)
    list_select_related = ("solicitacao",)
