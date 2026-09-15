import hmac
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Depends, Header, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from .db import Conflict
from .domain import CreativeBrief, AssetReference, SimpleClipRequest
from .pipeline import Studio
from .settings import Settings


class CreateRequest(BaseModel):
    brief: CreativeBrief
    mode: Literal["fixture","vertex"] = "fixture"


class Selection(BaseModel):
    take_id: str
    revision: int


class Regeneration(BaseModel):
    revision: int
    model: str | None = None


class AssetUpload(BaseModel):
    id: str = Field(pattern=r"^[a-zA-Z0-9_-]{1,100}$")
    filename: str
    content_base64: str = Field(max_length=28_000_000)
    kind: str
    rights: str = Field(min_length=3)
    approved: bool = False


def create_app(settings=None):
    s=settings or Settings()
    if not s.api_token:
        raise RuntimeError("Define STUDIO_API_TOKEN para proteger la API interna")
    studio=Studio(s)
    def auth(authorization: str = Header(default="")):
        if not hmac.compare_digest(authorization,f"Bearer {s.api_token}"):
            raise HTTPException(401,"Sesión no válida")
    app=FastAPI(title="Alchify Video Studio",dependencies=[Depends(auth)])
    app.state.studio=studio

    @app.exception_handler(Conflict)
    async def conflict(request,exc): return JSONResponse(status_code=409,content={"detail":str(exc)})

    @app.exception_handler(ValueError)
    async def invalid(request,exc): return JSONResponse(status_code=422,content={"detail":str(exc)})

    @app.exception_handler(KeyError)
    async def missing(request,exc): return JSONResponse(status_code=404,content={"detail":"No encontrado"})

    @app.get("/health")
    def health(): return {"status":"ok"}

    @app.get("/projects")
    def projects(): return studio.store.list_projects()

    @app.post("/projects",status_code=201)
    def create(body:CreateRequest): return studio.create(body.brief,body.mode)

    @app.post("/estimate")
    def estimate(body:CreateRequest): return studio.estimate(body.brief,body.mode)

    @app.get("/projects/{pid}")
    def project(pid:str): return studio.store.details(pid)

    @app.post("/projects/{pid}/start",status_code=202)
    def start(pid:str): return {"job_id":studio.store.start(pid)}

    @app.post("/projects/{pid}/cancel")
    def cancel(pid:str): studio.store.cancel(pid); return {"status":"cancelled"}

    @app.post("/projects/{pid}/scenes/{sid}/selection")
    def selection(pid:str,sid:str,body:Selection):
        studio.select_take(pid,sid,body.take_id,body.revision)
        return {"status":"queued"}

    @app.get("/assets")
    def assets(): return studio.library.list()

    @app.get("/models")
    def models(): return [m.model_dump(mode="json") for m in studio.registry.models if m.verified]

    @app.get("/clips")
    def clips(): return studio.store.list_clips()

    @app.post("/clips",status_code=201)
    def create_clip(body:SimpleClipRequest): return studio.create_simple_clip(body)

    @app.get("/clips/{clip_id}")
    def clip(clip_id:str): return studio.refresh_simple_clip(clip_id)

    @app.post("/projects/{pid}/scenes/{sid}/regenerate",status_code=202)
    def regenerate(pid:str,sid:str,body:Regeneration):
        studio.regenerate(pid,sid,body.revision,body.model)
        return {"status":"queued"}

    @app.post("/assets",status_code=201)
    def upload(body:AssetUpload):
        import base64
        from .domain import uid
        suffix=Path(body.filename).suffix.lower()
        if suffix not in (".png",".jpg",".jpeg",".wav",".mp3",".mp4"):
            raise ValueError("Formato no admitido")
        temp=s.root / "uploads" / (uid()+suffix)
        temp.parent.mkdir(exist_ok=True)
        try:
            temp.write_bytes(base64.b64decode(body.content_base64,validate=True))
            return studio.library.ingest(temp,body.id,body.kind,body.rights,body.approved)
        finally:
            temp.unlink(missing_ok=True)

    @app.get("/media/{asset_id}/{version}/{sha256}")
    def media(asset_id:str,version:int,sha256:str):
        ref=AssetReference(asset_id=asset_id,version=version,sha256=sha256,role="clip")
        asset=studio.library.get(ref)
        return FileResponse(studio.library.resolve(ref),media_type=asset.mime)

    @app.get("/projects/{pid}/manifest")
    def manifest(pid:str):
        p=studio.store.project(pid)
        if not p.render: raise HTTPException(404,"Todavía no hay render")
        path=s.root / "projects" / p.id / p.render.manifest_sha256 / "project.manifest.json"
        return FileResponse(path,media_type="application/json",filename="project.manifest.json")
    return app
