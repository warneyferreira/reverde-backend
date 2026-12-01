import pytest
from django.contrib.auth import get_user_model
from django.contrib.gis.geos import Point

from pontos.models import PontoGeracao


@pytest.fixture(autouse=True)
def email_locmem(settings):
    from django.core import mail

    settings.EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
    mail.outbox.clear()
    yield
    mail.outbox.clear()


@pytest.fixture
def usuario_factory(db):
    def make(**kwargs):
        perfil = kwargs.pop("perfil", "RECEPTOR")
        password = kwargs.pop("password", "senha-forte-123")
        email = kwargs.pop("email", "usuario@example.com")
        defaults = {
            "nome": "Usuário Teste",
            "telefone": "86999990000",
            "perfil": perfil,
        }
        defaults.update(kwargs)
        return get_user_model().objects.create_user(
            email=email, password=password, **defaults
        )

    return make


@pytest.fixture
def gerador(usuario_factory):
    return usuario_factory(
        email="gerador@example.com", nome="Gerador Teste", perfil="GERADOR"
    )


@pytest.fixture
def receptor(usuario_factory):
    return usuario_factory(
        email="receptor@example.com", nome="Receptor Teste", perfil="RECEPTOR"
    )


@pytest.fixture
def ponto(gerador):
    return PontoGeracao.objects.create(
        usuario=gerador,
        nome="Feira do Bairro",
        tipo="FEIRA",
        endereco="Rua das Flores, 123",
        localizacao=Point(-42.8019, -5.0892, srid=4326),
    )


@pytest.fixture
def oferta(ponto):
    from datetime import timedelta
    from decimal import Decimal

    from django.utils import timezone

    from ofertas.models import Oferta

    return Oferta.objects.create(
        ponto=ponto,
        tipo_residuo="FRUTAS",
        peso_estimado_kg=Decimal("40.00"),
        descricao="Mamão e banana maduros",
        disponivel_ate=timezone.now() + timedelta(days=1),
        declaracao_separacao=True,
    )


@pytest.fixture
def admin_user(usuario_factory):
    return usuario_factory(
        email="admin@example.com",
        nome="Admin Teste",
        perfil="ADMIN",
        is_staff=True,
        is_superuser=True,
        validado=True,
    )
