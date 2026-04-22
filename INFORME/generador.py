from flask import Flask, jsonify
from flask_cors import CORS
import pandas as pd
import json
import glob
import os
import re
import unicodedata

app = Flask(__name__)
CORS(app)

# 1. Mapas de configuración
mapa_regiones = {
    "AMBA": ["RETIRO", "CAPITAL FEDERAL", "LA PLATA", "EZEIZA", "MATANZA"],
    "COSTA": ["MAR DEL PLATA", "BAHIA BLANCA", "NECOCHEA"],
    "CEN": ["CORDOBA", "ROSARIO", "SANTA FE"],
    "CUY": ["MENDOZA", "SAN JUAN", "SAN LUIS"],
    "NEA": ["CHACO", "CORRIENTES", "FORMOSA", "MISIONES"],
    "NOA": ["SALTA", "JUJUY", "TUCUMAN"],
    "PAT": ["NEUQUEN", "CHUBUT", "RIO NEGRO", "SANTA CRUZ"]
}

# 2. Funciones de limpieza (Mantenlas igual)
def normalizar(t):
    if not t: return ""
    t = str(t).lower()
    t = ''.join(c for c in unicodedata.normalize('NFD', t) if unicodedata.category(c) != 'Mn')
    t = t.replace("ñ", "n")
    t = re.sub(r"[^a-z0-9+ ]", " ", t)
    return re.sub(r"\s+", " ", t).strip()

def normalizar_region(valor):
    texto_norm = normalizar(valor)
    if not texto_norm: return "SIN_REGION"
    for region, nombres in mapa_regiones.items():
        for nombre in nombres:
            if normalizar(nombre) in texto_norm:
                return region
    return "SIN_REGION"

# 3. EL ENDPOINT (Aquí procesamos todo al pedir la web)
@app.route('/resumen')
def get_resumen():
    try:
        ruta_carpeta = os.path.join(os.path.dirname(__file__), "archivos")
        archivos = [f for f in glob.glob(os.path.join(ruta_carpeta, "*.xls*")) if "~$" not in f]
        
        if not archivos:
            return jsonify({"error": "No se encontraron archivos en la carpeta /archivos"}), 404

        registros_finales = []
        # Inicializamos el diccionario de regiones
        resumen_regiones = {region: {
            "cargas": {"vc": 0, "actas": 0, "ret": 0},
            "pasajeros": {"vc": 0, "actas": 0, "ret": 0},
            "total": {"vc": 0, "actas": 0, "ret": 0}
        } for region in ["AMBA", "CEN", "CUY", "NEA", "NOA", "PAT", "BA", "COSTA"]}

        for archivo in archivos:
            # Leemos el Excel
            df = pd.read_excel(archivo)
            
            # Limpiamos los nombres de las columnas por si tienen espacios ocultos
            df.columns = df.columns.str.strip()

            for _, fila in df.iterrows():
                # 1. Determinar Tipo (CA o PA) usando la columna 'TRANSPORTE'
                # Según tu archivo, los valores son 'PA' o 'CA'
                tipo = str(fila.get("TRANSPORTE", "")).strip().upper()
                cat = "cargas" if tipo == "CA" else "pasajeros"
                
                # 2. Determinar Región
                val_regional = str(fila.get("REGIONAL", ""))
                reg_norm = normalizar_region(val_regional) # Asegúrate de tener esta función definida
                
                # 3. Determinar Retención
                val_retiene = str(fila.get("RETIENE", "")).strip().upper()
                es_ret = (val_retiene == "SI" or val_retiene == "SÍ")
                
                # 4. Determinar Acta (Si 'ITEMS INFRACCION' no está vacío)
                val_items = str(fila.get("ITEMS INFRACCION", "")).strip().upper()
                tiene_acta = val_items != "" and val_items != "NAN" and val_items != "0" and val_items != "NONE"

                # Guardamos para el conteo general
                registros_finales.append({
                    "transporte": tipo,
                    "retiene": "SI" if es_ret else "NO"
                })

                # Sumamos a la región correspondiente
                if reg_norm in resumen_regiones:
                    # Conteo por categoría (Cargas o Pasajeros)
                    resumen_regiones[reg_norm][cat]["vc"] += 1
                    if tiene_acta: resumen_regiones[reg_norm][cat]["actas"] += 1
                    if es_ret: resumen_regiones[reg_norm][cat]["ret"] += 1
                    
                    # Conteo Total de la región
                    resumen_regiones[reg_norm]["total"]["vc"] += 1
                    if tiene_acta: resumen_regiones[reg_norm]["total"]["actas"] += 1
                    if es_ret: resumen_regiones[reg_norm]["total"]["ret"] += 1

        # Estructura final del JSON
        salida = {
            "resumen_general": {
                "total_vc": len(registros_finales),
                "cargas_vc": sum(1 for r in registros_finales if r["transporte"] == "CA"),
                "pasajeros_vc": sum(1 for r in registros_finales if r["transporte"] == "PA"),
                "retenciones": sum(1 for r in registros_finales if r["retiene"] == "SI")
            },
            "resumen_por_region": resumen_regiones
        }
        return jsonify(salida)

    except Exception as e:
        return jsonify({"error": str(e)}), 500

# =========================================================
# EJECUCIÓN
# =========================================================

if __name__ == "__main__":
    app.run(debug=True, port=5000)

def normalizar_region(valor):
    """Normaliza el valor de REGIONAL y devuelve la región CNRT."""
    if valor is None:
        return "SIN_REGION"

    texto = str(valor).strip()
    texto = texto.replace("–", "-")
    texto = texto.replace("—", "-")
    texto = texto.replace("_", " ")
    texto = re.sub(r"\s*-\s*", " - ", texto)
    texto = re.sub(r"\s+", " ", texto).strip()

    if not texto:
        return "SIN_REGION"

    texto_norm = normalizar(texto)

    # Detectar provincias en el texto
    for provincia, region in provincia_a_region.items():
        if normalizar(provincia) in texto_norm:
            return region

    # Coincidencia exacta primero
    for region, nombres in mapa_regiones.items():
        for nombre in nombres:
            if texto_norm == normalizar(nombre):
                return region

    # Coincidencia parcial flexible
    for region, nombres in mapa_regiones.items():
        for nombre in nombres:
            nombre_norm = normalizar(nombre)
            if nombre_norm and (texto_norm.startswith(nombre_norm) or nombre_norm in texto_norm):
                return region

    # Reglas heurísticas adicionales para variantes
    if any(term in texto_norm for term in [
        "buenos aires",
        "capital federal",
        "la plata",
        "lanus",
        "moron",
        "lomas",
        "vte",
        "avellaneda",
        "quilmes"
    ]):
        return "AMBA"

    if any(term in texto_norm for term in [
        "mar del plata",
        "bahia blanca",
        "costa",
        "atlantica",
        "necochea"
    ]):
        return "COSTA"

    if any(term in texto_norm for term in [
        "cordoba",
        "rosario",
        "santa fe",
        "parana",
        "entre rios",
        "rio cuarto",
        "ging",
        "gendarmeria"
    ]):
        return "CEN"

    if any(term in texto_norm for term in [
        "mendoza",
        "san juan",
        "san luis"
    ]):
        return "CUY"

    if any(term in texto_norm for term in [
        "chaco",
        "corrientes",
        "formosa",
        "misiones"
    ]):
        return "NEA"

    if any(term in texto_norm for term in [
        "jujuy",
        "salta",
        "tucuman",
        "santiago del estero",
        "catamarca",
        "la rioja"
    ]):
        return "NOA"

    if any(term in texto_norm for term in [
        "neuquen",
        "rio negro",
        "chubut",
        "santa cruz",
        "rio grande",
        "tierra del fuego",
        "ushuaia",
        "rio gallegos"
    ]):
        return "PAT"

    return "SIN_REGION"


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
# BUSQUEDA AUTOMATICA DE ARCHIVOS EXCEL Carpeta /Excel
# =========================================================

carpeta_excels = os.path.join(os.path.dirname(__file__), "Excel")

archivos_excel = [
    f for f in glob.glob(os.path.join(carpeta_excels, "*.xls*"))
    if "~$" not in os.path.basename(f)
]

if not archivos_excel:
    print("✗ No se encontraron archivos Excel en /Excel")
    exit()

titulo("DETECCIÓN DE ARCHIVOS FUENTE")
print(f"📁 Archivos detectados: {len(archivos_excel)}\n")
for idx, archivo in enumerate(archivos_excel, 1):
    print(f"   [{idx}] {os.path.basename(archivo)}")
print()



# =========================================================
# PARÁMETROS DE FILTRADO (FECHAS)
# =========================================================

import sys
from datetime import datetime

fecha_desde = None
fecha_hasta = None

# Leer parámetros de línea de comando
if len(sys.argv) > 1:
    fecha_desde = sys.argv[1]
if len(sys.argv) > 2:
    fecha_hasta = sys.argv[2]

# =========================================================
# MODO DE PROCESAMIENTO DE DOMINIOS
# "A": 1 registro por fila (dominios en lista)
# "B": 1 registro por dominio (expansión)
# =========================================================

modo = "A"  # Cambiar a "B" para el modo expansión

subtitulo("CONFIGURACIÓN INICIAL")
print(f"⚙️  MODO DE PROCESAMIENTO: {modo}")
print(f"    [A] = 1 registro por fila (dominios en lista)")
print(f"    [B] = 1 registro por dominio (expansión)\n")

if fecha_desde or fecha_hasta:
    print("📅 FILTRO DE FECHAS:")
    if fecha_desde:
        print(f"    Desde: {fecha_desde}")
    if fecha_hasta:
        print(f"    Hasta: {fecha_hasta}")
else:
    print("📅 FILTRO DE FECHAS: ✗ SIN FILTRO (se procesarán TODOS los datos)")
print()


# =========================================================
# LECTURA DE ARCHIVOS EXCEL
# =========================================================

titulo("LECTURA DE ARCHIVOS FUENTE")

dfs = []
total_filas = 0

for idx, archivo in enumerate(archivos_excel, 1):
    if "~$" in archivo:
        continue

    nombre_archivo = os.path.basename(archivo)
    print(f"   [{idx}] Procesando: {nombre_archivo}")

    try:
        if archivo.lower().endswith(".xls"):
            df_temp = pd.read_excel(archivo, engine="xlrd")
        else:
            df_temp = pd.read_excel(archivo, engine="openpyxl", header=0)

        df_temp = df_temp.loc[:, ~df_temp.columns.duplicated()]
        df_temp = df_temp.dropna(how="all")

        filas = df_temp.shape[0]
        print(f"       ✓ {filas:,} filas leídas")

        total_filas += filas
        dfs.append(df_temp)

    except Exception as e:
        print(f"       ✗ ERROR: {str(e)[:80]}")

if not dfs:
    print("\n✗ No se pudo leer ningún archivo. Abortando...")
    exit()

df = pd.concat(dfs, ignore_index=True)
print(f"\n   📊 TOTAL ACUMULADO: {total_filas:,} filas")
print(f"   📊 TOTAL CONSOLIDADO: {df.shape[0]:,} filas\n")


# =========================================================
# NORMALIZACIÓN DE COLUMNAS Y ESTRUCTURA
# =========================================================

df.columns = df.columns.str.strip().str.upper()
df = df.loc[:, ~df.columns.duplicated()]

df["DOMINIO"] = df["DOMINIO"].fillna("").astype(str).str.strip().str.upper()
df["DOMINIO2"] = df["DOMINIO2"].fillna("").astype(str).str.strip().str.upper()
df["DOMINIO3"] = df["DOMINIO3"].fillna("").astype(str).str.strip().str.upper()
df["REGIONAL"] = df["REGIONAL"].fillna("").astype(str).str.strip().str.upper()
df["TRANSPORTE"] = df["TRANSPORTE"].fillna("").astype(str).str.strip().str.upper()
df["FECHA"] = df["FECHA"].fillna("").astype(str).str.strip()
df["HORA"] = df["HORA"].fillna("").astype(str).str.strip()
df["ACTA OBS"] = df["ACTA OBS"].fillna("").astype(str).str.strip()
df["RETIENE"] = df["RETIENE"].fillna("").astype(str).str.strip().str.upper()
df["ITEMS INFRACCION"] = df["ITEMS INFRACCION"].fillna("").astype(str).str.strip()

df["REGIONAL"] = df["REGIONAL"].apply(lambda x: ''.join(c for c in unicodedata.normalize('NFD', x) if unicodedata.category(c) != 'Mn'))

# Limpieza adicional: reemplazar guiones raros y normalizar espacios
df["REGIONAL"] = df["REGIONAL"].str.replace("–", "-").str.replace("—", "-").str.replace("_", " ")
df["REGIONAL"] = df["REGIONAL"].apply(lambda x: re.sub(r"\s+", " ", x).strip())

df["REGION_NORMALIZADA"] = df["REGIONAL"].apply(normalizar_region)

# Limpiar REGION_NORMALIZADA
df["REGION_NORMALIZADA"] = df["REGION_NORMALIZADA"].str.strip().str.upper()

sin_region_count = int((df["REGION_NORMALIZADA"] == "SIN_REGION").sum())
print(f"🔎 Registros sin región mapeada: {sin_region_count:,}")
if sin_region_count > 0:
    print("    Ejemplos de regionales no mapeadas:")
    for reg in sorted(set(df.loc[df["REGION_NORMALIZADA"] == "SIN_REGION", "REGIONAL"]))[:20]:
        print(f"      • {reg}")

# Validación de consistencia en agrupamiento
df_valid = df[df["REGION_NORMALIZADA"] != "SIN_REGION"]
total_valid = len(df_valid)
total_groupby = df_valid.groupby("REGION_NORMALIZADA").size().sum()

print(f"✅ Validación de agrupamiento:")
print(f"    Registros válidos: {total_valid:,}")
print(f"    Suma del groupby: {total_groupby:,}")

if total_valid == total_groupby:
    print("    ✓ Consistencia perfecta: la suma coincide.")
else:
    print("    ✗ Inconsistencia detectada!")
    print(f"    Diferencia: {abs(total_valid - total_groupby)}")
    
    # Mostrar valores únicos problemáticos
    print("    Valores únicos problemáticos en REGION_NORMALIZADA:")
    problematicos = df_valid["REGION_NORMALIZADA"].unique()
    for val in sorted(problematicos):
        count = (df_valid["REGION_NORMALIZADA"] == val).sum()
        print(f"      • {val}: {count} registros")
    
    # Detectar registros que no entran en el groupby (si hay NaN o algo)
    print("    Registros que no entran en groupby:")
    groupby_keys = set(df_valid.groupby("REGION_NORMALIZADA").groups.keys())
    all_keys = set(df_valid["REGION_NORMALIZADA"].dropna().unique())
    missing = all_keys - groupby_keys
    if missing:
        for key in sorted(missing):
            count = (df_valid["REGION_NORMALIZADA"] == key).sum()
            print(f"      • {key}: {count} registros")
    else:
        print("      Ninguno detectado.")

print("Valores únicos en REGION_NORMALIZADA:")
for val in sorted(df["REGION_NORMALIZADA"].unique()):
    count = (df["REGION_NORMALIZADA"] == val).sum()
    print(f"  {val}: {count}")

subtitulo("ESTRUCTURA DE DATOS")
print(f"📋 COLUMNAS DISPONIBLES ({len(df.columns)}):\n")
for col in df.columns:
    print(f"    • {col}")
print()


# =========================================================
# APLICAR FILTRO DE FECHAS (OPCIONAL)
# =========================================================

if fecha_desde or fecha_hasta:
    try:
        if fecha_desde:
            fecha_desde_dt = pd.to_datetime(fecha_desde, format="%Y-%m-%d")
        else:
            fecha_desde_dt = pd.to_datetime("1900-01-01")

        if fecha_hasta:
            fecha_hasta_dt = pd.to_datetime(fecha_hasta, format="%Y-%m-%d")
        else:
            fecha_hasta_dt = pd.to_datetime("2099-12-31")

        df["FECHA_TEMP"] = pd.to_datetime(df["FECHA"], format="%Y-%m-%d", errors="coerce")

        df_original_rows = df.shape[0]
        df = df[(df["FECHA_TEMP"] >= fecha_desde_dt) & (df["FECHA_TEMP"] <= fecha_hasta_dt)]
        df = df.drop("FECHA_TEMP", axis=1)

        print(f"🔍 Filtro de fechas aplicado: {df_original_rows:,} → {df.shape[0]:,} registros\n")

    except Exception as e:
        print(f"⚠️  Error al aplicar filtro de fechas: {e}\n")

print(f"✓ DF listo para procesamiento: {df.shape[0]:,} filas\n")


# =========================================================
# LISTA DE REGIONES VÁLIDAS
# =========================================================
regiones_validas = list(mapa_regiones.keys())

# =========================================================
# PROCESAMIENTO DE REGISTROS
# =========================================================

registros = []
detalles_incidencias = []

total_cargas = 0
total_pasajeros = 0
total_retenciones = 0
total_dominios = 0

incidencias_alcoholemia = 0
incidencias_sustancias = 0

retenciones_alcoholemia = 0
retenciones_sustancias = 0

for _, fila in df.iterrows():

    fecha = str(fila.get("FECHA", ""))[:10]
    hora = str(fila.get("HORA", ""))

    regional_original = str(fila.get("REGIONAL", "")).strip()
    lugar = str(fila.get("LUGAR", "")).strip()

    # NORMALIZACIÓN DE REGIONAL
    regional = str(fila.get("REGION_NORMALIZADA", "SIN_REGION")).upper().strip()
    if regional == "SIN_REGION":
        # Mantener el valor original para debug si la región no se pudo mapear
        regional = "SIN_REGION"
    # Nota: No se ignora aquí, se procesan todas las filas para generar registros

    acta = str(fila.get("ACTA OBS", "")).strip()
    retiene = str(fila.get("RETIENE", "")).upper().strip()
    items_infraccion = str(fila.get("ITEMS INFRACCION", "")).strip()

    latitud = convertir_dms_a_decimal(fila.get("LATITUD"))
    longitud = convertir_dms_a_decimal(fila.get("LONGITUD"))

    # NORMALIZACIÓN CLAVE
    transporte = str(fila.get("TRANSPORTE", "")).strip().upper()

    articulo_filtrado = elegir_articulo(transporte, items_infraccion)

    tipo_incidencia, fuente = detectar_incidencia(fila)

    # PROCESAMIENTO DE DOMINIOS: Mantener como lista, orden y posibles duplicados
    dominios_lista = [
        str(fila.get("DOMINIO", "")).strip().upper(),
        str(fila.get("DOMINIO2", "")).strip().upper(),
        str(fila.get("DOMINIO3", "")).strip().upper(),
    ]

    # Filtrar valores vacíos, NaN y strings "nan"
    dominios_validos = [
        d for d in dominios_lista
        if d and d not in ["", "NAN"]
    ]

    total_dominios += len(dominios_validos)

    es_retencion = retiene in ["SI", "SÍ"]

    # CONTADOR DE RETENCIONES (una vez por fila)
    if es_retencion:
        total_retenciones += 1

    # CONTADOR DE CARGAS Y PASAJEROS (depende del modo)
    if modo == "A":
        # Modo A: 1 por fila
        if transporte == "CA":
            total_cargas += 1
        elif transporte == "PA":
            total_pasajeros += 1
    elif modo == "B":
        # Modo B: por cantidad de dominios
        if transporte == "CA":
            total_cargas += len(dominios_validos)
        elif transporte == "PA":
            total_pasajeros += len(dominios_validos)

    # =========================
    # GENERACIÓN DE REGISTROS SEGÚN MODO
    # =========================

    if modo == "A":
        # Modo A: 1 registro por fila, dominios en lista
        registros.append({
            "fecha": fecha,
            "hora": hora,
            "regional": regional,
            "lugar": lugar,
            "dominios": dominios_validos,  # Lista de dominios
            "transporte": transporte,
            "items": items_infraccion,
            "articulo": articulo_filtrado,
            "retiene": retiene,
            "incidencia": tipo_incidencia,
            "lat": latitud,
            "lon": longitud
        })

        # INCIDENCIAS (una por fila en modo A)
        if tipo_incidencia:
            detalles_incidencias.append({
                "fecha": fecha,
                "regional": regional,
                "lugar": lugar,
                "dominios": dominios_validos,  # Lista de dominios
                "latitud": latitud,
                "longitud": longitud,
                "tipo": tipo_incidencia,
                "fuente": fuente,
                "acta_obs": acta,
                "retiene": es_retencion
            })

    elif modo == "B":
        # Modo B: 1 registro por dominio (como antes, pero sin set)
        for dominio in dominios_validos:
            registros.append({
                "fecha": fecha,
                "hora": hora,
                "regional": regional,
                "lugar": lugar,
                "dominio": dominio,  # Un dominio por registro
                "transporte": transporte,
                "items": items_infraccion,
                "articulo": articulo_filtrado,
                "retiene": retiene,
                "incidencia": tipo_incidencia,
                "lat": latitud,
                "lon": longitud
            })

            # INCIDENCIAS (una por dominio en modo B)
            if tipo_incidencia:
                detalles_incidencias.append({
                    "fecha": fecha,
                    "regional": regional,
                    "lugar": lugar,
                    "dominio": dominio,  # Un dominio por incidencia
                    "latitud": latitud,
                    "longitud": longitud,
                    "tipo": tipo_incidencia,
                    "fuente": fuente,
                    "acta_obs": acta,
                    "retiene": es_retencion
                })

    # CONTADORES DE INCIDENCIAS (fuera del loop de dominios, una vez por fila)
    if tipo_incidencia:
        if tipo_incidencia == "ALCOHOLEMIA":
            incidencias_alcoholemia += 1
            if es_retencion:
                retenciones_alcoholemia += 1
        elif tipo_incidencia == "SUSTANCIA":
            incidencias_sustancias += 1
            if es_retencion:
                retenciones_sustancias += 1


# =========================================================
# CALCULO DE MÉTRICAS POR REGIÓN
# =========================================================

from collections import defaultdict

regiones_detectadas = set()
regiones_no_mapeadas = set()

regiones = {region: {
    "cargas": {"vc": 0, "actas": 0, "ret": 0},
    "pasajeros": {"vc": 0, "actas": 0, "ret": 0},
    "total": {"vc": 0, "actas": 0, "ret": 0}
} for region in regiones_validas}

for r in registros:
    reg = r.get("regional", "").strip().upper()
    if not reg:
        continue

    if reg not in regiones_validas:
        regiones_no_mapeadas.add(reg)
        continue

    regiones_detectadas.add(reg)

    transporte = r.get("transporte", "").strip().upper()
    articulo = r.get("articulo", "").strip()
    retiene = r.get("retiene", "").strip().upper()

    if transporte == "CA":
        t = "cargas"
    elif transporte == "PA":
        t = "pasajeros"
    else:
        continue

    regiones[reg][t]["vc"] += 1
    if articulo:
        regiones[reg][t]["actas"] += 1
    if retiene == "SI":
        regiones[reg][t]["ret"] += 1

    regiones[reg]["total"]["vc"] += 1
    if articulo:
        regiones[reg]["total"]["actas"] += 1
    if retiene == "SI":
        regiones[reg]["total"]["ret"] += 1


# =========================================================
# CALCULO TOTALES Y PORCENTAJES
# =========================================================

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
        "total_cargas": total_cargas,
        "total_pasajeros": total_pasajeros,
        "total_retenciones": total_retenciones,
        "registros_con_incidencia": len(detalles_incidencias),
        "fecha_generacion": pd.Timestamp.now().isoformat()
    },
    "actas": {
        "total": sum(1 for r in registros if r.get("articulo")),
        "cargas": sum(1 for r in registros if r.get("transporte") == "CA" and r.get("articulo")),
        "pasajeros": sum(1 for r in registros if r.get("transporte") == "PA" and r.get("articulo"))
    },
    "retenciones": {
        "total": total_retenciones,
        "cargas": sum(1 for r in registros if r.get("transporte") == "CA" and r.get("retiene") == "SI"),
        "pasajeros": sum(1 for r in registros if r.get("transporte") == "PA" and r.get("retiene") == "SI")
    },
    "regiones": regiones
}

# =========================================================
# GUARDAR datos.json
# =========================================================

datos_json_path = os.path.join(os.path.dirname(__file__), "datos.json")

with open(datos_json_path, "w", encoding="utf-8") as f:
    json.dump(salida, f, indent=2, ensure_ascii=False)

# =========================================================
# BLOQUE A: RESUMEN GENERAL
# =========================================================

titulo("RESUMEN GENERAL DE PROCESAMIENTO")

print(f"⚙️  MODO DE PROCESAMIENTO: {modo}\n")
print(f"📊 DATOS PROCESADOS:")
print(f"    • Filas Excel: {df.shape[0]:,}")
print(f"    • Registros generados: {len(registros):,}")
print(f"    • Dominios válidos totales: {total_dominios:,}\n")

print(f"🚗 VEHÍCULOS CONTROLADOS:")
print(f"    • Total VC: {total_vehiculos:,}")
print(f"    • Cargas: {total_cargas:,} ({porc_cargas}%)")
print(f"    • Pasajeros: {total_pasajeros:,} ({porc_pasajeros}%)\n")

print(f"📝 ACTAS:")
print(f"    • Total actas: {salida['actas']['total']}")
print(f"    • Cargas: {salida['actas']['cargas']}")
print(f"    • Pasajeros: {salida['actas']['pasajeros']}\n")

print(f"🛑 RETENCIONES:")
print(f"    • Total retenciones: {total_retenciones}")
print(f"    • Cargas: {salida['retenciones']['cargas']}")
print(f"    • Pasajeros: {salida['retenciones']['pasajeros']}\n")

print(f"⚠️  INCIDENCIAS CRÍTICAS:")
print(f"    • Alcoholemia positiva: {incidencias_alcoholemia}")
print(f"    • Sustancias positivas: {incidencias_sustancias}")
print(f"    • Registros con incidencia: {len(detalles_incidencias)}\n")

# =========================================================
# BLOQUE B: DEBUG PROCESAMIENTO
# =========================================================

subtitulo("DEBUG PROCESAMIENTO")

regionales_en_registros = sorted(set(r.get('regional', '') for r in registros if r.get('regional')))
transportes_en_registros = sorted(set(r.get('transporte', '') for r in registros if r.get('transporte')))

print(f"📍 Regionales presentes:")
if regionales_en_registros:
    for reg in regionales_en_registros:
        count = sum(1 for r in registros if r.get('regional') == reg)
        print(f"    • {reg:5} → {count:,} registros")
else:
    print("    ✗ Ninguna región detectada")

print(f"\n🚗 Tipos de transporte presentes:")
if transportes_en_registros:
    for transp in transportes_en_registros:
        count = sum(1 for r in registros if r.get('transporte') == transp)
        print(f"    • {transp:5} → {count:,} registros")
else:
    print("    ✗ Ningún tipo de transporte detectado")
print()

# =========================================================
# BLOQUE C: RESUMEN POR REGIÓN
# =========================================================

titulo("RESUMEN POR REGIÓN")

for region in sorted(regiones_detectadas):
    r = regiones[region]
    total_vc = r["total"]["vc"]
    total_actas = r["total"]["actas"]
    total_ret = r["total"]["ret"]
    
    print(f"📍 {region.upper()}")
    print(f"    Total    → VC: {total_vc:,} | Actas: {total_actas:,} | Ret: {total_ret:,}")
    print(f"    Cargas   → VC: {r['cargas']['vc']:,} | Actas: {r['cargas']['actas']:,} | Ret: {r['cargas']['ret']:,}")
    print(f"    Pasajeros→ VC: {r['pasajeros']['vc']:,} | Actas: {r['pasajeros']['actas']:,} | Ret: {r['pasajeros']['ret']:,}\n")

# =========================================================
# BLOQUE D: CONTROL DE CONSISTENCIA
# =========================================================

subtitulo("CONTROL DE CONSISTENCIA")

suma_vc_regiones = sum(regiones[r]["total"]["vc"] for r in regiones_detectadas)
total_registros_validos = len([r for r in registros if r.get('regional') in regiones_validas])

print(f"Validación de registros:")
print(f"    • Total registros con regional válida: {total_registros_validos:,}")
print(f"    • Suma VC por regiones: {suma_vc_regiones:,}")

if suma_vc_regiones == total_registros_validos:
    print(f"    ✅ OK - Los datos son consistentes\n")
else:
    print(f"    ⚠️  ERROR - Discrepancia detectada ({total_registros_validos:,} vs {suma_vc_regiones:,})\n")

# =========================================================
# BLOQUE E: REGIONES NO MAPEADAS
# =========================================================

if regiones_no_mapeadas:
    subtitulo("REGIONES NO MAPEADAS (POSIBLES VALORES INVÁLIDOS)")
    print("⚠️  Las siguientes regiones fueron encontradas pero no están en el mapa de normalización:\n")
    for reg in sorted(regiones_no_mapeadas):
        count = len([r for r in registros if r.get('regional') == reg])
        print(f"    ⊘ {reg:20} → {count:,} registros ignorados")
    print()

# =========================================================
# RESUMEN FINAL
# =========================================================

titulo("RESUMEN FINAL")

print(f"✅ Archivo generado exitosamente\n")
print(f"📁 Ubicación: {datos_json_path}\n")

if fecha_desde or fecha_hasta:
    print(f"🕐 Período de datos:")
    if fecha_desde:
        print(f"    Desde: {fecha_desde}")
    if fecha_hasta:
        print(f"    Hasta: {fecha_hasta}\n")

print(f"📊 RESUMEN CONSOLIDADO:")
print(f"    • Vehículos Controlados: {total_vehiculos:,}")
print(f"      - Cargas: {total_cargas:,} ({porc_cargas}%)")
print(f"      - Pasajeros: {total_pasajeros:,} ({porc_pasajeros}%)")
print(f"    • Actas: {salida['actas']['total']}")
print(f"    • Retenciones: {total_retenciones}")
print(f"    • Incidencias Alcoholemia: {incidencias_alcoholemia}")
print(f"    • Incidencias Sustancias: {incidencias_sustancias}")
print(f"    • Registros Generados: {len(registros):,}\n")
print(f"🕐 Timestamp: {salida['metadata']['fecha_generacion']}\n")