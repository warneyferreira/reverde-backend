from django.urls import path

from pontos.views import PontoListCreateView

app_name = "pontos"

urlpatterns = [
    path("pontos/", PontoListCreateView.as_view(), name="list_create"),
]
