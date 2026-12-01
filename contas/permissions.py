from rest_framework.permissions import BasePermission

from contas.models import Perfil


class IsGerador(BasePermission):
    message = "Apenas geradores podem executar esta ação."

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.perfil == Perfil.GERADOR
        )


class IsReceptor(BasePermission):
    message = "Apenas receptores podem executar esta ação."

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.perfil == Perfil.RECEPTOR
        )
