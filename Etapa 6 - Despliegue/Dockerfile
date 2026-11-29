# syntax=docker/dockerfile:1
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    KERAS_BACKEND=tensorflow

WORKDIR /app

# Instalar dependencias
COPY ["Etapa 6 - Despliegue/requirements.txt", "/app/requirements.txt"]
RUN pip install --no-cache-dir -r /app/requirements.txt

# Copiar datos procesados y código + modelos del tablero
COPY ["Etapa 2 y 3 - Ingenieria de Datos/datos_procesados", "/app/Etapa 2 y 3 - Ingenieria de Datos/datos_procesados"]
COPY ["Etapa 5 - Tablero", "/app/Etapa 5 - Tablero"]

WORKDIR "/app/Etapa 5 - Tablero"

EXPOSE 8050

CMD ["python", "Tablero_Dash.py"]