from pathlib import Path

import joblib
import keras
import numpy as np
import pandas as pd
import tensorflow as tf


CARPETA = Path(__file__).resolve().parent / "modelos"
CATEGORICAS = ["barrio", "tipo_habitacion", "tipo_propiedad", "privacidad_bano"]
BINARIAS = ["declara_wifi", "declara_cocina", "declara_parqueadero_gratis_predio"]
NUMERICAS = ["latitud", "longitud", "capacidad", "habitaciones", "camas", "banos",
             "noches_minimas", "servicios_declarados"]


def clasificar(red, ficha):
    entradas = {c: tf.constant([[ficha[c]]], dtype=tf.string) for c in CATEGORICAS}
    entradas.update({c: tf.constant([[ficha[c]]], dtype=tf.int64) for c in BINARIAS})
    entradas.update({c: tf.constant([[ficha[c]]], dtype=tf.float32) for c in NUMERICAS})
    salida = red(entradas, training=False)
    return float(salida["probabilidad"][0, 0]), bool(salida["recomendado"][0, 0])


def fila_precio(ficha, columnas, niveles):
    # El Tec puede usar las variables originales o los indicadores de la etapa 2.
    valores = dict(ficha)
    valores["log_noches_minimas"] = np.log1p(ficha["noches_minimas"])
    for campo in ["habitaciones", "camas", "banos", "noches_minimas"]:
        valores[campo + "_imputado"] = 0  # El anfitrión ingresó estos valores.
    for campo in CATEGORICAS:
        nivel = ficha[campo] if ficha[campo] in niveles[campo] else "__otra__"
        for categoria in niveles[campo] | {"__otra__"}:
            valores[f"{campo}__{categoria}"] = int(categoria == nivel)
    faltantes = [c for c in columnas if c not in valores]
    if faltantes:
        raise ValueError("El formulario no cubre estas variables del modelo del Tec: " + ", ".join(faltantes))
    return pd.DataFrame([[valores[c] for c in columnas]], columns=columnas)


def estimar_precio(modelo, ficha, niveles):
    fila = fila_precio(ficha, modelo.feature_names_in_, niveles)
    salida = np.asarray(modelo.predict(fila), dtype=float).ravel()
    if salida.size != 1 or not np.isfinite(salida[0]) or salida[0] <= 0:
        raise ValueError("El modelo del Tec debe devolver un precio positivo en USD por noche.")
    return float(salida[0])


def cargar_modelos(ejemplo, niveles):
    red = keras.models.load_model(CARPETA / "recomendacion.keras", compile=False)
    ruta = CARPETA / "precio.joblib"
    precio = None
    if ruta.is_file():
        precio = joblib.load(ruta)
        if not hasattr(precio, "feature_names_in_") or not callable(getattr(precio, "predict", None)):
            raise ValueError("precio.joblib debe contener un estimador con predict y feature_names_in_.")
        estimar_precio(precio, ejemplo, niveles)
    return red, precio
