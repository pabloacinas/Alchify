"""Retirada explícita después del despliegue; conserva respaldo fuera del contexto."""
import argparse
import json
from pathlib import Path

from sqlalchemy import select

from alchify.config import Config
from alchify.database.engine import get_db_session
from alchify.database.models import RestaurantResource
from alchify.pedidos.catalog_import import importar_catalogo
from alchify.restaurant import documents
from alchify.restaurant.catalog import RETIRED_MENU_PATHS


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--backup-dir', type=Path, required=True)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    tenant = Config.RESTAURANT_ID
    if tenant not in {'alchi-burger','caprichos-oviedo','caprichos-salinas'}:
        parser.error('Restaurante excluido de esta operación')
    if tenant.startswith('caprichos-'):
        manifest = json.loads((Path(__file__).resolve().parents[1]/'data/catalogs'/f'{tenant}.json').read_text(encoding='utf-8'))
        checked = importar_catalogo(manifest, username='catalog-release', apply=False)
        if checked['nuevos']:
            parser.error('Primero debe completarse la importación de la carta')
    target = args.backup_dir.resolve()/tenant
    if Config.RESTAURANT_ASSETS_DIR:
        assets = Path(Config.RESTAURANT_ASSETS_DIR).resolve()
        if target == assets or assets in target.parents:
            parser.error('El respaldo debe estar fuera de los recursos del restaurante')
    target.mkdir(parents=True, exist_ok=True)
    with get_db_session() as session:
        rows = session.scalars(select(RestaurantResource).where(
            RestaurantResource.restaurant_id == tenant,
            RestaurantResource.resource_type == 'context_document',
            RestaurantResource.object_path.in_(RETIRED_MENU_PATHS))).all()
        pending = [(r.id,r.object_path,r.content_type,r.required) for r in rows]
    for doc_id,path,content_type,required in pending:
        raw = documents._read(path)
        version = documents._digest(raw)
        if tenant.startswith('caprichos-') and path == manifest['source_object'] and version != manifest['source_sha256']:
            parser.error('La carta fuente ha cambiado después de preparar la importación')
        backup = target/Path(path).name
        if backup.exists() and backup.read_bytes() != raw:
            parser.error(f'Ya existe otro respaldo para {path}; no se sobrescribirá')
        backup.write_bytes(raw)
        backup.with_suffix(backup.suffix+'.json').write_text(json.dumps({
            'restaurant_id':tenant,'id':doc_id,'object_path':path,'content_type':content_type,
            'required':required,'sha256':version},ensure_ascii=False,indent=2),encoding='utf-8')
        if args.apply:
            documents.delete_document(doc_id,version)
        print(json.dumps({'restaurant_id':tenant,'object_path':path,'retirado':args.apply,'sha256':version}))


if __name__ == '__main__':
    main()
