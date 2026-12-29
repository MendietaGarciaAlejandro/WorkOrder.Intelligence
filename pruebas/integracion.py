"""Pruebas de integración contra una base PostgreSQL dedicada y un proveedor simulado."""

import json
import os
import subprocess
import sys
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

RAIZ = Path(__file__).resolve().parents[1]
DOTNET = os.environ.get("DOTNET_EJECUTABLE", "dotnet")
CADENA = os.environ.get("CADENA_PRUEBAS")
URL = "http://127.0.0.1:55828"
RESPUESTA = {
    "assetCode": "PH-03", "category": "hydraulic_system", "suggestedPriority": "high",
    "productionImpact": "reduced_capacity", "symptoms": ["pérdida de presión"],
    "observations": [], "missingInformation": ["lectura de presión"], "summary": "Pérdida de presión"
}


class ProveedorSimulado(BaseHTTPRequestHandler):
    respuesta = RESPUESTA
    solicitudes = []
    estado = 200

    def do_POST(self):
        if self.headers.get("Transfer-Encoding", "").lower() == "chunked":
            fragmentos = []
            while True:
                longitud = int(self.rfile.readline().strip(), 16)
                if longitud == 0:
                    self.rfile.readline()
                    break
                fragmentos.append(self.rfile.read(longitud))
                self.rfile.read(2)
            cuerpo = json.loads(b"".join(fragmentos))
        else:
            cuerpo = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.solicitudes.append(cuerpo)
        contenido = json.dumps({"content": [{"type": "text", "text": json.dumps(self.respuesta)}]}).encode()
        self.send_response(self.estado)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(contenido)))
        self.end_headers()
        self.wfile.write(contenido)

    def log_message(self, formato, *argumentos):
        pass


def solicitar(metodo, ruta, datos=None, clave="responsable"):
    cuerpo = None if datos is None else json.dumps(datos).encode()
    solicitud = Request(URL + ruta, data=cuerpo, method=metodo,
                        headers={"Content-Type": "application/json", "X-Clave-Demo": clave})
    try:
        with urlopen(solicitud, timeout=15) as respuesta:
            return respuesta.status, json.loads(respuesta.read() or b"{}")
    except HTTPError as error:
        cuerpo_error = error.read()
        estado = error.code
        error.close()
        return estado, json.loads(cuerpo_error) if cuerpo_error else {}


class Integracion(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not CADENA:
            raise RuntimeError("Define CADENA_PRUEBAS con una base PostgreSQL dedicada a pruebas.")
        cls.servidor = ThreadingHTTPServer(("127.0.0.1", 55829), ProveedorSimulado)
        threading.Thread(target=cls.servidor.serve_forever, daemon=True).start()
        entorno = os.environ.copy()
        entorno.update({
            "ASPNETCORE_ENVIRONMENT": "Development", "ASPNETCORE_URLS": URL,
            "ConnectionStrings__WorkOrder": CADENA, "Demo__InicializarBaseDatos": "true",
            "Demo__Usuarios__ana__Clave": "responsable", "Demo__Usuarios__ana__Tenant": "DEMO-METAL",
            "Demo__Usuarios__ana__Planta": "MAD-01", "Demo__Usuarios__ana__Rol": "Responsable",
            "Demo__Usuarios__tecnico__Clave": "tecnico", "Demo__Usuarios__tecnico__Tenant": "DEMO-METAL",
            "Demo__Usuarios__tecnico__Planta": "MAD-01", "Demo__Usuarios__tecnico__Rol": "Tecnico",
            "Demo__Usuarios__otro__Clave": "otro", "Demo__Usuarios__otro__Tenant": "DEMO-OTRO",
            "Demo__Usuarios__otro__Planta": "BCN-01", "Demo__Usuarios__otro__Rol": "Responsable",
            "Anthropic__ApiKey": "simulada", "Anthropic__Model": "simulado",
            "Anthropic__ApiVersion": "2026-10-21", "Anthropic__DireccionPruebas": "http://127.0.0.1:55829/"
        })
        ejecutable = RAIZ / "WorkOrder.Api" / "bin" / "Debug" / "net10.0" / "WorkOrder.Api.dll"
        cls.proceso = subprocess.Popen([DOTNET, str(ejecutable)], cwd=RAIZ / "WorkOrder.Api", env=entorno,
                                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(100):
            if cls.proceso.poll() is not None:
                raise RuntimeError("La API de pruebas no ha podido arrancar; verifica la conexión a PostgreSQL.")
            try:
                solicitar("GET", "/api/estado")
                return
            except URLError:
                time.sleep(0.1)
        cls.proceso.terminate()
        raise RuntimeError("La API de pruebas no ha respondido.")

    @classmethod
    def tearDownClass(cls):
        cls.proceso.terminate()
        cls.proceso.wait(timeout=10)
        cls.servidor.shutdown()
        cls.servidor.server_close()

    def setUp(self):
        ProveedorSimulado.respuesta = RESPUESTA
        ProveedorSimulado.estado = 200

    def nuevo_aviso(self, codigo="PH-03"):
        estado, resultado = solicitar("POST", "/api/avisos", {"codigoActivo": codigo, "descripcion": "Pérdida de presión en la prensa."})
        self.assertEqual(201, estado)
        return resultado["id"]

    def test_flujo_revision_y_aislamiento(self):
        aviso = self.nuevo_aviso()
        self.assertEqual(401, solicitar("GET", f"/api/avisos/{aviso}", clave="invalida")[0])
        self.assertEqual(404, solicitar("GET", f"/api/avisos/{aviso}", clave="otro")[0])
        estado, resultado = solicitar("POST", f"/api/avisos/{aviso}/analizar")
        self.assertEqual(200, estado)
        self.assertTrue(resultado["requiereRevisionHumana"])
        orden = resultado["orden"]
        self.assertEqual("Borrador", orden["estado"])
        self.assertEqual(1, orden["activoId"])
        self.assertEqual("json_schema", ProveedorSimulado.solicitudes[-1]["output_config"]["format"]["type"])
        self.assertEqual(409, solicitar("POST", f"/api/avisos/{aviso}/analizar")[0])
        ruta = f'/api/ordenes/{orden["id"]}'
        self.assertEqual(403, solicitar("POST", ruta + "/aprobar", {}, "tecnico")[0])
        self.assertEqual(404, solicitar("POST", ruta + "/aprobar", {}, "otro")[0])
        self.assertEqual(200, solicitar("PUT", ruta, {"resumen": "Revisión solicitada", "prioridad": "medium"})[0])
        self.assertEqual(200, solicitar("POST", ruta + "/aprobar", {})[0])
        self.assertEqual(409, solicitar("POST", ruta + "/rechazar", {"motivo": "tarde"})[0])
        estado, consulta = solicitar("GET", f"/api/avisos/{aviso}")
        self.assertEqual("Aprobada", consulta["orden"]["estado"])
        self.assertEqual("Revisión solicitada", consulta["orden"]["resumen"])
        siguiente = self.nuevo_aviso()
        historial = solicitar("POST", f"/api/avisos/{siguiente}/analizar")[1]["historial"]
        self.assertTrue(any(x["id"] == orden["id"] for x in historial))

    def test_codigo_repetido_en_otra_planta(self):
        aviso_propio = self.nuevo_aviso()
        orden_propia = solicitar("POST", f"/api/avisos/{aviso_propio}/analizar")[1]["orden"]["id"]
        estado, resultado = solicitar("POST", "/api/avisos", {"codigoActivo": "PH-03", "descripcion": "Pérdida de presión."}, "otro")
        self.assertEqual(201, estado)
        estado, resultado = solicitar("POST", f'/api/avisos/{resultado["id"]}/analizar', clave="otro")
        self.assertEqual(200, estado)
        self.assertEqual(4, resultado["orden"]["activoId"])
        self.assertFalse(any(x["id"] == orden_propia for x in resultado["historial"]))

    def test_proveedor_no_disponible(self):
        aviso = self.nuevo_aviso()
        ProveedorSimulado.estado = 429
        self.assertEqual(429, solicitar("POST", f"/api/avisos/{aviso}/analizar")[0])
        ProveedorSimulado.estado = 503
        self.assertEqual(502, solicitar("POST", f"/api/avisos/{aviso}/analizar")[0])
        self.assertIsNone(solicitar("GET", f"/api/avisos/{aviso}")[1]["orden"])

    def test_activo_desconocido_y_respuesta_invalida(self):
        aviso = self.nuevo_aviso("NO-EXISTE")
        self.assertEqual(422, solicitar("POST", f"/api/avisos/{aviso}/analizar")[0])
        self.assertIsNone(solicitar("GET", f"/api/avisos/{aviso}")[1]["orden"])
        aviso = self.nuevo_aviso()
        ProveedorSimulado.respuesta = dict(RESPUESTA, suggestedPriority="inventada")
        self.assertEqual(422, solicitar("POST", f"/api/avisos/{aviso}/analizar")[0])
        self.assertIsNone(solicitar("GET", f"/api/avisos/{aviso}")[1]["orden"])

    def test_rechazo_y_validacion(self):
        self.assertEqual(400, solicitar("POST", "/api/avisos", {"descripcion": ""})[0])
        aviso = self.nuevo_aviso()
        orden = solicitar("POST", f"/api/avisos/{aviso}/analizar")[1]["orden"]
        ruta = f'/api/ordenes/{orden["id"]}/rechazar'
        self.assertEqual(400, solicitar("POST", ruta, {"motivo": ""})[0])
        self.assertEqual(200, solicitar("POST", ruta, {"motivo": "Falta información"})[0])


if __name__ == "__main__":
    unittest.main(verbosity=2)
