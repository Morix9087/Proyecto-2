from pathlib import Path
import logging
import math

import pandas as pd
import plotly.graph_objects as go
from dash import Dash, Input, Output, dcc, html

from modelos import BINARIAS, CATEGORICAS, NUMERICAS, cargar_modelos, clasificar, estimar_precio


# 1. Datos y modelos. Los precios publicados se unen por el identificador del anuncio.
RAIZ = Path(__file__).resolve().parent.parent
DATOS = RAIZ / "Etapa 2 y 3 - Ingenieria de Datos" / "datos_procesados"
anuncios = pd.read_csv(DATOS / "anuncios_limpios.csv", dtype={"id": "string"})
precios = pd.read_csv(DATOS / "anuncios_con_precio_codificados.csv",
                      usecols=["id", "precio_noche_usd"], dtype={"id": "string"})
anuncios = anuncios.merge(precios, on="id", how="left", validate="one_to_one")
PRECIO = "precio_noche_usd"
anuncios["cumple"] = (anuncios.tiene_calificacion.eq(1) & anuncios.calificacion.ge(4.8)
                      & anuncios.n_resenas.ge(10))
referencia = anuncios[anuncios.grupo_anfitrion.eq("referencia")]
niveles = {campo: set(referencia[campo]) for campo in CATEGORICAS}
# Las coordenadas iniciales corresponden a la mediana del barrio y se pueden editar.
centros = anuncios.groupby("barrio")[["latitud", "longitud"]].median()
campos_ficha = CATEGORICAS + NUMERICAS + BINARIAS + ["superanfitrion"]
ejemplo = anuncios.loc[anuncios.barrio.eq("mission bay") & anuncios.capacidad.eq(4)
                       & anuncios.tipo_habitacion.eq("entire home/apt"), campos_ficha].iloc[0].to_dict()
ejemplo.update(centros.loc[ejemplo["barrio"]].to_dict())
red, modelo_precio = cargar_modelos(ejemplo, niveles)

NOMBRES = {
    "barrio": "Barrio", "tipo_habitacion": "Tipo de habitación", "tipo_propiedad": "Tipo de propiedad",
    "privacidad_bano": "Privacidad del baño", "capacidad": "Huéspedes", "habitaciones": "Habitaciones",
    "camas": "Camas", "banos": "Baños", "noches_minimas": "Estancia mínima (noches)",
    "servicios_declarados": "Cantidad de servicios", "latitud": "Latitud", "longitud": "Longitud",
    "declara_wifi": "Wifi", "declara_cocina": "Cocina",
    "declara_parqueadero_gratis_predio": "Parqueadero gratis en el predio", "superanfitrion": "Superanfitrión",
}
TIPOS = {"entire home/apt": "Alojamiento entero", "private room": "Habitación privada",
         "shared room": "Habitación compartida", "hotel room": "Habitación de hotel",
         "sin_especificar": "Sin especificar", "entire home": "Casa entera",
         "entire rental unit": "Apartamento entero", "entire condo": "Condominio entero"}
TODOS = "*"
CAMPOS = CATEGORICAS + NUMERICAS
EXTRAS = BINARIAS + ["superanfitrion"]
LIMITES = {c: (float(anuncios[c].min()), float(anuncios[c].max())) for c in NUMERICAS}
PASOS = {c: (0.5 if c == "banos" else 1) for c in NUMERICAS if c not in ("latitud", "longitud")}
VERDE, AZUL, LINEA = "#117368", "#3e6588", "#e1e6e2"
meses = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()
corte = pd.Timestamp(anuncios["fecha_corte"].max())
fecha = f"{corte.day} de {meses[corte.month - 1]} de {corte.year}"


def nombre(valor):
    return TIPOS.get(valor, valor.replace("_", " ").title())


def cantidad(n):
    return f"{n:,.0f}".replace(",", ".")


def dolares(n):
    return "USD " + f"{n:,.2f}".translate(str.maketrans(".,", ",."))


def opciones(campo, todos=False):
    items = [{"label": nombre(v), "value": v} for v in sorted(anuncios[campo].unique(), key=nombre)]
    if todos:
        items.insert(0, {"label": "Todos los barrios" if campo == "barrio" else "Todos los tipos", "value": TODOS})
    return items


# 2. Gráficas del mercado. Solo los anuncios con tarifa entran a las gráficas de precio.
def grafica(trazas, eje_usd="y"):
    fig = go.Figure(data=trazas)
    fig.update_layout(template="simple_white", font=dict(family="Arial, sans-serif", size=12, color="#364b48"),
                      margin=dict(l=8, r=18, t=12, b=15), height=260, showlegend=False,
                      paper_bgcolor="white", plot_bgcolor="white",
                      hoverlabel=dict(bgcolor="#193d3a", font_color="white"))
    fig.update_xaxes(automargin=True, showline=False, ticks="")
    fig.update_yaxes(automargin=True, showline=False, ticks="")
    eje = fig.update_yaxes if eje_usd == "y" else fig.update_xaxes
    eje(tickprefix="$", gridcolor=LINEA, showgrid=True, rangemode="tozero")
    if not trazas:
        fig.add_annotation(text="Sin anuncios con precio para estos filtros.", showarrow=False,
                           xref="paper", yref="paper", x=0.5, y=0.5)
        fig.update_xaxes(visible=False)
        fig.update_yaxes(visible=False)
    return fig


def figuras(df):
    con_precio = df.dropna(subset=[PRECIO])
    barrios = con_precio.groupby("barrio")[PRECIO].agg(["median", "size"]).nlargest(8, "size").sort_values("median")
    barras = [go.Bar(x=barrios["median"], y=[nombre(b) for b in barrios.index], orientation="h",
                     marker_color=VERDE, customdata=barrios["size"],
                     hovertemplate="%{y}<br>USD %{x:,.0f} · %{customdata} anuncios<extra></extra>")] if len(barrios) else []
    cajas = []
    for tipo, grupo in con_precio.groupby("tipo_habitacion"):
        tarifas = grupo[PRECIO]
        q1, mediana, q3 = tarifas.quantile([0.25, 0.5, 0.75])
        distancia = 1.5 * (q3 - q1)
        centrales = tarifas[tarifas.between(q1 - distancia, q3 + distancia)]
        cajas.append(go.Box(x=[nombre(tipo)], q1=[q1], median=[mediana], q3=[q3],
                            lowerfence=[centrales.min()], upperfence=[centrales.max()],
                            name=nombre(tipo), boxpoints=False, fillcolor="#c4ddd6", line_color=VERDE))
    por_capacidad = con_precio.groupby("capacidad")[PRECIO].agg(["median", "size"])
    puntos = [go.Scatter(x=por_capacidad.index, y=por_capacidad["median"], customdata=por_capacidad["size"],
                         mode="markers", marker=dict(size=9, color=AZUL),
                         hovertemplate="%{x} huéspedes<br>USD %{y:,.0f} · %{customdata} anuncios<extra></extra>")] if len(por_capacidad) else []
    cajas_fig = grafica(cajas)
    cajas_fig.update_xaxes(tickmode="array", tickvals=list(TIPOS.values())[:4],
                           ticktext=["Entero", "Privada", "Compartida", "Hotel"])
    return grafica(barras, "x"), cajas_fig, grafica(puntos)


# 3. Vistas y controles del tablero.
app = Dash(__name__, title="Alojamientos de San Diego", update_title=None)
server = app.server


@server.get("/salud")
def salud():
    return {"clasificacion": "lista", "precio": "listo" if modelo_precio is not None else "pendiente"}


def campo(clave):
    ident = "f-" + clave
    if clave in CATEGORICAS:
        control = dcc.Dropdown(id=ident, options=opciones(clave), value=ejemplo[clave], clearable=False)
    else:
        minimo, maximo = LIMITES[clave]
        control = dcc.Input(id=ident, type="number", value=ejemplo[clave], min=minimo, max=maximo,
                            step=PASOS.get(clave, "any"), debounce=True)
    return html.Div([html.Label(NOMBRES[clave], htmlFor=ident), control], className="campo")


def grafico(titulo, detalle, ident):
    return html.Article([html.H3(titulo), html.P(detalle), dcc.Graph(id=ident, responsive=True,
                        style={"height": "255px", "width": "100%"}, config={"displayModeBar": False})], className="grafico")


def indicador(titulo, ident):
    return html.Div([html.Span(titulo), html.Strong(id=ident)], className="indicador")


filtros = html.Div([
    html.Div([html.Label("Barrio", htmlFor="barrio"), dcc.Dropdown(id="barrio", options=opciones("barrio", True),
             value=TODOS, clearable=False)], className="campo"),
    html.Div([html.Label("Tipo de habitación", htmlFor="tipo"), dcc.Dropdown(id="tipo",
             options=opciones("tipo_habitacion", True), value=TODOS, clearable=False)], className="campo")
], className="filtros")
mercado = html.Section([
    html.H1("Mercado de alojamientos"), html.P("Compara las tarifas publicadas en San Diego por barrio, tipo de habitación y capacidad.", className="intro"),
    filtros,
    html.Div([indicador("Anuncios en la selección", "n-anuncios"), indicador("Precio mediano por noche", "mediana"),
              indicador("Cumplen el criterio de recomendación", "porcentaje")], className="indicadores"),
    html.Div([grafico("Precio por barrio", "Mediana en los ocho barrios con más anuncios con precio.", "g-barrio"),
              grafico("Precio por tipo de habitación", "Distribución en USD por noche. Las cajas muestran el 50 % central.", "g-tipo"),
              grafico("Precio según capacidad", "Mediana en USD por noche para cada número de huéspedes.", "g-capacidad")], className="graficas"),
    html.P(id="base-mercado", className="nota")
], id="vista-mercado")
formulario = html.Div([
    html.H2("Características del alojamiento"),
    html.Div([campo(c) for c in ["barrio", "tipo_habitacion", "tipo_propiedad", "privacidad_bano"]], className="campos"),
    html.Div([campo(c) for c in ["capacidad", "habitaciones", "camas", "banos", "noches_minimas", "servicios_declarados"]], className="campos"),
    html.Fieldset([html.Legend("Servicios y anfitrión"),
                   dcc.Checklist(id="extras", options=[{"label": NOMBRES[c], "value": c} for c in EXTRAS],
                                 value=[c for c in EXTRAS if ejemplo[c]], className="checks")]),
    html.Details([html.Summary("Coordenadas del alojamiento"),
                  html.P("Al cambiar de barrio usamos sus coordenadas medianas. Puedes escribir la ubicación exacta."),
                  html.Div([campo("latitud"), campo("longitud")], className="campos")]),
], className="formulario")
alojamiento = html.Section([
    html.H1("Mi alojamiento"), html.P("Cambia los datos del ejemplo para consultar la estimación de tu alojamiento. Los resultados se actualizan al terminar cada cambio.", className="intro"),
    html.Div([formulario, html.Aside([
        html.Article([html.H2("Recomendación"), html.Strong(id="decision"), html.P(id="probabilidad"),
                      html.P("El criterio exige una calificación de al menos 4,8 sobre 5 y diez o más reseñas.")], className="resultado clasificacion"),
        html.Article([html.H2("Precio estimado por noche"), html.Strong(id="precio"), html.P(id="detalle-precio")], className="resultado"),
        html.P(id="aviso", role="status", className="aviso")
    ], **{"aria-live": "polite"})], className="simulador")
], id="vista-alojamiento", hidden=True)
app.layout = html.Div([
    dcc.Location(id="ruta", refresh=False),
    html.Header(html.Div([html.Div([html.Strong("San Diego"), html.Span("Alojamientos de Airbnb")], className="marca"),
                         html.Nav([html.A("Mercado", href="#mercado", id="nav-mercado"),
                                   html.A("Mi alojamiento", href="#alojamiento", id="nav-alojamiento")],
                                  **{"aria-label": "Vistas del tablero"})], className="barra")),
    html.Main([mercado, alojamiento]),
    html.Footer(f"Fuente: Inside Airbnb · San Diego · Corte del {fecha} · Precios por noche en USD")
])


@app.callback(Output("vista-mercado", "hidden"), Output("vista-alojamiento", "hidden"),
              Output("nav-mercado", "className"), Output("nav-alojamiento", "className"), Input("ruta", "hash"))
def navegar(ruta):
    otra = ruta == "#alojamiento"
    return otra, not otra, "" if otra else "activo", "activo" if otra else ""


@app.callback(Output("n-anuncios", "children"), Output("mediana", "children"), Output("porcentaje", "children"),
              Output("g-barrio", "figure"), Output("g-tipo", "figure"), Output("g-capacidad", "figure"),
              Output("base-mercado", "children"), Input("barrio", "value"), Input("tipo", "value"))
def explorar(barrio, tipo):
    df = anuncios
    if barrio != TODOS:
        df = df[df.barrio.eq(barrio)]
    if tipo != TODOS:
        df = df[df.tipo_habitacion.eq(tipo)]
    precios_validos = df[PRECIO].dropna()
    mediana = dolares(precios_validos.median()) if len(precios_validos) else "Sin datos"
    proporcion = f"{100 * df.cumple.mean():.1f} %".replace(".", ",") if len(df) else "Sin datos"
    nota = (f"{cantidad(len(precios_validos))} anuncios con precio publicado. El porcentaje usa los "
            f"{cantidad(len(df))} anuncios de la selección y exige al menos 4,8 de calificación y diez reseñas.")
    return cantidad(len(df)), mediana, proporcion, *figuras(df), nota


@app.callback(Output("f-latitud", "value"), Output("f-longitud", "value"), Input("f-barrio", "value"))
def ubicar(barrio):
    return tuple(centros.loc[barrio]) if barrio in centros.index else (None, None)


@app.callback(Output("decision", "children"), Output("probabilidad", "children"), Output("precio", "children"),
              Output("detalle-precio", "children"), Output("aviso", "children"),
              *[Input("f-" + c, "value") for c in CAMPOS], Input("extras", "value"))
def predecir(*entradas):
    ficha = dict(zip(CAMPOS, entradas[:-1]))
    ficha.update({c: int(c in (entradas[-1] or [])) for c in EXTRAS})
    for c in CATEGORICAS:
        if ficha[c] not in categorias_validas[c]:
            return "Sin estimar", "", "Sin estimar", "", "Selecciona un valor para " + NOMBRES[c].lower() + "."
    for c in NUMERICAS:
        valor = ficha[c]
        minimo, maximo = LIMITES[c]
        if (not isinstance(valor, (int, float)) or not math.isfinite(valor) or not minimo <= valor <= maximo
                or (c in PASOS and not float(valor / PASOS[c]).is_integer())):
            return "Sin estimar", "", "Sin estimar", "", f"Revisa {NOMBRES[c].lower()}. El rango es de {minimo:g} a {maximo:g}."
    proba, decision = clasificar(red, ficha)
    detalle = "Probabilidad estimada de cumplir el criterio: " + f"{100 * proba:.1f} %".replace(".", ",")
    if modelo_precio is None:
        precio, texto = "Pendiente", "El modelo de precio del Tec está pendiente de integración."
    else:
        try:
            precio = dolares(estimar_precio(modelo_precio, ficha, niveles))
            texto = "Estimación por noche para los datos ingresados."
        except (ValueError, TypeError, ArithmeticError):
            logging.exception("No se pudo estimar el precio con esta ficha.")
            precio, texto = "Sin estimar", "El modelo de precio no pudo calcular la tarifa para estos datos."
    return "Recomendado" if decision else "No recomendado", detalle, precio, texto, ""


categorias_validas = {c: set(anuncios[c]) for c in CATEGORICAS}
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8050, debug=False)
