import pathlib

script = r'''import pandas as pd
import json
from pathlib import Path

def leer_excel_cnrt(ruta):
    # Los XLS de CNRT son tablas HTML
    tablas = pd.read_html(ruta)
    df = tablas[0]

    # Normalizar columnas importantes
    df["INT"] = pd.to_numeric(df["INT"], errors="coerce").fillna(0)
    df["TRANSP DISP"] = df["TRANSP DISP"].astype(str).str.strip().str[:2]
    df["RETIENE"] = df["RETIENE"].astype(str)

    return df


def procesar_region(archivo):
    df = leer_excel_cnrt(archivo)

    region = Path(archivo).stem

    total = len(df)

    actas = int((df["INT"] > 0).sum())

    retenciones = int(df["RETIENE"].str.strip().replace("nan","").ne("").sum())

    pa = df[df["TRANSP DISP"] == "PA"]
    ca = df[df["TRANSP DISP"] == "CA"]

    data = {
        "region": region,
        "vehiculos_controlados": total,
        "actas": actas,
        "retenciones": retenciones,

        "pasajeros": {
            "vc": len(pa),
            "actas": int((pa["INT"] > 0).sum()),
            "retenciones": int(pa["RETIENE"].str.strip().replace("nan","").ne("").sum())
        },

        "cargas": {
            "vc": len(ca),
            "actas": int((ca["INT"] > 0).sum()),
            "retenciones": int(ca["RETIENE"].str.strip().replace("nan","").ne("").sum())
        }
    }

    return data


def procesar_todos(directorio="Excel"):
    resultados = []
    total_nacional = {
        "vehiculos_controlados": 0,
        "actas": 0,
        "retenciones": 0,
        "pasajeros": {"vc":0, "actas":0, "retenciones":0},
        "cargas": {"vc":0, "actas":0, "retenciones":0}
    }

    for archivo in Path(directorio).glob("*.xls"):
        r = procesar_region(archivo)
        resultados.append(r)

        total_nacional["vehiculos_controlados"] += r["vehiculos_controlados"]
        total_nacional["actas"] += r["actas"]
        total_nacional["retenciones"] += r["retenciones"]

        for t in ["pasajeros","cargas"]:
            total_nacional[t]["vc"] += r[t]["vc"]
            total_nacional[t]["actas"] += r[t]["actas"]
            total_nacional[t]["retenciones"] += r[t]["retenciones"]


    salida = {
        "nacional": total_nacional,
        "regiones": resultados
    }

    with open("datos.json","w",encoding="utf-8") as f:
        json.dump(salida,f,indent=4,ensure_ascii=False)

    print("Archivo datos.json generado correctamente")


if __name__ == "__main__":
    procesar_todos()
'''

pathlib.Path("/mnt/data/generar_informe_cnrt.py").write_text(script, encoding="utf-8")

print("Script creado")
