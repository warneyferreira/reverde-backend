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
