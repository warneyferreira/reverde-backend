from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView

from contas.views import EmailTokenObtainPairView, MeView, RegistroView

app_name = "contas"

urlpatterns = [
    path("register/", RegistroView.as_view(), name="register"),
    path("token/", EmailTokenObtainPairView.as_view(), name="token"),
    path("token/refresh/", TokenRefreshView.as_view(), name="token_refresh"),
    path("me/", MeView.as_view(), name="me"),
]
