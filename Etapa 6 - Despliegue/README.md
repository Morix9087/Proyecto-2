# Proyecto 2 - Analítica de Airbnb en San Diego
Proyecto conjunto del Tecnológico de Monterrey y la Universidad de los Andes. El tablero permite explorar el mercado de alojamientos y consultar los tres modelos predictivos desarrollados por el equipo. Dash y FastAPI funcionan en un mismo contenedor Docker.

## Para acceder al tablero o a la API leer la sección 3 del README

## 1. Ejecución local
Desde la raíz del repositorio, crear un entorno virtual con Python 3.12 e instalar las dependencias:
```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r "Etapa 6 - Despliegue/requirements.txt"
.\.venv\Scripts\python.exe "Etapa 5 - Tablero/Tablero_Dash.py"
```
Abrir http://localhost:8050. Se utiliza scikit-learn 1.6.1 para garantizar la compatibilidad con los modelos del Tec.

Para reproducir las etapas de Uniandes en Jupyter, instala también las librerías de análisis y registro en ese entorno:

```powershell
.\.venv\Scripts\python.exe -m pip install jupyterlab matplotlib "mlflow==3.18.0"
.\.venv\Scripts\python.exe -m jupyterlab
```

Desde la raíz, abre primero el cuaderno de la etapa 2, después el de la etapa 3 y por último el de la etapa 4b. La etapa 2 genera los dos CSV que leen los otros cuadernos y el tablero. La etapa 4b conserva las corridas en su carpeta local `mlruns` y guarda el modelo de Uniandes que carga la API. Para ver las pérdidas por época, abre la tabla desplegable de la etapa 4b. También puedes abrir el historial en MLflow desde la raíz con el mismo entorno:

```powershell
$env:MLFLOW_ALLOW_FILE_STORE = "true"
.\.venv\Scripts\mlflow.exe ui --backend-store-uri "Etapa 4b - Clasificación/mlruns"
```

## 2. Despliegue en AWS
Se utilizó una instancia EC2 en N. Virginia con Ubuntu Server 24.04 (x86_64), tipo `t3.medium` y 30 GiB de almacenamiento gp3. Se asoció una IP pública elástica (184.197.174.18) desde EC2 > Red y seguridad > Direcciones IP elásticas, y se configuraron los puertos 22 (SSH, Mi IP) y 8050 (TCP, cualquier lugar IPv4).
Conectarse a la instancia mediante SSH:
```bash
ssh -i llave.pem ubuntu@IP_PUBLICA
```
Instalar Git y Docker siguiendo el Taller 12 del curso o las [instrucciones oficiales de Docker para Ubuntu](https://docs.docker.com/engine/install/ubuntu/). Verificar la instalación y habilitar el inicio automático:
```bash
sudo apt install -y git
sudo systemctl enable --now docker
sudo docker run hello-world
```
Clonar el repositorio y construir la imagen desde su raíz:
```bash
git clone https://github.com/Morix9087/Proyecto-2.git
cd Proyecto-2
sudo docker build -f "Etapa 6 - Despliegue/Dockerfile" -t proyecto-2:latest .
```
Ejecutar el contenedor:
```bash
sudo docker run -d --name proyecto-2 --restart unless-stopped -p 8050:8050 proyecto-2:latest
```
El Dockerfile instala las dependencias y copia los datos procesados, el tablero y los tres modelos preentrenados. No es necesario volver a entrenarlos.

## 3. Acceso al tablero y API
- Tablero: http://184.197.174.18:8050/
- Documentación de la API: http://184.197.174.18:8050/docs
- Estado de los modelos: http://184.197.174.18:8050/api/v1/health
La IP elástica conserva la dirección pública al detener y volver a iniciar la instancia, mientras permanezca asignada y asociada.

## 4. Mantenimiento
Consultar el estado, los registros y el consumo de recursos del contenedor:
```bash
sudo docker ps
sudo docker logs --tail 50 proyecto-2
sudo docker stats --no-stream proyecto-2
```
Reiniciar el contenedor si es necesario:
```bash
sudo docker restart proyecto-2
```
