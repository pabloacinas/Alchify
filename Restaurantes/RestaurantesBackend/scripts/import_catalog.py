"""Importación única de Caprichos. Sin --apply solo valida y compara."""
import argparse
import hashlib
import json
from pathlib import Path

from alchify.pedidos.catalog_import import importar_catalogo


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest', type=Path)
    parser.add_argument('--source', type=Path, required=True, help='Copia vigente de la carta antes de retirarla')
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    manifest = json.loads(args.manifest.read_text(encoding='utf-8'))
    if manifest['restaurant_id'] not in {'caprichos-oviedo','caprichos-salinas'}:
        parser.error('Esta importación solo incluye los dos Caprichos')
    if hashlib.sha256(args.source.read_bytes()).hexdigest() != manifest['source_sha256']:
        parser.error('La carta fuente ha cambiado; revisar la importación antes de continuar')
    print(json.dumps(importar_catalogo(manifest, username='codex:catalog-release-2026-10-27',
                                     apply=args.apply), ensure_ascii=False))


if __name__ == '__main__':
    main()
