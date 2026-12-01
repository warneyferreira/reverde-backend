from django.core.management.base import BaseCommand

from ofertas.services import expirar_ofertas_vencidas


class Command(BaseCommand):
    help = "Marca como EXPIRADA as ofertas ABERTA cujo prazo já venceu (RF15)."

    def handle(self, *args, **options):
        total = expirar_ofertas_vencidas()
        self.stdout.write(self.style.SUCCESS(f"{total} oferta(s) expirada(s)."))
