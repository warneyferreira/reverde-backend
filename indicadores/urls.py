from django.urls import path

from indicadores.views import IndicadoresView

app_name = "indicadores"

urlpatterns = [
    path("indicadores/", IndicadoresView.as_view(), name="list"),
]
