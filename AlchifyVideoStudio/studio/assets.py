from pathlib import Path
import hashlib
import io
import mimetypes

from PIL import Image
from sqlalchemy import insert, select

from .db import assets
from .domain import Asset, AssetReference


class AssetLibrary:
    def __init__(self, store, root):
        self.store, self.root = store, Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def ingest(self, path, asset_id, kind, rights, approved=False, provenance=None):
        path = Path(path)
        if not 0 < path.stat().st_size <= 500 * 1024 * 1024:
            raise ValueError("El asset debe ocupar entre 1 byte y 500 MB")
        data = path.read_bytes()
        mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        if mime.startswith("image/"):
            with Image.open(io.BytesIO(data)) as im:
                im.verify()
        elif mime not in {"video/mp4", "audio/wav", "audio/x-wav", "audio/mpeg"}:
            raise ValueError("Formato no admitido; usa PNG, JPEG, WAV, MP3 o MP4")
        else:
            # Decode the actual bytes, rather than trusting the extension.
            from .media import validate_media
            validate_media(path)
        sha = hashlib.sha256(data).hexdigest()
        key = f"objects/{sha}{path.suffix.lower()}"
        target = self.root / key
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            with target.open("xb") as f:
                f.write(data)
        with self.store.tx() as c:
            rows = c.execute(select(assets.c.data).where(assets.c.id == asset_id).order_by(assets.c.version)).scalars().all()
            if rows and rows[-1]["sha256"] == sha:
                return Asset.model_validate(rows[-1])
            asset = Asset(id=asset_id, version=len(rows) + 1, kind=kind, sha256=sha, object_key=key,
                mime=mime, bytes=len(data), rights=rights, approved=approved, provenance=provenance or {})
            c.execute(insert(assets).values(id=asset.id, version=asset.version, data=asset.model_dump(mode="json")))
        return asset

    def get(self, ref: AssetReference):
        with self.store.engine.connect() as c:
            row = c.execute(select(assets.c.data).where(assets.c.id == ref.asset_id, assets.c.version == ref.version)).scalar_one_or_none()
        if row is None:
            raise ValueError(f"Asset no encontrado: {ref.asset_id}@{ref.version}")
        asset = Asset.model_validate(row)
        if asset.sha256 != ref.sha256:
            raise ValueError("Hash de referencia inconsistente")
        return asset

    def resolve(self, ref):
        asset = self.get(ref)
        path = (self.root / asset.object_key).resolve()
        if not path.is_relative_to(self.root) or not path.is_file():
            raise ValueError("Objeto de asset no disponible")
        if hashlib.sha256(path.read_bytes()).hexdigest() != ref.sha256:
            raise ValueError("El asset ha cambiado desde su registro")
        return path

    def list(self):
        with self.store.engine.connect() as c:
            return list(c.execute(select(assets.c.data)).scalars())
