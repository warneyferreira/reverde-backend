from django.contrib import admin
from django.contrib.gis.admin import GISModelAdmin

from pontos.models import PontoGeracao


@admin.register(PontoGeracao)
class PontoGeracaoAdmin(GISModelAdmin):
    list_display = ("nome", "tipo", "usuario", "endereco", "criado_em")
    list_filter = ("tipo",)
    search_fields = ("nome", "endereco", "usuario__email", "usuario__nome")
    readonly_fields = ("criado_em",)
    list_select_related = ("usuario",)
