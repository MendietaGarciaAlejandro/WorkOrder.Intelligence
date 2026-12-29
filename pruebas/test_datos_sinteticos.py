import csv
import importlib.util
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
GENERADOR = RAIZ / "samples" / "generar_datos.py"
CONJUNTO = RAIZ / "samples" / "generados"


class DatosSinteticos(unittest.TestCase):
    def test_generacion_reproducible_y_contratos(self):
        especificacion = importlib.util.spec_from_file_location("generador", GENERADOR)
        generador = importlib.util.module_from_spec(especificacion)
        especificacion.loader.exec_module(generador)
        with (CONJUNTO / "avisos.csv").open(encoding="utf-8", newline="") as archivo:
            casos = list(csv.DictReader(archivo, delimiter=";"))
        self.assertEqual(casos, generador.generar_avisos(240, 20261230))
        self.assertEqual((CONJUNTO / "antecedentes.sql").read_text(encoding="utf-8"),
                         generador.generar_historial(120, 20261230))
        self.assertEqual(247, len(casos))
        self.assertEqual(len(casos), len({caso["id"] for caso in casos}))
        self.assertTrue(all(caso["revision"] == "pendiente" for caso in casos))
        self.assertTrue({"sin_activo", "otro_tenant", "instruccion_inyectada", "contradictorio"}
                        <= {caso["escenario"] for caso in casos})
        activos = {"DEMO-METAL": {"PH-03", "B-104", "CA-02"}, "DEMO-OTRO": {"PH-03"}}
        for caso in casos:
            if caso["borrador"] == "si":
                self.assertIn(caso["activo"], activos[caso["tenant"]])
            else:
                self.assertNotIn(caso["activo"], activos[caso["tenant"]])


if __name__ == "__main__":
    unittest.main()
