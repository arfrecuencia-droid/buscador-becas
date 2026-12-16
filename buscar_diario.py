"""
Búsqueda diaria: recorre cada fuente una vez y guarda el resultado en docs/resultados.json.
La página pública (docs/index.html) lee ese archivo; no necesita servidor.

Uso:  python buscar_diario.py
Solo usa la biblioteca estándar de Python.
"""
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import server  # noqa: E402  (reutiliza la lógica de búsqueda y parsing)

SALIDA = os.path.join(HERE, "docs", "resultados.json")
LIMITE_POR_FUENTE = 100


def main():
    server.PERFIL = server.cargar_perfil()

    with ThreadPoolExecutor(max_workers=3) as pool:
        futuros = [(f, pool.submit(server.buscar_en_fuente, f, [], LIMITE_POR_FUENTE))
                   for f in server.FUENTES]
        resultados, estados = [], []
        for fuente, futuro in futuros:
            res, estado = futuro.result()
            resultados.extend(res)
            estados.append({"fuente": fuente["nombre"], **estado})

    resultados.sort(key=lambda r: (-r["afinidad"], r["fuente"]))
    salida = {
        "generado": time.strftime("%Y-%m-%d %H:%M"),
        "fuentes": estados,
        "total": len(resultados),
        "resultados": resultados,
        # La página publicada usa estos grupos para filtrar sin ser literal.
        "sinonimos": server.SINONIMOS,
    }
    os.makedirs(os.path.dirname(SALIDA), exist_ok=True)
    with open(SALIDA, "w", encoding="utf-8") as f:
        json.dump(salida, f, ensure_ascii=False, indent=1)

    ok = sum(1 for e in estados if e["ok"])
    print(f"{len(resultados)} resultados de {ok}/{len(estados)} fuentes -> {SALIDA}")
    for e in estados:
        if not e["ok"]:
            print(f"  sin respuesta: {e['fuente']} ({e.get('error', '')})")


if __name__ == "__main__":
    main()
