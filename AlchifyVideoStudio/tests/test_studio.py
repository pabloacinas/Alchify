import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import time
import os
from uuid import uuid4

import pytest
from sqlalchemy import update,select,create_engine,text
from sqlalchemy.engine import make_url

from studio.domain import CreativeBrief, VideoProject, ModelRequirements, QAEvaluation, SimpleClipRequest
from studio.settings import Settings
from studio.pipeline import Studio,Worker
from studio.db import jobs,BudgetExceeded,Conflict
from studio.routing import Registry


@pytest.fixture(params=["sqlite"]+(["postgres"] if os.getenv("STUDIO_TEST_DATABASE_URL") else []))
def studio(tmp_path,request):
    url="";admin=None;schema=None
    if request.param=="postgres":
        base=make_url(os.environ["STUDIO_TEST_DATABASE_URL"])
        if base.host not in ("localhost","127.0.0.1") or base.database!="studio_test":
            pytest.fail("PostgreSQL tests require an isolated local studio_test database")
        schema="test_"+uuid4().hex
        admin=create_engine(base)
        with admin.begin() as c:c.execute(text(f'CREATE SCHEMA "{schema}"'))
        url=base.update_query_dict({"options":f"-csearch_path={schema}"}).render_as_string(hide_password=False)
    app=Studio(Settings(root=tmp_path,database_url=url,registry_path=Path(__file__).parents[1]/"config/models.json",allow_paid=False,bucket="",render_engine="ffmpeg"))
    yield app
    app.store.engine.dispose()
    if admin:
        with admin.begin() as c:c.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        admin.dispose()


def brief(): return CreativeBrief(title="Restaurante test",objective="Demostrar el producto")


def test_schema_rejects_unsupported_speech():
    with pytest.raises(ValueError,match="voiceover"):
        CreativeBrief(title="Test",objective="Test",speech_mode="lipsync")


def test_router_hard_constraints_and_fallback(studio):
    r=studio.registry
    req=ModelRequirements(duration_seconds=4.5)
    m,d,c=r.route(req,"fixture")
    assert d==6 and c==0
    assert r.route(req,"vertex")[0].id == "veo-3.1-generate-001"
    with pytest.raises(ValueError): r.route(req,"fixture",excluded=[m.id])
    req.last_frame=True
    with pytest.raises(ValueError): r.route(req,"fixture")


def test_registry_routes_veo_tiers_and_contract_controls(studio):
    draft = ModelRequirements(duration_seconds=4, quality_tier="draft", resolution="1080p")
    final = ModelRequirements(duration_seconds=4, quality_tier="final", resolution="1080p", last_frame=True)
    assert studio.registry.route(draft, "vertex")[0].id == "veo-3.1-fast-generate-001"
    assert studio.registry.route(final, "vertex")[0].id == "veo-3.1-generate-001"
    with pytest.raises(ValueError):
        studio.registry.route(ModelRequirements(duration_seconds=4, quality_tier="final", subject_reference_images=1), "vertex")


def test_tts_registry_is_provider_neutral(studio):
    from studio.domain import VoiceDirection
    fixture = studio.registry.route_tts(VoiceDirection(), "fixture")
    vertex = studio.registry.route_tts(VoiceDirection(audio_tags=["[sonríe]"]), "vertex")
    assert fixture["id"] == "fixture-tts"
    assert vertex["id"] == "gemini-3.1-flash-tts-preview"


def test_settings_supply_only_the_default_campaign_voice(studio):
    studio.settings.tts_voice = "Aoede"
    assert studio.create(brief()).brief.voice.base_voice == "Aoede"
    explicit = CreativeBrief(title="Explícita", objective="Prueba", voice={"base_voice": "Kore"})
    assert studio.create(explicit).brief.voice.base_voice == "Kore"


def test_simple_clip_fixture_skips_campaign_pipeline(studio):
    clip=studio.create_simple_clip(SimpleClipRequest(model="fixture-video",prompt="Una sola toma vertical"))
    assert clip.status == "completed"
    assert clip.output and studio.library.resolve(clip.output).stat().st_size > 1000
    assert studio.store.list_projects() == []
    assert studio.store.list_clips()[0]["id"] == clip.id


def test_simple_vertex_clip_requires_paid_opt_in(studio):
    with pytest.raises(ValueError, match="STUDIO_ALLOW_PAID"):
        studio.create_simple_clip(SimpleClipRequest(
            provider="vertex", model="veo-3.1-fast-generate-001",
            prompt="Una sola toma", max_microusd=1_000_000))


def test_concurrent_budget_reservation(studio):
    p=studio.create(brief()); p.brief.budget.project_microusd=100
    with studio.store.tx() as c:
        studio.store.save(c,p)
        studio.store.enqueue(c,p.id,"a")
        studio.store.enqueue(c,p.id,"b")
    a=studio.store.claim("a"); b=studio.store.claim("b")
    def reserve(job):
        try: studio.store.reserve(job,70,{}); return True
        except BudgetExceeded: return False
    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(reserve,[a,b]))==[False,True]
    assert sum(x["amount"] for x in studio.store.details(p.id)["ledger"])==70


def test_recovery_known_operation_and_fencing(studio):
    p=studio.create(brief());studio.store.start(p.id)
    old=studio.store.claim("old")
    studio.store.change(old,operation={"id":"remote"},status="polling",lease_until=0)
    new=studio.store.claim("new")
    assert new["operation"]["id"]=="remote"
    with pytest.raises(Conflict): studio.store.change(old,status="succeeded")


def test_ambiguous_submit_never_replays(studio):
    p=studio.create(brief());studio.store.start(p.id)
    job=studio.store.claim("first")
    studio.store.reserve(job,0,{})
    studio.store.change(job,lease_until=0)
    assert studio.store.claim("second") is None
    assert studio.store.details(p.id)["jobs"][0]["status"]=="submission_unknown"


def test_cancel_prevents_late_commit(studio):
    p=studio.create(brief());studio.store.start(p.id)
    job=studio.store.claim("first");studio.store.cancel(p.id)
    with pytest.raises(Conflict): studio.store.finish(job,lambda p:None)


def test_qa_hard_failure_cannot_be_averaged_away():
    assert not QAEvaluation(evaluator="test",scores={"identity":1},confidence=1,hard_failures=["wrong logo"]).accepted


def test_fixture_end_to_end_and_manifest_replay(studio):
    p=studio.create(brief());studio.store.start(p.id)
    Worker(studio).drain()
    p=studio.store.project(p.id)
    assert p.status=="completed",studio.store.details(p.id)
    assert p.render and p.timeline.duration_frames==384
    assert len(p.plan.scenes)==4
    assert all(s.storyboard_qa.accepted and s.selected_take_id for s in p.plan.scenes)
    assert studio.library.resolve(p.render.ref).stat().st_size>1000
    manifest=studio.settings.root/"projects"/p.id/p.render.manifest_sha256/"project.manifest.json"
    data=json.loads(manifest.read_text(encoding="utf-8"))
    loaded=VideoProject.model_validate(data["project"])
    assert loaded.timeline==p.timeline
    assert all(r["amount"]==0 for r in studio.store.details(p.id)["ledger"])
    from studio.media import render,run,ffmpeg
    output,_=render(loaded,studio.library,manifest.parent/"replay")
    original=studio.library.resolve(p.render.ref)
    original_frames=run([ffmpeg(),"-v","error","-i",original,"-map","0:v","-f","framemd5","-"])
    replay_frames=run([ffmpeg(),"-v","error","-i",output,"-map","0:v","-f","framemd5","-"])
    assert original_frames==replay_frames


def test_rate_limited_reservation_is_rechecked(studio):
    from studio.db import ledger
    p=studio.create(brief());studio.store.start(p.id)
    job=studio.store.claim("worker")
    studio.store.reserve(job,100,{})
    with studio.store.tx() as c:
        c.execute(update(ledger).where(ledger.c.job_id==job["id"]).values(state="released"))
        p=studio.store.project(p.id,c,True);p.brief.budget.project_microusd=50;studio.store.save(c,p)
    with pytest.raises(BudgetExceeded):studio.store.reserve(job,100,{})


def test_video_dispatch_limit_is_shared(studio):
    p=studio.create(brief())
    with studio.store.tx() as c:
        for sid in ("a","b","c"):studio.store.enqueue(c,p.id,"video",sid)
    assert studio.store.claim("one")
    assert studio.store.claim("two")
    assert studio.store.claim("three") is None


def test_api_auth_and_async_start(studio):
    from fastapi.testclient import TestClient
    from studio.api import create_app
    studio.settings.api_token="test-secret"
    client=TestClient(create_app(studio.settings))
    assert client.get("/projects").status_code==401
    headers={"Authorization":"Bearer test-secret"}
    result=client.post("/projects",headers=headers,json={"brief":brief().model_dump(mode="json")})
    assert result.status_code==201
    pid=result.json()["id"]
    assert client.post(f"/projects/{pid}/start",headers=headers).status_code==202
    assert client.post(f"/projects/{pid}/start",headers=headers).status_code==409
