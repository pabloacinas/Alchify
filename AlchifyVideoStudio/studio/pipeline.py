from __future__ import annotations

import json
from pathlib import Path
import threading
import time

from sqlalchemy import update, select

from .assets import AssetLibrary
from .db import Store, Conflict, BudgetExceeded, jobs
from .domain import (CreativeBrief, VideoProject, Script, VoiceTrack, VoiceSegment, ShotPlan, Scene,
    ModelRequirements, GenerationTake, QAEvaluation, Timeline, TimelineClip, RenderOutput,
    SimpleClip, SimpleClipRequest, digest, uid)
from .media import render, wav_info, ffmpeg, run, fixture_still
from .providers import FixtureProvider, VertexProvider, ProviderError
from .routing import Registry, compile_prompt


class Studio:
    def __init__(self, settings):
        self.settings = settings
        self.store = Store(settings.database_url)
        self.store.migrate()
        self.library = AssetLibrary(self.store, settings.root)
        self.registry = Registry(settings.registry_path)
        self.clip_providers = {"fixture": FixtureProvider(settings.root / "work")}

    def create(self, brief, mode="fixture"):
        # Environment configuration supplies the campaign default without overriding an explicit brief.
        if "base_voice" not in brief.voice.model_fields_set:
            brief = brief.model_copy(deep=True)
            brief.voice.base_voice = self.settings.tts_voice
        for ref in brief.asset_refs:
            asset = self.library.get(ref)
            self.library.resolve(ref)
            if not asset.approved:
                raise ValueError(f"Asset pendiente de aprobación: {asset.id}")
        if mode == "vertex":
            if not self.settings.allow_paid or not self.settings.bucket:
                raise ValueError("Activa Vertex con credenciales, bucket y límites de coste verificados")
            if not any(r.role=="character" for r in brief.asset_refs):
                raise ValueError("El MVP con avatar requiere una referencia de personaje aprobada")
            for stage in ["script", "voice", "storyboard", "storyboard_qa", "video_qa", "render", "final_qa"]:
                self.registry.stage_quote(stage, mode)
        project = VideoProject(brief=brief, mode=mode)
        self.store.create(project)
        return project

    def estimate(self, brief, mode):
        if mode == "fixture":
            return {"currency":"USD", "expected_microusd":0, "maximum_microusd":0,
                    "note":"Fixture local: imágenes de prueba y audio silencioso; sin generación IA"}
        # Conservative pre-script upper bound: 12 blocks x 8 seconds, with full retry allowance.
        costs = {stage:self.registry.stage_quote(stage, mode) for stage in ["script","voice","storyboard","storyboard_qa","video_qa","render","final_qa"]}
        models = [m for m in self.registry.models if m.provider == mode and m.verified]
        if not models:
            raise ValueError("No hay modelos de vídeo verificados")
        attempts = 1 + brief.budget.max_retries
        upper = costs["script"] + costs["voice"] + costs["render"] + costs["final_qa"] + 12*attempts*(costs["storyboard"]+costs["storyboard_qa"]+8*max(m.microusd_per_second for m in models)+costs["video_qa"])
        return {"currency":"USD", "maximum_microusd":upper, "budget_microusd":brief.budget.project_microusd,
            "fits_worst_case":upper <= brief.budget.project_microusd, "note":"Máximo conservador antes del guion, con todos los reintentos; gasto real aún desconocido"}

    def _clip_provider(self, provider):
        if provider not in self.clip_providers:
            self.clip_providers[provider] = VertexProvider(self.settings)
        return self.clip_providers[provider]

    def create_simple_clip(self, request: SimpleClipRequest):
        if request.last_frame and not request.first_frame:
            raise ValueError("El último fotograma requiere también un primer fotograma")
        refs = [r for r in (request.first_frame, request.last_frame) if r]
        for ref in refs:
            asset = self.library.get(ref)
            self.library.resolve(ref)
            if not asset.approved:
                raise ValueError(f"Asset pendiente de aprobación: {asset.id}")
            if not asset.mime.startswith("image/"):
                raise ValueError(f"La referencia visual debe ser una imagen: {asset.id}")
        selected = next((m for m in self.registry.models if m.id == request.model and m.provider == request.provider), None)
        if selected is None:
            raise ValueError("El modelo solicitado no existe en el proveedor seleccionado")
        requirements = ModelRequirements(
            operation="image_to_video" if request.first_frame else "text_to_video",
            first_frame=bool(request.first_frame), last_frame=bool(request.last_frame),
            duration_seconds=request.duration_seconds, resolution=request.resolution,
            aspect_ratio=request.aspect_ratio, quality_tier=selected.tiers[0],
            native_audio=request.native_audio and request.provider != "fixture")
        model, duration, cost = self.registry.route(requirements, request.provider, override=request.model)
        if request.provider != "fixture":
            if not self.settings.allow_paid or not self.settings.bucket:
                raise ValueError("Activa Vertex con STUDIO_ALLOW_PAID=1 y un bucket Studio dedicado")
            if request.max_microusd < cost:
                raise BudgetExceeded(f"El límite del clip no cubre el coste estimado ({cost / 1_000_000:.2f} USD)")
        clip = SimpleClip(status="submitting", request=request, model=model.id,
            estimated_microusd=cost, created_at=time.time())
        self.store.create_clip(clip)
        work = self.settings.root / "work" / clip.id
        work.mkdir(parents=True, exist_ok=True)
        first_frame = self.library.resolve(request.first_frame) if request.first_frame else None
        if request.provider == "fixture" and first_frame is None:
            first_frame = work / "simple-clip.png"
            fixture_still(first_frame, request.prompt, 0)
        payload = {
            "model": model.id, "prompt": " ".join(x for x in (request.prompt, request.instructions) if x),
            "duration": duration, "resolution": request.resolution, "aspect_ratio": request.aspect_ratio,
            "first_frame": str(first_frame) if first_frame else None,
            "last_frame": str(self.library.resolve(request.last_frame)) if request.last_frame else None,
            "native_audio": request.native_audio and request.provider != "fixture"}
        if first_frame:
            payload["prompt"] += " Use the supplied first-frame image as the visual ground truth for the character, setting, product and art direction."
        try:
            clip.operation = self._clip_provider(request.provider).submit("video", payload, clip.id)
            clip.status = "generating"
            with self.store.tx() as c:
                self.store.save_clip(c, clip)
            return self.refresh_simple_clip(clip.id)
        except Exception as exc:
            clip.status, clip.error = "failed", f"{type(exc).__name__}: {exc}"
            with self.store.tx() as c:
                self.store.save_clip(c, clip)
            raise

    def refresh_simple_clip(self, clip_id):
        clip = self.store.clip(clip_id)
        if clip.status != "generating":
            return clip
        try:
            result = self._clip_provider(clip.request.provider).poll(clip.operation)
            if result is None:
                return clip
            asset = self.library.ingest(result["path"], f"simple-{clip.id}", "clip",
                "Fixture generated for testing" if clip.request.provider == "fixture" else "Generated for Alchify",
                provenance={"provider": clip.request.provider, "model": clip.model,
                    "operation": clip.operation.get("id"), "gcs_uri": result.get("gcs_uri")})
            clip.output, clip.status = asset.ref("clip"), "completed"
        except ProviderError as exc:
            if exc.kind in ("transient_poll", "quota"):
                return clip
            clip.status, clip.error = "failed", str(exc)
        with self.store.tx() as c:
            current = self.store.clip(clip_id, c, True)
            if current.status == "generating":
                self.store.save_clip(c, clip)
        return clip

    def select_take(self, pid, scene_id, take_id, revision):
        with self.store.tx() as c:
            p = self.store.project(pid, c, True)
            if p.revision != revision or p.status not in ("completed", "needs_review"):
                raise Conflict("Actualiza el proyecto; la selección solo se cambia con la producción detenida")
            scene = next(s for s in p.plan.scenes if s.id == scene_id)
            take = next(t for t in scene.takes if t.id == take_id)
            if not take.qa.accepted:
                raise Conflict("El take no supera QA")
            scene.selected_take_id = take_id
            p.timeline, p.render, p.status = None, None, "assembling"
            self.store.save(c, p)
            self.store.enqueue(c, pid, "render", suffix=str(p.revision))

    def regenerate(self, pid, scene_id, revision, model=None):
        with self.store.tx() as c:
            p=self.store.project(pid,c,True)
            if p.revision != revision or p.status not in ("completed","needs_review"):
                raise Conflict("Detén la producción y actualiza el proyecto antes de regenerar")
            active=c.execute(select(jobs.c.id).where(jobs.c.project_id==pid,jobs.c.status.in_(["queued","polling","leased","submitting"]))).first()
            if active:
                raise Conflict("Hay trabajos pendientes; espera a que terminen")
            scene=next(s for s in p.plan.scenes if s.id==scene_id)
            self.registry.route(scene.requirements,p.mode,override=model)
            if not scene.storyboard_qa or not scene.storyboard_qa.accepted:
                raise Conflict("Primero debe aprobarse el storyboard")
            scene.model_override=model
            scene.selected_take_id=None
            p.render=None; p.timeline=None; p.status="generating"
            self.store.save(c,p)
            self.store.enqueue(c,pid,"video",scene_id,len(scene.takes))


class Worker:
    def __init__(self, studio):
        self.studio = studio
        self.store, self.lib, self.settings = studio.store, studio.library, studio.settings
        self.owner = uid()
        self.providers = {"fixture":FixtureProvider(self.settings.root / "work")}

    def _provider(self, mode):
        if mode not in self.providers:
            self.providers[mode] = VertexProvider(self.settings)
        return self.providers[mode]

    def tick(self):
        job = self.store.claim(self.owner)
        if not job:
            return False
        stop = threading.Event()
        def heartbeat():
            while not stop.wait(30):
                try:
                    self.store.change(job, lease_until=time.time()+600)
                except Conflict:
                    return
        thread = threading.Thread(target=heartbeat, daemon=True)
        thread.start()
        try:
            p = self.store.project(job["project_id"])
            if p.status == "cancelled":
                self.store.change(job, status="cancelled", lease_until=0)
                return True
            if job["stage"] == "render":
                self._render(job, p)
            else:
                self._generate(job, p)
        except BudgetExceeded as exc:
            self._fail(job, "budget_blocked", str(exc))
        except ProviderError as exc:
            if exc.kind in ("quota","transient_poll"):
                # Polling rejection does not mean the generation was free. Keep its reserve.
                from .db import ledger
                with self.store.tx() as c:
                    current=self.store.check(c, job)
                    request=dict(current["request"] or {})
                    retries=request.get("_rate_retries",0)+1
                    request["_rate_retries"]=retries
                    if not current["operation"] and job["stage"] != "voice":
                        c.execute(update(ledger).where(ledger.c.job_id == job["id"]).values(state="released"))
                if retries>5:
                    self._fail(job,"needs_review","Límite de cinco reintentos de cuota alcanzado")
                else:
                    self.store.change(job, request=request,status="polling" if current["operation"] else "queued", lease_until=0,
                        next_at=time.time()+max(min(30*2**(retries-1),600),exc.retry_after), error=str(exc))
            else:
                self._fail(job, "submission_unknown" if exc.kind == "ambiguous_submit" else "needs_review", str(exc))
        except Conflict:
            pass  # Another lease or cancellation owns the result now.
        except Exception as exc:
            self._fail(job, "needs_review", f"{type(exc).__name__}: {exc}")
        finally:
            stop.set()
            thread.join(timeout=1)
        return True

    def _fail(self, job, state, error):
        try:
            with self.store.tx() as c:
                p = self.store.project(job["project_id"], c, True)
                self.store.check(c, job)
                p.status = state
                self.store.save(c, p)
                c.execute(update(jobs).where(jobs.c.id == job["id"]).values(status=state, error=error, lease_until=0))
        except Conflict:
            pass

    def _scene(self, p, sid):
        return next(s for s in p.plan.scenes if s.id == sid)

    def _payload(self, job, p):
        stage = job["stage"]
        if stage == "final_qa":
            return {"path":str(self.lib.resolve(p.render.ref)),"prompt":"Verify the full ad: readable captions, consistent character, clear CTA, safe areas, continuity, no black frames or serious artifacts. Brief: "+p.brief.model_dump_json(),
                "references":[str(self.lib.resolve(r)) for r in p.brief.asset_refs if r.role in ("character","brand","ui")]},self.studio.registry.stage_quote(stage,p.mode)
        if stage == "script":
            return {"brief":p.brief.model_dump(mode="json")}, self.studio.registry.stage_quote(stage,p.mode)
        if stage == "voice":
            direction = p.brief.voice
            model = self.studio.registry.route_tts(direction, p.mode, direction.model or (self.settings.tts_model if p.mode == "vertex" else None))
            scene_models = {}
            for scene_id, override in p.brief.scene_voice_overrides.items():
                selected = self.studio.registry.route_tts(override, p.mode, override.model or (self.settings.tts_model if p.mode == "vertex" else None))
                scene_models[scene_id] = {"model": selected["id"], "location": selected.get("location", self.settings.tts_location)}
            return {"script":p.script.model_dump(mode="json"), "direction":direction.model_dump(mode="json"),
                "scene_directions": {key: value.model_dump(mode="json") for key, value in p.brief.scene_voice_overrides.items()}, "scene_models": scene_models,
                "model":model["id"], "location":model.get("location", self.settings.tts_location), "provider":model["provider"]}, self.studio.registry.stage_quote(stage,p.mode)
        scene = self._scene(p,job["scene_id"])
        refs = [str(self.lib.resolve(r)) for r in scene.refs if r.role in ("character","location","ui","brand")]
        common = {"scene":scene.model_dump(mode="json"), "prompt":compile_prompt(scene), "references":refs}
        if stage == "storyboard":
            common["index"] = p.plan.scenes.index(scene)
        elif stage == "storyboard_qa":
            common["path"] = str(self.lib.resolve(scene.storyboard))
        elif stage == "video":
            if not scene.storyboard_qa or not scene.storyboard_qa.accepted:
                raise ValueError("El storyboard no está aprobado")
            rejected_models = {t.model for t in scene.takes if not t.qa.accepted}
            try:
                model,duration,quote = self.studio.registry.route(scene.requirements,p.mode,rejected_models,scene.model_override)
            except ValueError:
                model,duration,quote = self.studio.registry.route(scene.requirements,p.mode,override=scene.model_override)
            common.update(first_frame=str(self.lib.resolve(scene.storyboard)) if scene.requirements.first_frame else None,
                model=model.id, duration=duration, resolution=scene.requirements.resolution, aspect_ratio=scene.requirements.aspect_ratio)
            return common,quote
        elif stage == "video_qa":
            common["path"] = str(self.lib.resolve(scene.takes[-1].output))
        return common,self.studio.registry.stage_quote(stage,p.mode)

    def _generate(self, job, p):
        operation = job["operation"]
        provider = self._provider((operation or {}).get("provider", p.mode))
        if operation is None:
            payload,quote = self._payload(job,p)
            if job["request"]:
                payload=job["request"]  # A retry uses the exact frozen direction and references.
            provider = self._provider(payload.get("provider", p.mode))
            self.store.reserve(job,quote,payload)
            operation = provider.submit(job["stage"],payload,job["id"])
            self.store.change(job,operation=operation,status="polling")
            job.update(operation=operation,request=payload)
        result = provider.poll(operation)
        if result is None:
            self.store.change(job,status="polling",lease_until=0,next_at=time.time()+15)
            return
        self._apply_result(job,p,result)

    def _apply_result(self, job, p, result):
        stage, sid = job["stage"],job["scene_id"]
        asset = None
        if "path" in result:
            kind = {"voice":"voice","storyboard":"storyboard","video":"clip"}[stage]
            asset = self.lib.ingest(result["path"], f"{p.id}-{job['id']}", kind,
                "Fixture generated for testing" if p.mode == "fixture" else "Generated for Alchify; reference rights checked at ingest",
                approved=False, provenance={"provider":p.mode,"operation":job["operation"]["id"],"model":job["request"].get("model"),"gcs_uri":result.get("gcs_uri")})
        def mutate(current):
            if stage == "final_qa":
                qa=QAEvaluation.model_validate(result["qa"])
                current.render.qa=qa
                current.status="completed" if qa.accepted else "needs_review"
            elif stage == "script":
                current.script = Script.model_validate(result["script"])
                current.status = "voicing"
            elif stage == "voice":
                rate,total = wav_info(result["path"])
                cursor,segments = 0,[]
                for block,end in zip(current.script.blocks,result["ends"],strict=True):
                    if (end-cursor)/rate > 8:
                        raise ValueError("Un bloque de voz supera 8 s; acorta el guion antes de continuar")
                    segments.append(VoiceSegment(id=block.id,text=block.text,start_sample=cursor,end_sample=end))
                    cursor=end
                current.voice = VoiceTrack(ref=asset.ref("voice"),sample_rate=rate,sample_count=total,segments=segments,provider=job["request"].get("provider", current.mode),voice_id=result["voice_id"],direction=current.brief.voice)
                actor = next((r.asset_id for r in current.brief.asset_refs if r.role == "character"),None)
                current.plan = ShotPlan(scenes=[Scene(id=b.id,purpose=b.purpose,voice_segment_id=b.id,actor_id=actor,action=b.action,
                    refs=current.brief.asset_refs, voice_override=current.brief.scene_voice_overrides.get(b.id),
                    requirements=ModelRequirements(duration_seconds=(s.end_sample-s.start_sample)/rate,identity_critical=bool(actor)))
                    for b,s in zip(current.script.blocks,segments)])
                current.status = "storyboarding"
            elif stage == "storyboard":
                scene=self._scene(current,sid)
                scene.storyboard=asset.ref("first_frame")
                scene.storyboard_qa=None
            elif stage == "storyboard_qa":
                scene=self._scene(current,sid)
                scene.storyboard_qa=QAEvaluation.model_validate(result["qa"])
                if not scene.storyboard_qa.accepted and job["attempt"] >= current.brief.budget.max_retries:
                    current.status="needs_review"
                elif all(s.storyboard_qa and s.storyboard_qa.accepted for s in current.plan.scenes):
                    current.status="generating"
            elif stage == "video":
                scene=self._scene(current,sid)
                request=job["request"]
                model = next(m for m in self.studio.registry.models if m.id == request["model"])
                scene.takes.append(GenerationTake(provider=current.mode,model=model.id,operation_id=job["operation"]["id"],
                    prompt=request["prompt"],inputs=[scene.storyboard],output=asset.ref("clip"),
                    estimated_microusd=request["duration"]*model.microusd_per_second,latency_seconds=max(0,time.time()-job["started_at"]),
                    qa=QAEvaluation(evaluator="pending",scores={"pending":0},confidence=0)))
            elif stage == "video_qa":
                scene=self._scene(current,sid)
                scene.takes[-1].qa=QAEvaluation.model_validate(result["qa"])
                if scene.takes[-1].qa.accepted:
                    scene.selected_take_id=scene.takes[-1].id
                elif job["attempt"] >= current.brief.budget.max_retries:
                    current.status="needs_review"
        def next_jobs(current):
            if stage == "script": return [("voice",None,0)]
            if stage == "voice": return [("storyboard",s.id,0) for s in current.plan.scenes]
            if stage == "storyboard": return [("storyboard_qa",sid,job["attempt"])]
            if stage == "storyboard_qa":
                scene=self._scene(current,sid)
                if not scene.storyboard_qa.accepted:
                    return [("storyboard",sid,job["attempt"]+1)] if job["attempt"] < current.brief.budget.max_retries else []
                if all(s.storyboard_qa and s.storyboard_qa.accepted for s in current.plan.scenes):
                    return [("video",s.id,0) for s in current.plan.scenes]
            if stage == "video": return [("video_qa",sid,job["attempt"])]
            if stage == "video_qa":
                scene=self._scene(current,sid)
                if not scene.takes[-1].qa.accepted:
                    return [("video",sid,job["attempt"]+1)] if job["attempt"] < current.brief.budget.max_retries else []
                if all(s.selected_take_id for s in current.plan.scenes):
                    return [("render",None,0,str(sum(len(s.takes) for s in current.plan.scenes)))]
            return []
        self.store.finish(job,mutate,next_jobs)

    def _render(self,job,p):
        segments={s.id:s for s in p.voice.segments}
        clips=[]
        for scene in p.plan.scenes:
            take=next(t for t in scene.takes if t.id == scene.selected_take_id)
            segment=segments[scene.voice_segment_id]
            start=round(segment.start_sample/p.voice.sample_rate*24)
            end=round(segment.end_sample/p.voice.sample_rate*24)
            clips.append(TimelineClip(scene_id=scene.id,ref=take.output,start_frame=start,duration_frames=end-start,caption=segment.text))
        extras={role:next((r for r in p.brief.asset_refs if r.role==role),None) for role in ("music","brand","ui")}
        p.timeline=Timeline(duration_frames=clips[-1].start_frame+clips[-1].duration_frames,clips=clips,voice=p.voice.ref,cta=p.brief.cta,**extras,
            width=360 if p.mode == "fixture" else 1080,height=640 if p.mode == "fixture" else 1920)
        manifest={"schema_version":1,"project":p.model_dump(mode="json"),"registry":self.studio.registry.data,
            "assets":[self.lib.get(r).model_dump(mode="json") for r in [p.voice.ref]+[c.ref for c in clips]+[r for r in extras.values() if r]],
            "engine":self.settings.render_engine,"ffmpeg_version":run([ffmpeg(),"-version"]).decode().splitlines()[0]}
        sha=digest(manifest)
        self.store.reserve(job,self.studio.registry.stage_quote("render",p.mode),{"manifest_sha256":sha})
        directory=self.settings.root / "projects" / p.id / sha
        directory.mkdir(parents=True,exist_ok=True)
        (directory / "project.manifest.json").write_text(json.dumps(manifest,indent=2,ensure_ascii=False),encoding="utf-8")
        output,qa=render(p,self.lib,directory,self.settings.render_engine)
        asset=self.lib.ingest(output,f"render-{p.id}","render","Generated Alchify composition",provenance={"manifest_sha256":sha})
        def mutate(current):
            current.timeline=p.timeline
            current.render=RenderOutput(ref=asset.ref("render"),manifest_sha256=sha,engine=self.settings.render_engine,qa=qa)
            # Fixture completion is a pipeline smoke test, not a real creative approval.
            current.status="completed" if current.mode == "fixture" else "final_qa"
        self.store.finish(job,mutate,[] if p.mode=="fixture" else [("final_qa",None,0,job["id"])])

    def drain(self,limit=1000):
        count=0
        while count < limit and self.tick():
            count+=1
        return count
