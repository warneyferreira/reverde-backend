FROM python:3.12-slim

RUN apt-get update \
 && apt-get install -y --no-install-recommends gdal-bin libgeos-dev \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .

# Produção (Render). Localmente o docker-compose substitui este comando pelo runserver.
CMD ["sh", "-c", "python manage.py migrate && python manage.py collectstatic --noinput && gunicorn config.wsgi --bind 0.0.0.0:${PORT:-8000}"]
