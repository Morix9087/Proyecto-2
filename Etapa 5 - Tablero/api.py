import logging
from typing import Annotated, Literal

from fastapi import APIRouter, Body, FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from modelos import BINARIAS, CATEGORICAS, NUMERICAS, cargar_modelos, clasificar, estimar_precio


class Alojamiento(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)

    barrio: str
    tipo_habitacion: str
    tipo_propiedad: str
    privacidad_bano: str
    latitud: float
    longitud: float
    capacidad: int
    habitaciones: int = Field(description="Número de dormitorios separados. Un estudio puede tener cero.")
    camas: int
    banos: float
    noches_minimas: int
    servicios_declarados: int
    declara_wifi: Literal[0, 1]
    declara_cocina: Literal[0, 1]
    declara_parqueadero_gratis_predio: Literal[0, 1]
    superanfitrion: Literal[0, 1] = 0


class Consulta(BaseModel):
    inputs: list[Alojamiento] = Field(min_length=1, max_length=100)


class Resultado(BaseModel):
    recomendado: bool
    probabilidad: float
    precio_noche_usd: float | None
    estado_precio: Literal["listo", "pendiente", "sin estimar"]


class Respuesta(BaseModel):
    predictions: list[Resultado]


def crear_api(anuncios, ejemplo, nombres, limites, pasos):
    api = FastAPI(title="Alojamientos de San Diego", version="1.0")
    rutas = APIRouter(prefix="/api/v1")
    categorias = {c: set(anuncios[c]) for c in CATEGORICAS}
    referencia = anuncios[anuncios.grupo_anfitrion.eq("referencia")]
    niveles = {c: set(referencia[c]) for c in CATEGORICAS}
    red, modelo_precio = cargar_modelos(ejemplo, niveles)

    @api.get("/salud", include_in_schema=False)
    @rutas.get("/health", summary="Consultar el estado de los modelos")
    def salud():
        return {"clasificacion": "lista", "precio": "listo" if modelo_precio is not None else "pendiente"}

    @rutas.post("/predict", response_model=Respuesta, summary="Consultar uno o varios alojamientos")
    def predecir(consulta: Annotated[Consulta, Body(openapi_examples={
        "mission_bay": {"summary": "Alojamiento en Mission Bay", "value": {"inputs": [ejemplo]}}
    })]):
        resultados = []
        for posicion, entrada in enumerate(consulta.inputs, start=1):
            ficha = entrada.model_dump()
            for c in CATEGORICAS:
                if ficha[c] not in categorias[c]:
                    raise HTTPException(422, f"Alojamiento {posicion}. Selecciona un valor válido para {nombres[c].lower()}.")
            for c in NUMERICAS:
                minimo, maximo = limites[c]
                valor = ficha[c]
                if not minimo <= valor <= maximo or (c in pasos and not float(valor / pasos[c]).is_integer()):
                    raise HTTPException(422, f"Alojamiento {posicion}. Revisa {nombres[c].lower()}. El rango es de {minimo:g} a {maximo:g}.")
            marcados = sum(ficha[c] for c in BINARIAS)
            if ficha["servicios_declarados"] < marcados:
                raise HTTPException(422, f"Alojamiento {posicion}. Según las casillas marcadas, la cantidad de servicios debe ser al menos {marcados}.")

            probabilidad, recomendado = clasificar(red, ficha)
            precio, estado = None, "pendiente"
            if modelo_precio is not None:
                try:
                    precio = estimar_precio(modelo_precio, ficha, niveles)
                    estado = "listo"
                except (ValueError, TypeError, ArithmeticError):
                    logging.exception("El modelo de precio no pudo calcular la tarifa.")
                    estado = "sin estimar"
            resultados.append(Resultado(recomendado=recomendado, probabilidad=probabilidad,
                                        precio_noche_usd=precio, estado_precio=estado))
        return Respuesta(predictions=resultados)

    api.include_router(rutas)
    return api
