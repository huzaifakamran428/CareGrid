FROM python:3.12-slim-bookworm
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/app/backend
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg espeak-ng fonts-noto-core fonts-dejavu-core ca-certificates && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY backend/services/mobile_service/requirements.txt /tmp/portal.txt
COPY backend/ai_services/fundraising_service/requirements.txt /tmp/ai.txt
COPY backend/ai_services/fundraising_service/phase12_requirements.txt /tmp/phase12.txt
RUN pip install --no-cache-dir -r /tmp/portal.txt -r /tmp/ai.txt -r /tmp/phase12.txt "gunicorn>=23,<26" && pip check
COPY backend /app/backend
COPY frontend/web/django_portal /app/frontend/web/django_portal
RUN useradd -m -u 10001 caregrid && mkdir -p /var/lib/caregrid/private /app/backend/services/mobile_service/staticfiles && chown -R caregrid:caregrid /var/lib/caregrid /app/backend/services/mobile_service/staticfiles
USER caregrid
WORKDIR /app/backend/services/mobile_service
