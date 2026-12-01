# ReVerde – Backend

API REST do ReVerde: plataforma de destinação de resíduos orgânicos de feiras, mercados e CEASA de Teresina para a produção agrícola urbana e periurbana.

## Stack

- Python 3.12, Django 5, Django REST Framework
- GeoDjango + PostgreSQL 16 + PostGIS
- Autenticação JWT (djangorestframework-simplejwt)
- Docker Compose local: contêineres `reverde-db` e `reverde-backend`

A especificação completa (arquitetura, contrato da API, modelo de dados) está no documento de stack do projeto (`STACK.md`, seções 2, 6 e 7).

## Executar localmente

```bash
cp .env.example .env
docker compose up --build
```

| Recurso | URL |
|---|---|
| API | http://localhost:8000/api/ |
| Swagger | http://localhost:8000/api/docs/ |
| Django Admin | http://localhost:8000/admin/ |
| Banco | `localhost:5432` · usuário/senha/banco `reverde` |

Crie o administrador com:

```bash
docker compose exec backend python manage.py createsuperuser
```

O `createsuperuser` grava `perfil=ADMIN` e `validado=true`; o login em `/api/auth/token/` usa e-mail e senha.

## Endpoints

O contrato v1 está documentado no Swagger (`/api/docs/`) e implementa a seção 6.4 do documento de stack:

- `POST /api/auth/register/`, `POST /api/auth/token/`, `POST /api/auth/token/refresh/`, `GET /api/auth/me/`
- `GET|POST /api/pontos/`
- `GET|POST /api/ofertas/`, `GET|PATCH|DELETE /api/ofertas/{id}/`
- `POST /api/ofertas/{id}/solicitacoes/`
- `GET /api/solicitacoes/`, `POST /api/solicitacoes/{id}/aceitar/`, `/recusar/`, `/confirmar/`
- `GET /api/indicadores/?inicio=&fim=`
- `POST /api/ofertas/expirar/` (header `X-Cron-Token`)
- `GET /api/health/`

## Qualidade

```bash
docker compose exec backend pytest --cov
docker compose exec backend ruff check .
docker compose exec backend python manage.py spectacular --file schema.yml --validate
```

A cobertura mínima configurada é de 60% (RNF07). O CI em `.github/workflows/ci.yml` executa lint, testes contra `postgis/postgis:16-3.4` e build da imagem.

## Expiração de ofertas

```bash
docker compose exec backend python manage.py expirar_ofertas
```

Em produção, o workflow `.github/workflows/expirar-ofertas.yml` chama `POST /api/ofertas/expirar/` a cada hora usando os secrets `API_URL` (incluindo `/api`) e `CRON_TOKEN`.
