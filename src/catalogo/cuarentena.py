import json
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any


def escribir_cuarentena(rechazados: Iterable[tuple[Mapping[str, Any], str]], ruta: Path) -> int:
    with open(ruta, "a", encoding="utf-8") as f:
        cont = 0
        for rechazo in rechazados:
            linea = json.dumps(
                {"motivo": rechazo[1], "fila": rechazo[0]},
                ensure_ascii=False,
            )
            f.write(linea + "\n")
            cont += 1
    return cont
