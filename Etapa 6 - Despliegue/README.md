# Ejecutar el tablero

Ejecuta los comandos desde la raíz de Proyecto-2. Los modelos del Tec se guardaron con scikit-learn 1.6.1. El proyecto usa Python 3.12 para cargar esa misma versión en Windows y en el contenedor.

## En Windows

La primera vez, crea el entorno e instala las dependencias.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r "Etapa 6 - Despliegue/requirements.txt"
```

Para iniciar el tablero, ejecuta este comando y deja abierta la terminal.

```powershell
.\.venv\Scripts\python.exe "Etapa 5 - Tablero/Tablero_Dash.py"
```

Abre [el tablero](http://127.0.0.1:8050). La [documentación de la API](http://127.0.0.1:8050/docs) incluye una ficha de ejemplo para probar las predicciones. Usa Ctrl+C en la terminal para detener el servidor.

## Con Docker

```sh
docker build -f "Etapa 6 - Despliegue/Dockerfile" -t proyecto-2 .
docker run -d --name proyecto-2 --restart unless-stopped -p 8050:8050 proyecto-2
```

En la instancia de AWS, el grupo de seguridad debe permitir el acceso al puerto TCP 8050 desde el público previsto. Abre el tablero en la dirección pública de la instancia, en ese puerto. La ruta `/api/v1/health` permite comprobar que los modelos cargaron.
