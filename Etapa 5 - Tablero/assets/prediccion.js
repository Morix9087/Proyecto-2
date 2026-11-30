window.dash_clientside = window.dash_clientside || {};
let ultimaConsultaDeAlojamiento = 0;
window.dash_clientside.alojamientos = {
    async predecir() {
        const ficha = {};
        const contexto = window.dash_clientside.callback_context;
        const entradas = contexto.inputs_list;
        const opciones = contexto.states["extras.options"];
        const consulta = ++ultimaConsultaDeAlojamiento;
        const anterior = () => Array(7).fill(window.dash_clientside.no_update);
        const sinEstimar = (mensaje) => ["Sin estimar", "", "Sin estimar", "", "Sin estimar", "", mensaje];
        for (const entrada of entradas) {
            if (entrada.id === "extras") {
                for (const opcion of opciones) {
                    ficha[opcion.value] = Number((entrada.value || []).includes(opcion.value));
                }
            } else {
                ficha[entrada.id.slice(2)] = entrada.value;
            }
        }
        try {
            const respuesta = await fetch("/api/v1/predict", {
                method: "POST",
                headers: {"Content-Type": "application/json"},
                body: JSON.stringify({inputs: [ficha]})
            });
            const datos = await respuesta.json();
            if (consulta !== ultimaConsultaDeAlojamiento) return anterior();
            if (!respuesta.ok) {
                if (respuesta.status === 422) {
                    const {detail} = datos;
                    if (typeof detail === "string") return sinEstimar(detail);
                    const campo = detail[0].loc.at(-1);
                    const etiqueta = document.getElementById("f-" + campo)?.labels?.[0]?.textContent || campo;
                    return sinEstimar("Revisa el campo " + etiqueta + ".");
                }
                return sinEstimar("La API no pudo calcular la estimación. Vuelve a intentarlo.");
            }
            const [resultado] = datos.predictions;
            const porcentaje = (valor) => valor.toLocaleString("es-CO", {
                style: "percent", minimumFractionDigits: 1, maximumFractionDigits: 1
            });
            let precio = "Sin estimar";
            let detallePrecio = "La regresión no dio una tarifa positiva para esta combinación.";
            if (resultado.estado_precio === "listo") {
                precio = "USD " + resultado.precio_noche_usd.toLocaleString("es-CO", {
                    minimumFractionDigits: 2, maximumFractionDigits: 2
                });
                detallePrecio = "Según el barrio, el tipo y el tamaño del alojamiento.";
            }
            const calidad = resultado.relacion_calidad_precio;
            return [resultado.recomendado ? "Recomendado" : "No recomendado",
                "Probabilidad estimada de cumplir el criterio: " + porcentaje(resultado.probabilidad), precio, detallePrecio,
                calidad.favorable ? "Recomendado" : "No recomendado",
                "Puntaje para «Recomendado»: " + porcentaje(calidad.probabilidad), ""];
        } catch {
            if (consulta !== ultimaConsultaDeAlojamiento) return anterior();
            return sinEstimar("No se pudo consultar la API. Revisa la conexión y vuelve a intentarlo.");
        }
    }
};
