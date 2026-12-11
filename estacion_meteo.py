

import matplotlib.pyplot as plt
import requests

# Constantes de configuración y datos de partida
URL_GEOCODING = "https://geocoding-api.open-meteo.com/v1/search"
URL_PREVISION = "https://api.open-meteo.com/v1/forecast"

CIUDADES_INICIALES = [
    "Santiago de Compostela",
    "Madrid",
    "Barcelona",
    "Sevilla",
    "Bilbao",
]

DIAS_PREVISION = 7
MAX_CIUDADES = 8

DESCRIPCION_TIEMPO = {
    0: "Despejado",
    1: "Mayormente despejado",
    2: "Parcialmente nuboso",
    3: "Nublado",
    45: "Niebla",
    51: "Llovizna",
    61: "Lluvia débil",
    63: "Lluvia moderada",
    65: "Lluvia fuerte",
    80: "Chubascos",
    95: "Tormenta",
}


def normalizar_ciudades(texto):
    """Limpia y separa una cadena de nombres de ciudades introducida por teclado."""

    limpias = []
    partes = texto.split(",")
    for parte in partes:
        nombre = parte.strip().lower()
        if nombre != "" and nombre not in limpias:
            limpias.append(nombre)
    return limpias


def combinar_ciudades(iniciales, adicionales, limite):
    """Combina las ciudades iniciales con adicionales sin duplicados ni exceder el límite."""

    resultado = []
    for ciudad in iniciales:
        if len(resultado) < limite and ciudad.lower() not in [c.lower() for c in resultado]:
            resultado.append(ciudad)

    for ciudad in adicionales:
        if len(resultado) >= limite:
            break
        if ciudad.lower() not in [c.lower() for c in resultado]:
            resultado.append(ciudad)

    return resultado


def buscar_ciudad(nombre):
    """Busca una ciudad en el servicio de geocoding de Open-Meteo."""

    parametros = {
        "name": nombre,
        "count": 1,
        "language": "es",
    }
    try:
        respuesta = requests.get(URL_GEOCODING, params=parametros, timeout=10)
    except requests.exceptions.RequestException:
        return None

    if respuesta.status_code != 200:
        return None

    datos = respuesta.json()
    resultados = datos.get("results")
    if not resultados:
        return None

    return resultados[0]


def descargar_prevision(latitud, longitud):
    """Descarga la previsión diaria de Open-Meteo para unas coordenadas dadas."""

    parametros = {
        "latitude": latitud,
        "longitude": longitud,
        "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum",
        "timezone": "auto",
        "forecast_days": DIAS_PREVISION,
    }
    try:
        respuesta = requests.get(URL_PREVISION, params=parametros, timeout=10)
    except requests.exceptions.RequestException:
        return None

    if respuesta.status_code != 200:
        return None

    return respuesta.json()


def formatear_fecha(fecha_iso):
    """Convierte una fecha en formato 'AAAA-MM-DD' a 'DD/MM/AAAA'."""

    trozos = fecha_iso.split("-")
    return trozos[2] + "/" + trozos[1] + "/" + trozos[0]


def construir_ficha(ciudad, prevision):
    """Construye la estructura de datos propia de una ciudad con su previsión diaria."""

    lat_redondeada = round(ciudad["latitude"], 2)
    lon_redondeada = round(ciudad["longitude"], 2)

    diario = prevision.get("daily", {})
    fechas = diario.get("time", [])
    codigos = diario.get("weather_code", [])
    tmax_lista = diario.get("temperature_2m_max", [])
    tmin_lista = diario.get("temperature_2m_min", [])
    lluvias_lista = diario.get("precipitation_sum", [])

    dias = []
    total_elementos = len(fechas)
    for i in range(total_elementos):
        codigo_wmo = codigos[i]
        registro_dia = {
            "fecha": formatear_fecha(fechas[i]),
            "tmax": tmax_lista[i],
            "tmin": tmin_lista[i],
            "lluvia": lluvias_lista[i],
            "tiempo": DESCRIPCION_TIEMPO.get(codigo_wmo, "Sin descripción"),
        }
        dias.append(registro_dia)

    ficha = {
        "nombre": ciudad["name"],
        "pais": ciudad.get("country", "Desconocido"),
        "region": ciudad.get("admin1", ""),
        "coordenadas": (lat_redondeada, lon_redondeada),
        "dias": dias,
    }
    return ficha


def temperatura_media(ficha):
    """Calcula la temperatura media semanal a partir de las medias diarias."""

    dias = ficha["dias"]
    if len(dias) == 0:
        return 0.0

    suma_medias = 0.0
    for dia in dias:
        media_dia = (dia["tmax"] + dia["tmin"]) / 2
        suma_medias += media_dia

    return round(suma_medias / len(dias), 1)


def extremos_semana(ficha):
    """Obtiene la temperatura mínima y máxima absolutas de la semana."""

    dias = ficha["dias"]
    minima = dias[0]["tmin"]
    maxima = dias[0]["tmax"]

    for dia in dias:
        if dia["tmin"] < minima:
            minima = dia["tmin"]
        if dia["tmax"] > maxima:
            maxima = dia["tmax"]

    return (minima, maxima)


def lluvia_total(ficha):
    """Suma la precipitación acumulada durante toda la semana."""

    acumulado = 0.0
    for dia in ficha["dias"]:
        acumulado += dia["lluvia"]
    return round(acumulado, 1)


def dia_mas_lluvioso(ficha):
    """Localiza el día con mayor precipitación registrada en la ficha."""

    dias = ficha["dias"]
    mejor_fecha = dias[0]["fecha"]
    mayor_lluvia = dias[0]["lluvia"]

    for dia in dias:
        if dia["lluvia"] > mayor_lluvia:
            mayor_lluvia = dia["lluvia"]
            mejor_fecha = dia["fecha"]

    return (mejor_fecha, mayor_lluvia)


def agrupar_por_tiempo(ficha):
    """Agrupa las fechas de la semana según la descripción del tiempo."""

    agrupacion = {}
    for dia in ficha["dias"]:
        estado = dia["tiempo"]
        fecha = dia["fecha"]
        if estado not in agrupacion:
            agrupacion[estado] = []
        agrupacion[estado].append(fecha)
    return agrupacion


def clave_temperatura_media(ficha):
    """Devuelve la clave de ordenación basada en la temperatura media de la ficha."""

    return temperatura_media(ficha)


def ranking(ciudades):
    """Ordena una copia de la lista de fichas de mayor a menor temperatura media."""

    return sorted(ciudades, key=clave_temperatura_media, reverse=True)


def buscar_dias(ficha, texto):
    """Busca días cuya descripción contenga un fragmento de texto (sin mayúsculas)."""

    filtro = texto.strip().lower()
    coincidencias = []

    for dia in ficha["dias"]:
        descripcion = dia["tiempo"].lower()
        if filtro in descripcion:
            coincidencias.append(dia)

    hay_resultados = len(coincidencias) > 0
    return (hay_resultados, coincidencias)


def color_temperatura(temperatura):
    """Selecciona un color de matplotlib según el rango de temperatura."""

    if temperatura >= 30:
        return "red"
    elif temperatura >= 20:
        return "orange"
    elif temperatura >= 10:
        return "green"
    else:
        return "deepskyblue"


def grafico_comparativo(ciudades):
    """Genera y guarda el gráfico de barras de temperatura media por ciudad."""
   
    nombres = []
    medias = []
    colores = []

    for ficha in ciudades:
        media_actual = temperatura_media(ficha)
        nombres.append(ficha["nombre"])
        medias.append(media_actual)
        colores.append(color_temperatura(media_actual))

    plt.figure(figsize=(9, 5))
    plt.bar(nombres, medias, color=colores)
    plt.title("Temperatura media de la semana por ciudad")
    plt.ylabel("Temperatura media (°C)")
    plt.xticks(rotation=20, ha="right")
    plt.tight_layout()
    plt.savefig("comparativa.png")


def grafico_detalle(ficha):
    """Genera y guarda el gráfico de temperaturas y lluvia de la ciudad líder."""

  
    fechas_cortas = []
    tmax_valores = []
    tmin_valores = []
    lluvias_valores = []

    for dia in ficha["dias"]:
        fechas_cortas.append(dia["fecha"][5:])
        tmax_valores.append(dia["tmax"])
        tmin_valores.append(dia["tmin"])
        lluvias_valores.append(dia["lluvia"])

    latitud, longitud = ficha["coordenadas"]
    region = ficha["region"]
    pais = ficha["pais"]
    if region != "":
        ubicacion = ficha["nombre"] + " (" + region + ", " + pais + ")"
    else:
        ubicacion = ficha["nombre"] + " (" + pais + ")"
    titulo = ubicacion + " · " + str(latitud) + ", " + str(longitud)

    fig, ax1 = plt.subplots(figsize=(9, 5))
    linea_max, = ax1.plot(fechas_cortas, tmax_valores, marker="o", color="red", label="Máxima")
    linea_min, = ax1.plot(fechas_cortas, tmin_valores, marker="o", color="blue", label="Mínima")
    ax1.set_ylabel("Temperatura (°C)")
    ax1.set_title(titulo)

    ax2 = ax1.twinx()
    barras_lluvia = ax2.bar(fechas_cortas, lluvias_valores, alpha=0.35, color="deepskyblue", label="Lluvia")
    ax2.set_ylabel("Lluvia (mm)")

    manejadores = [linea_max, linea_min, barras_lluvia]
    etiquetas = ["Máxima", "Mínima", "Lluvia"]
    ax1.legend(manejadores, etiquetas, loc="best")

    plt.tight_layout()
    nombre_archivo = "detalle_" + ficha["nombre"].lower().replace(" ", "_") + ".png"
    plt.savefig(nombre_archivo)


def mostrar_informe(ciudades_ordenadas, no_encontradas, texto_busqueda, resultado_busqueda):
    """Imprime por consola el informe completo de la estación meteorológica. """

   
    for nombre_fallido in no_encontradas:
        print("AVISO: no se ha podido obtener la previsión de '" + nombre_fallido + "'")

    if len(ciudades_ordenadas) == 0:
        print("ERROR: no se ha podido obtener ninguna ciudad.")
        return

    print("\nRanking por temperatura media de la semana")
    posicion = 1
    for ficha in ciudades_ordenadas:
        media = temperatura_media(ficha)
        min_sem, max_sem = extremos_semana(ficha)
        lluvia_sem = lluvia_total(ficha)
        nombre_col = str(posicion) + ". " + ficha["nombre"]
        print(
            nombre_col.ljust(28)
            + "media " + str(media) + " °C  |  "
            + "mín " + str(min_sem) + "  |  "
            + "máx " + str(max_sem) + "  |  "
            + "lluvia " + str(lluvia_sem) + " mm"
        )
        posicion += 1

    hay_dias, dias_encontrados = resultado_busqueda
    lider = ciudades_ordenadas[0]
    print("\nBúsqueda '" + texto_busqueda + "' en " + lider["nombre"] + ":")
    if hay_dias:
        print(str(len(dias_encontrados)) + " día(s) encontrado(s):")
        for d in dias_encontrados:
            print(" - " + d["fecha"] + " (" + d["tiempo"] + ")")
    else:
        print("AVISO: no se encontraron días que coincidan con '" + texto_busqueda + "'.")

    mas_calida = ciudades_ordenadas[0]
    mas_fria = ciudades_ordenadas[-1]

    mas_lluviosa = ciudades_ordenadas[0]
    for ficha in ciudades_ordenadas:
        if lluvia_total(ficha) > lluvia_total(mas_lluviosa):
            mas_lluviosa = ficha

    fecha_lluvia_max, mm_lluvia_max = dia_mas_lluvioso(mas_lluviosa)

    print("\nResumen final")
    print(
        "Obtenidas: " + str(len(ciudades_ordenadas))
        + "  |  No encontradas: " + str(no_encontradas)
    )
    print(
        "Más cálida: " + mas_calida["nombre"] + " (" + str(temperatura_media(mas_calida)) + " °C)"
        + "  |  Más fría: " + mas_fria["nombre"] + " (" + str(temperatura_media(mas_fria)) + " °C)"
    )
    print(
        "Más lluviosa: " + mas_lluviosa["nombre"] + " (" + str(lluvia_total(mas_lluviosa)) + " mm)"
        + "  |  Día más lluvioso: " + fecha_lluvia_max + " (" + str(mm_lluvia_max) + " mm)"
    )

    grupos_tiempo = agrupar_por_tiempo(lider)
    for descripcion_estado, lista_fechas in grupos_tiempo.items():
        fechas_texto = ", ".join(lista_fechas)
        print(descripcion_estado + ": " + fechas_texto)


def main():
    """Coordina la entrada de datos, consultas API, informe y gráficos."""
    entrada_extra = input("Añade más ciudades separadas por comas (opcional): ")
    ciudades_extra = normalizar_ciudades(entrada_extra)
    ciudades_a_consultar = combinar_ciudades(CIUDADES_INICIALES, ciudades_extra, MAX_CIUDADES)

    ciudades = []
    no_encontradas = []

    for nombre_ciudad in ciudades_a_consultar:
        datos_ciudad = buscar_ciudad(nombre_ciudad)
        if datos_ciudad is None:
            no_encontradas.append(nombre_ciudad)
            continue

        datos_prevision = descargar_prevision(datos_ciudad["latitude"], datos_ciudad["longitude"])
        if datos_prevision is None:
            no_encontradas.append(nombre_ciudad)
            continue

        ficha = construir_ficha(datos_ciudad, datos_prevision)
        ciudades.append(ficha)

    if len(ciudades) == 0:
        for nombre_fallido in no_encontradas:
            print("AVISO: no se ha podido obtener la previsión de '" + nombre_fallido + "'")
        print("ERROR: no se ha podido obtener ninguna ciudad válida.")
        return

    ciudades_ordenadas = ranking(ciudades)
    lider = ciudades_ordenadas[0]

    texto_filtro = input("Introduce un fragmento de descripción del tiempo a buscar en " + lider["nombre"] + ": ")
    resultado_filtro = buscar_dias(lider, texto_filtro)

    mostrar_informe(ciudades_ordenadas, no_encontradas, texto_filtro, resultado_filtro)
    grafico_comparativo(ciudades_ordenadas)
    grafico_detalle(lider)

    # 6. Mostrar ventanas gráficas al final
    plt.show()


if __name__ == "__main__":
    main()