"""URL configuration for the ReVerde backend."""

from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from config.views import health

admin.site.site_header = "ReVerde - Administração"
admin.site.site_title = "ReVerde"
admin.site.index_title = "Painel administrativo"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/auth/", include("contas.urls")),
    path("api/", include("pontos.urls")),
    path("api/", include("ofertas.urls")),
    path("api/", include("coletas.urls")),
    path("api/", include("indicadores.urls")),
    path("api/health/", health, name="health"),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="docs"),
]
