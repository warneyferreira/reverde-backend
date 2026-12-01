from django.utils import timezone

from ofertas.models import Oferta, StatusOferta


def expirar_ofertas_vencidas() -> int:
    """Marca como EXPIRADA toda oferta ABERTA cujo prazo já passou."""
    agora = timezone.now()
    return Oferta.objects.filter(
        status=StatusOferta.ABERTA, disponivel_ate__lte=agora
    ).update(status=StatusOferta.EXPIRADA, atualizado_em=agora)
