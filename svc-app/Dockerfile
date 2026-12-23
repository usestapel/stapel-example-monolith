FROM python:3.12-slim
WORKDIR /app
# pyvips compiles against libvips at install time, hence the compiler.
RUN apt-get update && apt-get install -y --no-install-recommends postgresql-client libvips-dev gcc libc6-dev && rm -rf /var/lib/apt/lists/*
COPY svc-app/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY svc-app .
ENV DJANGO_SETTINGS_MODULE=config.settings.prod
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000"]
