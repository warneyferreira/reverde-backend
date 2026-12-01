from rest_framework import generics
from rest_framework.permissions import IsAuthenticated

from contas.permissions import IsGerador
from pontos.models import PontoGeracao
from pontos.serializers import PontoSerializer


class PontoListCreateView(generics.ListCreateAPIView):
    serializer_class = PontoSerializer
    permission_classes = [IsAuthenticated, IsGerador]

    def get_queryset(self):
        return PontoGeracao.objects.filter(usuario=self.request.user)

    def perform_create(self, serializer):
        serializer.save(usuario=self.request.user)
