from django.urls import path

from coletas.views import (
    AceitarSolicitacaoView,
    ConfirmarColetaView,
    RecusarSolicitacaoView,
    SolicitacaoListView,
    SolicitarColetaView,
)

app_name = "coletas"

urlpatterns = [
    path(
        "ofertas/<int:oferta_id>/solicitacoes/",
        SolicitarColetaView.as_view(),
        name="solicitar",
    ),
    path("solicitacoes/", SolicitacaoListView.as_view(), name="list"),
    path(
        "solicitacoes/<int:pk>/aceitar/",
        AceitarSolicitacaoView.as_view(),
        name="aceitar",
    ),
    path(
        "solicitacoes/<int:pk>/recusar/",
        RecusarSolicitacaoView.as_view(),
        name="recusar",
    ),
    path(
        "solicitacoes/<int:pk>/confirmar/",
        ConfirmarColetaView.as_view(),
        name="confirmar",
    ),
]
