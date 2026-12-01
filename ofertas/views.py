from django.conf import settings
from django.contrib.gis.db.models.functions import Distance
from django.contrib.gis.geos import Point
from django.contrib.gis.measure import D
from django.db.models import Q
from django.utils import timezone
from django.utils.crypto import constant_time_compare
from drf_spectacular.utils import extend_schema
from rest_framework import generics, status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from contas.models import Perfil
from contas.permissions import IsGerador
from ofertas.models import Oferta, StatusOferta, TipoResiduo
from ofertas.serializers import ExpirarResponseSerializer, OfertaSerializer
from ofertas.services import expirar_ofertas_vencidas


def _parse_float_param(params, name):
    raw = params.get(name)
    if raw in (None, ""):
        return None
    try:
        return float(raw)
    except (TypeError, ValueError) as exc:
        raise ValidationError({name: ["Informe um número válido."]}) from exc


class OfertaListCreateView(generics.ListCreateAPIView):
    serializer_class = OfertaSerializer

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsAuthenticated(), IsGerador()]
        return [IsAuthenticated()]

    def get_queryset(self):
        user = self.request.user
        params = self.request.query_params
        queryset = Oferta.objects.select_related("ponto", "ponto__usuario")

        if params.get("minhas", "").lower() in {"1", "true", "yes"}:
            if user.perfil != Perfil.GERADOR:
                raise PermissionDenied("Apenas geradores possuem ofertas.")
            queryset = queryset.filter(ponto__usuario=user)
        else:
            queryset = queryset.filter(
                status=StatusOferta.ABERTA, disponivel_ate__gt=timezone.now()
            )

        tipo = params.get("tipo")
        if tipo:
            if tipo not in TipoResiduo.values:
                raise ValidationError({"tipo": ["Tipo de resíduo inválido."]})
            queryset = queryset.filter(tipo_residuo=tipo)

        latitude = _parse_float_param(params, "lat")
        longitude = _parse_float_param(params, "lng")
        raio_km = _parse_float_param(params, "raio_km")

        if (latitude is None) != (longitude is None):
            raise ValidationError(
                {"detail": "Informe latitude e longitude juntas."}
            )
        if raio_km is not None and latitude is None:
            raise ValidationError(
                {"raio_km": ["Informe lat e lng para filtrar por raio."]}
            )
        if raio_km is not None and raio_km <= 0:
            raise ValidationError({"raio_km": ["O raio deve ser maior que zero."]})

        if latitude is not None:
            if not -90 <= latitude <= 90:
                raise ValidationError({"lat": ["Latitude fora da faixa válida."]})
            if not -180 <= longitude <= 180:
                raise ValidationError({"lng": ["Longitude fora da faixa válida."]})
            referencia = Point(longitude, latitude, srid=4326)
            queryset = queryset.annotate(
                distancia_m=Distance("ponto__localizacao", referencia)
            )
            if raio_km is not None:
                queryset = queryset.filter(distancia_m__lte=D(km=raio_km))
            return queryset.order_by("distancia_m")

        return queryset.order_by("-criado_em")


class OfertaDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = OfertaSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        queryset = Oferta.objects.select_related("ponto", "ponto__usuario")
        if user.perfil == Perfil.ADMIN:
            return queryset
        if user.perfil == Perfil.GERADOR:
            return queryset.filter(ponto__usuario=user)
        return queryset.filter(
            Q(status=StatusOferta.ABERTA, disponivel_ate__gt=timezone.now())
            | Q(solicitacoes__receptor=user)
        ).distinct()

    def _check_owner(self, oferta):
        if oferta.ponto.usuario_id != self.request.user.id:
            raise PermissionDenied("Você só pode alterar as suas próprias ofertas.")

    def perform_update(self, serializer):
        oferta = serializer.instance
        self._check_owner(oferta)
        if oferta.status != StatusOferta.ABERTA:
            raise ValidationError({"detail": "Só é possível editar ofertas ABERTA."})
        if oferta.disponivel_ate <= timezone.now():
            raise ValidationError({"detail": "Oferta expirada."})
        serializer.save()

    def destroy(self, request, *args, **kwargs):
        oferta = self.get_object()
        self._check_owner(oferta)
        if oferta.status != StatusOferta.ABERTA:
            raise ValidationError({"detail": "Só é possível cancelar ofertas ABERTA."})
        oferta.status = StatusOferta.CANCELADA
        oferta.save(update_fields=["status", "atualizado_em"])
        return Response(status=status.HTTP_204_NO_CONTENT)


class ExpirarOfertasView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    @extend_schema(
        request=None,
        responses={200: ExpirarResponseSerializer},
        description="Expira ofertas vencidas. Exige o header X-Cron-Token.",
    )
    def post(self, request):
        token = request.headers.get("X-Cron-Token", "")
        if not settings.CRON_TOKEN or not constant_time_compare(token, settings.CRON_TOKEN):
            raise PermissionDenied("Token inválido.")
        expiradas = expirar_ofertas_vencidas()
        return Response({"expiradas": expiradas})
