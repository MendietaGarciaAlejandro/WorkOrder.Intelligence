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
    estados = []
    reintentar_tras = None
    demora = 0
    llamadas = []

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
        if self.demora:
            time.sleep(self.demora)
        bloques = self.llamadas.pop(0) if self.llamadas else None
        contenido = json.dumps({"content": bloques or [{"type": "text", "text": json.dumps(self.respuesta)}],
                                "stop_reason": "tool_use" if bloques else "end_turn",
                                "usage": {"input_tokens": 400, "output_tokens": 200}}).encode()
        self.send_response(self.estados.pop(0) if self.estados else self.estado)
        if self.reintentar_tras is not None:
            self.send_header("Retry-After", str(self.reintentar_tras))
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(contenido)))
        try:
            self.end_headers()
            self.wfile.write(contenido)
        except (BrokenPipeError, ConnectionError):
            pass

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
            "Anthropic__ApiVersion": "2026-10-21", "Anthropic__DireccionPruebas": "http://127.0.0.1:55829/",
            "Anthropic__TimeoutSeconds": "3", "Anthropic__AnalisisPorMinuto": "30",
            "Anthropic__MaxTokens": "9000", "Anthropic__Habilitado": "true", "Anthropic__HerramientasHabilitadas": "true",
            "Pricing__InputUsdPerMillion": "1", "Pricing__OutputUsdPerMillion": "2",
            "Demo__Usuarios__limite__Clave": "limite", "Demo__Usuarios__limite__Tenant": "DEMO-LIMITE",
            "Demo__Usuarios__limite__Planta": "TEST", "Demo__Usuarios__limite__Rol": "Tecnico"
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
        ProveedorSimulado.estados = []
        ProveedorSimulado.reintentar_tras = None
        ProveedorSimulado.demora = 0
        ProveedorSimulado.llamadas = []
        ProveedorSimulado.solicitudes.clear()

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
        self.assertEqual(4096, ProveedorSimulado.solicitudes[-1]["max_tokens"])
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
        self.assertEqual("triaje-2-herramientas", consulta["trazabilidad"]["versionPrompt"])
        self.assertEqual(0.0008, consulta["trazabilidad"]["costeEstimadoUsd"])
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
        self.assertEqual(2, len(ProveedorSimulado.solicitudes))
        ProveedorSimulado.estado = 503
        self.assertEqual(502, solicitar("POST", f"/api/avisos/{aviso}/analizar")[0])
        self.assertEqual(4, len(ProveedorSimulado.solicitudes))
        self.assertIsNone(solicitar("GET", f"/api/avisos/{aviso}")[1]["orden"])

    def test_recupera_tras_un_fallo_transitorio(self):
        aviso = self.nuevo_aviso()
        ProveedorSimulado.estados = [503, 200]
        estado, resultado = solicitar("POST", f"/api/avisos/{aviso}/analizar")
        self.assertEqual(200, estado)
        self.assertEqual("Borrador", resultado["orden"]["estado"])
        self.assertEqual(2, len(ProveedorSimulado.solicitudes))

    def test_respeta_espera_superior_al_plazo(self):
        aviso = self.nuevo_aviso()
        ProveedorSimulado.estado = 429
        ProveedorSimulado.reintentar_tras = 60
        self.assertEqual(429, solicitar("POST", f"/api/avisos/{aviso}/analizar")[0])
        self.assertEqual(1, len(ProveedorSimulado.solicitudes))

    def test_plazo_agotado_no_crea_borrador(self):
        aviso = self.nuevo_aviso()
        ProveedorSimulado.demora = 4
        self.assertEqual(504, solicitar("POST", f"/api/avisos/{aviso}/analizar")[0])
        self.assertEqual(1, len(ProveedorSimulado.solicitudes))
        self.assertIsNone(solicitar("GET", f"/api/avisos/{aviso}")[1]["orden"])

    def test_limite_por_tenant(self):
        estado, alta = solicitar("POST", "/api/avisos", {"descripcion": "Equipo ficticio"}, "limite")
        self.assertEqual(201, estado)
        ruta = f'/api/avisos/{alta["id"]}/analizar'
        for _ in range(30):
            self.assertEqual(422, solicitar("POST", ruta, clave="limite")[0])
        estado, resultado = solicitar("POST", ruta, clave="limite")
        self.assertEqual(429, estado)
        self.assertIn("límite", resultado["error"])
        self.assertEqual(30, len(ProveedorSimulado.solicitudes))
        aviso = self.nuevo_aviso()
        self.assertEqual(200, solicitar("POST", f"/api/avisos/{aviso}/analizar")[0])

    def test_activo_desconocido_y_respuesta_invalida(self):
        aviso = self.nuevo_aviso("NO-EXISTE")
        self.assertEqual(422, solicitar("POST", f"/api/avisos/{aviso}/analizar")[0])
        self.assertIsNone(solicitar("GET", f"/api/avisos/{aviso}")[1]["orden"])
        aviso = self.nuevo_aviso()
        ProveedorSimulado.respuesta = dict(RESPUESTA, suggestedPriority="inventada")
        self.assertEqual(422, solicitar("POST", f"/api/avisos/{aviso}/analizar")[0])
        self.assertIsNone(solicitar("GET", f"/api/avisos/{aviso}")[1]["orden"])

    @staticmethod
    def llamada(nombre, id="tool_1", **argumentos):
        return {"type": "tool_use", "name": nombre, "id": id, "input": argumentos}

    def test_herramientas_devuelven_datos_minimos_y_trazabilidad(self):
        for _ in range(6):
            previo = self.nuevo_aviso()
            self.assertEqual(200, solicitar("POST", f"/api/avisos/{previo}/analizar")[0])
        aviso = self.nuevo_aviso()
        ProveedorSimulado.llamadas = [[self.llamada("get_asset_details", asset_code="PH-03"),
                                      self.llamada("get_recent_work_orders", "tool_2", asset_code="PH-03")]]
        estado, resultado = solicitar("POST", f"/api/avisos/{aviso}/analizar")
        self.assertEqual(200, estado)
        enviados = ProveedorSimulado.solicitudes[-1]["messages"][-1]["content"]
        self.assertEqual("tool_1", enviados[0]["tool_use_id"])
        self.assertEqual({"Codigo": "PH-03", "Nombre": "Prensa hidráulica"}, json.loads(enviados[0]["content"]))
        historial = json.loads(enviados[1]["content"])["ordenes"]
        self.assertEqual(5, len(historial))
        self.assertEqual({"Estado", "Fecha"}, set(historial[0]))
        consulta = solicitar("GET", f"/api/avisos/{aviso}")[1]
        self.assertEqual(resultado["consultas"], consulta["consultas"])
        self.assertEqual(800, consulta["trazabilidad"]["tokensEntrada"])
        self.assertEqual(400, consulta["trazabilidad"]["tokensSalida"])

    def test_herramientas_rechazan_entrada_fuera_de_alcance(self):
        for codigo, nombre, argumentos in [
            ("CA-02", "get_asset_details", {"asset_code": "CA-02"}),
            ("PH-03", "get_asset_details", {"asset_code": "PH-03", "tenant": "DEMO-METAL"}),
            ("PH-03", "get_recent_work_orders", {"asset_code": "B-104"}),
            ("PH-03", "herramienta_desconocida", {"asset_code": "PH-03"}),
        ]:
            with self.subTest(nombre=nombre, argumentos=argumentos):
                estado, alta = solicitar("POST", "/api/avisos",
                                         {"codigoActivo": codigo, "descripcion": "Equipo ficticio"}, "otro")
                self.assertEqual(201, estado)
                ProveedorSimulado.llamadas = [[self.llamada(nombre, **argumentos)]]
                solicitar("POST", f'/api/avisos/{alta["id"]}/analizar', clave="otro")
                enviado = ProveedorSimulado.solicitudes[-1]["messages"][-1]["content"][0]
                self.assertTrue(enviado["is_error"])
                self.assertEqual({"error"}, set(json.loads(enviado["content"])))

    def test_herramientas_limitan_las_rondas(self):
        aviso = self.nuevo_aviso()
        ProveedorSimulado.llamadas = [[self.llamada("get_asset_details", f"tool_{i}", asset_code="PH-03")]
                                      for i in range(3)]
        self.assertEqual(422, solicitar("POST", f"/api/avisos/{aviso}/analizar")[0])
        self.assertEqual(3, len(ProveedorSimulado.solicitudes))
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
