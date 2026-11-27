"""Comprueba un JSON exportado y lo coteja con el replay local reproducible."""

import argparse
import json
from pathlib import Path

from paper.demo import resultado_demo, verificar


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archivo", type=Path)
    args = parser.parse_args()
    datos = json.loads(args.archivo.read_text())
    if not verificar(datos["ciclos"]) or datos != resultado_demo():
        parser.exit(1, "La bitácora no coincide con el replay versionado.\n")
    print(f'Verificados {len(datos["ciclos"])} ciclos. SHA-256 final: {datos["sha256_final"]}')


if __name__ == "__main__":
    main()
