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
CAMPOS_TEC = {"accommodates": "capacidad", "bedrooms": "habitaciones", "beds": "camas",
              "bathrooms_numeric": "banos", "room_type": "tipo_habitacion",
              "property_type": "tipo_propiedad", "neighbourhood_cleansed": "barrio"}


def clasificar(red, ficha):
    entradas = {c: tf.constant([[ficha[c]]], dtype=tf.string) for c in CATEGORICAS}
    entradas.update({c: tf.constant([[ficha[c]]], dtype=tf.int64) for c in BINARIAS})
    entradas.update({c: tf.constant([[ficha[c]]], dtype=tf.float32) for c in NUMERICAS})
    salida = red(entradas, training=False)
    return float(salida["probabilidad"][0, 0]), bool(salida["recomendado"][0, 0])


def cargar_modelos():
    red = keras.models.load_model(CARPETA / "recomendacion.keras", compile=False)
    precio = joblib.load(CARPETA / "precio_tec.pkl")
    calidad_precio = joblib.load(CARPETA / "calidad_precio_tec.pkl")
    # La ficha está en minúsculas y cada modelo aprendió su propio conjunto de barrios y propiedades.
    etiquetas = {}
    for modelo in (precio, calidad_precio):
        codificador = modelo.named_steps["preprocessor"].named_transformers_["cat"]
        for campo, niveles in zip(codificador.feature_names_in_, codificador.categories_):
            etiquetas.setdefault(campo, {}).update({nivel.lower(): nivel for nivel in niveles})
    return red, precio, calidad_precio, etiquetas


def predecir_tec(modelo_precio, modelo_calidad, ficha, etiquetas):
    datos = {destino: ficha[origen] for destino, origen in CAMPOS_TEC.items()}
    for campo, niveles in etiquetas.items():
        datos[campo] = niveles.get(datos[campo], datos[campo])
    fila = pd.DataFrame([datos])
    tarifa = float(modelo_precio.predict(fila)[0])
    precio = tarifa if np.isfinite(tarifa) and tarifa > 0 else None
    # Las clases del Tec son 0 y 1. En un empate el modelo elige la clase 0.
    prob_no, prob_si = modelo_calidad.predict_proba(fila)[0]
    return precio, bool(prob_si > prob_no), float(prob_si)
