from django.urls import path

from ofertas.views import ExpirarOfertasView, OfertaDetailView, OfertaListCreateView

app_name = "ofertas"

urlpatterns = [
    path("ofertas/", OfertaListCreateView.as_view(), name="list_create"),
    path("ofertas/expirar/", ExpirarOfertasView.as_view(), name="expirar"),
    path("ofertas/<int:pk>/", OfertaDetailView.as_view(), name="detail"),
]
