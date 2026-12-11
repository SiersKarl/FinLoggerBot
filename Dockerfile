FROM python:3.12-slim

WORKDIR /app

# Evita archivos .pyc y muestra logs en tiempo real
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

RUN apt-get update \
    && apt-get install -y --no-install-recommends libatomic1 \
    && rm -rf /var/lib/apt/lists/*

# Instala Firefox y dependencias del sistema para Playwright
ENV PLAYWRIGHT_BROWSERS_PATH=/ms-playwright
RUN playwright install --with-deps firefox

COPY . .

# Ajusta el comando de inicio según tu script principal
CMD ["python", "Mybot.py"]
