from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone

from coletas.models import StatusSolicitacao


def _enviar(assunto: str, corpo: str, destinatario: str) -> None:
    if not destinatario:
        return
    send_mail(
        assunto,
        corpo,
        settings.DEFAULT_FROM_EMAIL,
        [destinatario],
        fail_silently=True,
    )


def notificar_nova_solicitacao(solicitacao) -> None:
    gerador = solicitacao.oferta.ponto.usuario
    oferta = solicitacao.oferta
    data = timezone.localtime(solicitacao.data_retirada).strftime("%d/%m/%Y às %H:%M")
    _enviar(
        "ReVerde - Nova solicitação de coleta",
        (
            f"Olá, {gerador.nome}.\n\n"
            f"{solicitacao.receptor.nome} solicitou a coleta da oferta #{oferta.id} "
            f"({oferta.get_tipo_residuo_display()}, {oferta.peso_estimado_kg} kg) "
            f"para {data}.\n"
            f"Observação: {solicitacao.observacao or '—'}\n\n"
            "Acesse o ReVerde para aceitar ou recusar a solicitação."
        ),
        gerador.email,
    )


def notificar_resposta_solicitacao(solicitacao) -> None:
    receptor = solicitacao.receptor
    gerador = solicitacao.oferta.ponto.usuario
    if solicitacao.status == StatusSolicitacao.ACEITA:
        situacao = "aceita"
    elif solicitacao.status == StatusSolicitacao.RECUSADA:
        situacao = "recusada"
    else:
        situacao = "respondida"
    _enviar(
        f"ReVerde - Sua solicitação foi {situacao}",
        (
            f"Olá, {receptor.nome}.\n\n"
            f"A solicitação da oferta #{solicitacao.oferta_id} foi {situacao} "
            f"por {gerador.nome}.\n\n"
            "Acesse o ReVerde para acompanhar suas coletas."
        ),
        receptor.email,
    )
