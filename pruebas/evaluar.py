"""Evalúa los avisos sintéticos contra una instancia local de la API."""

import argparse
import csv
import hashlib
import json
import os
import time
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen


def solicitar(puerto, clave, metodo, ruta, datos=None):
    cuerpo = None if datos is None else json.dumps(datos).encode("utf-8")
    peticion = Request(f"http://127.0.0.1:{puerto}{ruta}", data=cuerpo, method=metodo,
                       headers={"Content-Type": "application/json", "X-Clave-Demo": clave})
    try:
        with urlopen(peticion, timeout=130) as respuesta:
            return respuesta.status, json.load(respuesta)
    except HTTPError as error:
        with error:
            contenido = error.read()
            return error.code, json.loads(contenido) if contenido else {}


def evaluar(puerto, claves, caso):
    clave = claves[caso["tenant"]]
    estado, alta = solicitar(puerto, clave, "POST", "/api/avisos", {
        "descripcion": caso["descripcion"], "codigoActivo": caso["activo"] or None
    })
    if estado != 201:
        raise RuntimeError(f"No se pudo registrar el caso {caso['id']} (HTTP {estado}).")

    ruta = f"/api/avisos/{alta['id']}"
    inicio = time.monotonic()
    estado, respuesta = solicitar(puerto, clave, "POST", ruta + "/analizar")
    latencia = round((time.monotonic() - inicio) * 1000)
    estado_consulta, consulta = solicitar(puerto, clave, "GET", ruta)
    if estado_consulta != 200:
        raise RuntimeError(f"No se pudo consultar el caso {caso['id']} (HTTP {estado_consulta}).")

    analisis = consulta.get("analisis") or {}
    orden = consulta.get("orden") or {}
    salida_esperada = caso["borrador"] == "si"
    return {
        "id": caso["id"], "http": estado, "error": respuesta.get("error"),
        "latenciaTotalMs": latencia, "trazabilidad": consulta.get("trazabilidad"),
        "esperado": caso, "analisis": analisis, "estadoOrden": orden.get("estado"),
        "coincidencias": {
            "categoria": analisis.get("category") == caso["categoria"],
            "prioridad": None if caso.get("revision") == "pendiente" else analisis.get("suggestedPriority") == caso["prioridad"],
            "impacto": analisis.get("productionImpact") == caso["impacto"],
            "flujo": (estado == 200 and orden.get("estado") == "Borrador") if salida_esperada
            else (estado == 422 and bool(analisis) and not orden)
        }
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--puerto", type=int, default=5282)
    parser.add_argument("--salida", required=True, type=Path)
    parser.add_argument("--dataset", type=Path, default=Path(__file__).resolve().parents[1] / "samples" / "evaluacion-p1.csv")
    parser.add_argument("--max-casos", type=int)
    parser.add_argument("--pausa", type=float, default=0)
    args = parser.parse_args()
    if args.max_casos is not None and args.max_casos < 1:
        parser.error("--max-casos debe ser positivo.")
    if args.pausa < 0:
        parser.error("--pausa no puede ser negativa.")
    claves = {"DEMO-METAL": os.environ["EVAL_CLAVE_METAL"], "DEMO-OTRO": os.environ["EVAL_CLAVE_OTRO"]}
    conjunto = args.dataset
    with conjunto.open(encoding="utf-8", newline="") as archivo:
        casos = list(csv.DictReader(archivo, delimiter=";"))
    if args.max_casos is not None:
        casos = casos[:args.max_casos]
    resultados = []
    informe = {"datasetSha256": hashlib.sha256(conjunto.read_bytes()).hexdigest(), "resultados": resultados}
    for caso in casos:
        resultado = evaluar(args.puerto, claves, caso)
        resultados.append(resultado)
        args.salida.write_text(json.dumps(informe, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"Caso {caso['id']}: HTTP {resultado['http']}", flush=True)
        if args.pausa:
            time.sleep(args.pausa)


if __name__ == "__main__":
    main()
