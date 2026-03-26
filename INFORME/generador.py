# =========================================================
# IMPORTACIONES
# =========================================================

import pandas as pd
import json
import glob
import os
import re
import unicodedata


# =========================================================
# FUNCION: NORMALIZAR TEXTO
# Elimina tildes, convierte a minúsculas y limpia caracteres
# =========================================================

def normalizar(t):

    if not t:
        return ""

    t = str(t).lower()

    t = ''.join(
        c for c in unicodedata.normalize('NFD', t)
        if unicodedata.category(c) != 'Mn'
    )

    t = t.replace("ñ", "n")

    t = re.sub(r"[^a-z0-9+ ]", " ", t)

    t = re.sub(r"\s+", " ", t).strip()

    return t


# =========================================================
# FUNCION: CONVERTIR COORDENADAS DMS → DECIMAL
# Convierte coordenadas tipo:
# 34°12'45"S  → -34.2125
# =========================================================

def convertir_dms_a_decimal(coordenada):

    if not coordenada or pd.isna(coordenada):
        return None

    try:

        coord_str = str(coordenada).strip()

        patron = r"(\d+)[º°](\d+)['\'](\d+(?:\.\d+)?)[\"″]([NSEW])"

        match = re.search(patron, coord_str)

        if not match:
            return None

        grados = float(match.group(1))
        minutos = float(match.group(2))
        segundos = float(match.group(3))
        direccion = match.group(4).upper()

        decimal = grados + (minutos / 60) + (segundos / 3600)

        if direccion in ['S', 'W']:
            decimal = -decimal

        return round(decimal, 6)

    except:
        return None


# =========================================================
# FUNCION: DETECTAR INCIDENCIAS
# Busca alcoholemia positiva o sustancias
# =========================================================

def detectar_incidencia(fila):

    # ---- ALCOHOLEMIA ----

    for col in ["ALCOHOLEMIA CHOFER 1",
                "ALCOHOLEMIA CHOFER 2",
                "ALCOHOLEMIA CHOFER 3"]:

        if col not in fila:
            continue

        v = str(fila[col]).upper().strip()

        if v and any(x in v for x in ["POS", "POSITIVO", "+"]):

            try:
                val = float(v.replace(",", "."))

                if val > 0:
                    return "ALCOHOLEMIA", col

            except:
                return "ALCOHOLEMIA", col

    # ---- SUSTANCIAS ----

    for col in ["SUSTANCIAS CHOFER 1",
                "SUSTANCIAS CHOFER 2",
                "SUSTANCIAS CHOFER 3"]:

        if col not in fila:
            continue

        v = str(fila[col]).upper().strip()

        if v and any(x in v for x in ["POS", "POSITIVO", "+"]):
            return "SUSTANCIA", col

    # ---- BUSQUEDA EN OBSERVACIONES ----

    obs = str(fila.get("ACTA OBS", "")).upper()

    t = normalizar(obs)

    if any(x in t for x in [
        "sustancia positiva",
        "test droga positivo",
        "positivo sustancia"
    ]):
        return "SUSTANCIA", "ACTA OBS"

    if any(x in t for x in [
        "alcohol positivo",
        "alcoholimetro"
    ]):
        return "ALCOHOLEMIA", "ACTA OBS"

    return None, None

# =========================================================
# FILTRO ARTICULOS 108 / 110 SEGUN TRANSPORTE
# =========================================================

def elegir_articulo(transporte, items):

    t = str(transporte).lower()
    infr = str(items)

    tiene108 = "108" in infr
    tiene110 = "110" in infr

    if "carg" in t:
        if tiene108:
            return "108"
        if tiene110:
            return "110"

    if "pasaj" in t:
        if tiene110:
            return "110"
        if tiene108:
            return "108"

    if tiene108:
        return "108"

    if tiene110:
        return "110"

    return ""


# =========================================================
# BUSQUEDA AUTOMATICA DE ARCHIVOS EXCEL
# Carpeta /Excel
# =========================================================

carpeta_excels = os.path.join(os.path.dirname(__file__), "Excel")

archivos_excel = [
    f for f in glob.glob(os.path.join(carpeta_excels, "*.xls*"))
    if "~$" not in os.path.basename(f)
]


if not archivos_excel:

    print("✗ No se encontraron archivos Excel en /Excel")
    exit()

print("Archivos detectados:", len(archivos_excel))

for a in archivos_excel:
    print(" -", a)


# =========================================================
# LECTURA DE ARCHIVOS EXCEL
# =========================================================

dfs = []

total_filas = 0

for archivo in archivos_excel:

    if "~$" in archivo:
        print("Ignorado:", archivo)
        continue

    try:

        print("\nLeyendo:", archivo)

        # =========================
        # DETECTAR TIPO DE EXCEL
        # =========================

        if archivo.lower().endswith(".xls"):
            df_temp = pd.read_excel(archivo, engine="xlrd")
        else:
            df_temp = pd.read_excel(
                archivo,
                engine="openpyxl",
                header=0,
            )

        df_temp = df_temp.loc[:, ~df_temp.columns.duplicated()]
        df_temp = df_temp.dropna(how="all")

        filas = df_temp.shape[0]

        print("Filas:", filas)

        total_filas += filas

        dfs.append(df_temp)

    except Exception as e:

        print("ERROR LEYENDO")
        print(archivo)
        print(e)
        print("-----------")

print("\nTOTAL ACUMULADO:", total_filas)

if not dfs:
    print("No se pudo leer")
    exit()

df = pd.concat(dfs, ignore_index=True)

print("TOTAL FINAL DF:", df.shape[0])


# =========================================================
# NORMALIZACION DE COLUMNAS
# =========================================================

df.columns = df.columns.str.strip().str.upper()
df = df.loc[:, ~df.columns.duplicated()]

print("\nCOLUMNAS:")
for c in df.columns:
    print("-", c)

# =========================================================
# PROCESAMIENTO DE REGISTROS
# =========================================================

registros = []
detalles_incidencias = []

total_cargas = 0
total_pasajeros = 0
total_retenciones = 0

incidencias_alcoholemia = 0
incidencias_sustancias = 0

retenciones_alcoholemia = 0
retenciones_sustancias = 0


for _, fila in df.iterrows():

    fecha = str(fila.get("FECHA", ""))[:10]
    hora = str(fila.get("HORA", ""))

    regional = str(fila.get("REGIONAL", "")).upper().strip()
    lugar = str(fila.get("LUGAR", "")).strip()

    acta = str(fila.get("ACTA OBS", "")).strip()
    retiene = str(fila.get("RETIENE", "")).upper().strip()
    items_infraccion = str(fila.get("ITEMS INFRACCION", "")).strip()

    latitud = convertir_dms_a_decimal(fila.get("LATITUD"))
    longitud = convertir_dms_a_decimal(fila.get("LONGITUD"))

    transporte = str(fila.get("TRANSPORTE", ""))
    texto_transporte = transporte.lower()

    articulo_filtrado = elegir_articulo(transporte, items_infraccion)

    tipo_incidencia, fuente = detectar_incidencia(fila)

    dominios = {
        str(fila.get("DOMINIO", "")).strip(),
        str(fila.get("DOMINIO2", "")).strip(),
        str(fila.get("DOMINIO3", "")).strip(),
    }

    dominios_validos = [
        d for d in dominios
        if d and d.lower() != "nan"
    ]

    es_retencion = retiene in ["SI", "SÍ"]

    # CONTADORES (una sola vez por fila)

    if "carg" in texto_transporte:
        total_cargas += 1

    if "pasaj" in texto_transporte:
        total_pasajeros += 1

    if es_retencion:
        total_retenciones += 1

    # REGISTROS (uno por dominio válido)

    for dominio in dominios_validos:

        registros.append({
            "fecha": fecha,
            "hora": hora,
            "regional": regional,
            "lugar": lugar,
            "dominio": dominio,
            "transporte": transporte,
            "items": items_infraccion,
            "articulo": articulo_filtrado,
            "retiene": retiene,
            "incidencia": tipo_incidencia,
            "lat": latitud,
            "lon": longitud
        })

        # =====================
        # INCIDENCIAS
        # =====================

        if tipo_incidencia:

            detalles_incidencias.append({

                "fecha": fecha,
                "regional": regional,
                "lugar": lugar,
                "dominio": dominio,

                "latitud": latitud,
                "longitud": longitud,

                "tipo": tipo_incidencia,
                "fuente": fuente,
                "acta_obs": acta,

                "retiene": es_retencion
            })

            if tipo_incidencia == "ALCOHOLEMIA":

                incidencias_alcoholemia += 1

                if es_retencion:
                    retenciones_alcoholemia += 1

            elif tipo_incidencia == "SUSTANCIA":

                incidencias_sustancias += 1

                if es_retencion:
                    retenciones_sustancias += 1


        # =====================
        # INCIDENCIAS
        # =====================

        if tipo_incidencia:

            detalle = {
                "fecha": fecha,
                "regional": regional,
                "lugar": lugar,
                "dominio": dominio,
                "latitud": latitud,
                "longitud": longitud,
                "tipo": tipo_incidencia,
                "fuente": fuente,
                "acta_obs": acta,
                "retiene": es_retencion
            }

            detalles_incidencias.append(detalle)

            if tipo_incidencia == "ALCOHOLEMIA":

                incidencias_alcoholemia += 1

                if es_retencion:
                    retenciones_alcoholemia += 1

            elif tipo_incidencia == "SUSTANCIA":

                incidencias_sustancias += 1

                if es_retencion:
                    retenciones_sustancias += 1
# =========================================================
# DEBUG FINAL (ESTO ES LO IMPORTANTE)
# =========================================================

print("\nFILAS EXCEL:", df.shape[0])
print("TOTAL REGISTROS GENERADOS:", len(registros))
print("TOTAL CARGAS:", total_cargas)
print("TOTAL PASAJEROS:", total_pasajeros)

# =========================
# CALCULO TOTALES
# =========================

total_vehiculos = len(registros)

porc_cargas = 0
porc_pasajeros = 0

if total_vehiculos > 0:

    porc_cargas = round(total_cargas / total_vehiculos * 100, 2)

    porc_pasajeros = round(total_pasajeros / total_vehiculos * 100, 2)

# =========================================================
# GENERACION DEL ARCHIVO JSON
# =========================================================

salida = {

    "registros": registros,

    "incidencias": {

        "alcoholemia_positiva": incidencias_alcoholemia,

        "sustancias_positivas": incidencias_sustancias,

        "retenciones_alcoholemia": retenciones_alcoholemia,

        "retenciones_sustancias": retenciones_sustancias

    },

    "detalle_incidencias": detalles_incidencias,

    "metadata": {

        "total_registros": len(registros),

        "registros_con_incidencia": len(detalles_incidencias),

        "fecha_generacion": pd.Timestamp.now().isoformat()

    }

}


# =========================================================
# GUARDAR datos.json
# =========================================================

datos_json_path = os.path.join(os.path.dirname(__file__), "datos.json")

with open(datos_json_path, "w", encoding="utf-8") as f:

    json.dump(salida, f, indent=2, ensure_ascii=False)


# =========================================================
# MENSAJE FINAL
# =========================================================

print("\n" + "=" * 60)

print("✓ datos.json generado exitosamente")

print(f"Archivo: {datos_json_path}")

print("=" * 60)