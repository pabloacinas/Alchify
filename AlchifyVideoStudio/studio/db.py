"""Transactional jobs and reservations. PostgreSQL row locks; SQLite serializes writes."""
from contextlib import contextmanager
import time

from sqlalchemy import (create_engine, MetaData, Table, Column, String, Integer,
                        Float, JSON, select, insert, update, text, func)

from .domain import VideoProject, SimpleClip, uid

metadata = MetaData()
projects = Table("studio_projects", metadata,
    Column("id", String, primary_key=True), Column("data", JSON, nullable=False))
jobs = Table("studio_jobs", metadata,
    Column("id", String, primary_key=True), Column("project_id", String, nullable=False),
    Column("key", String, unique=True, nullable=False), Column("stage", String, nullable=False),
    Column("scene_id", String), Column("attempt", Integer, default=0),
    Column("status", String, nullable=False), Column("operation", JSON), Column("request", JSON),
    Column("next_at", Float, default=0), Column("lease_until", Float, default=0),
    Column("fence", Integer, default=0), Column("owner", String), Column("error", String),
    Column("started_at", Float, default=0))
ledger = Table("studio_ledger", metadata,
    Column("id", String, primary_key=True), Column("project_id", String, nullable=False),
    Column("scene_id", String), Column("job_id", String, unique=True, nullable=False),
    Column("amount", Integer, nullable=False), Column("state", String, nullable=False))
assets = Table("studio_assets", metadata,
    Column("id", String, primary_key=True), Column("version", Integer, primary_key=True),
    Column("data", JSON, nullable=False))
simple_clips = Table("studio_simple_clips", metadata,
    Column("id", String, primary_key=True), Column("data", JSON, nullable=False))


class Conflict(Exception):
    pass


class BudgetExceeded(Conflict):
    pass


class Store:
    def __init__(self, url: str):
        self.engine = create_engine(url, connect_args={"timeout": 30} if url.startswith("sqlite") else {}, pool_pre_ping=True)

    def migrate(self):
        # v1 is additive and independent of restaurant schemas.
        metadata.create_all(self.engine)

    @contextmanager
    def tx(self):
        with self.engine.connect() as c:
            if self.engine.dialect.name == "sqlite":
                c.exec_driver_sql("BEGIN IMMEDIATE")
            else:
                c.begin()
            try:
                yield c
                c.commit()
            except BaseException:
                c.rollback()
                raise

    def project(self, pid, c=None, lock=False):
        if c is None:
            with self.engine.connect() as conn:
                return self.project(pid, conn)
        q = select(projects.c.data).where(projects.c.id == pid)
        if lock:
            q = q.with_for_update()
        data = c.execute(q).scalar_one_or_none()
        if data is None:
            raise KeyError(pid)
        return VideoProject.model_validate(data)

    def save(self, c, p):
        p.revision += 1
        c.execute(update(projects).where(projects.c.id == p.id).values(data=p.model_dump(mode="json")))

    def create(self, p):
        with self.tx() as c:
            c.execute(insert(projects).values(id=p.id, data=p.model_dump(mode="json")))

    def list_projects(self):
        with self.engine.connect() as c:
            return [r[0] for r in c.execute(select(projects.c.data))]

    def create_clip(self, clip):
        with self.tx() as c:
            c.execute(insert(simple_clips).values(id=clip.id, data=clip.model_dump(mode="json")))

    def clip(self, clip_id, c=None, lock=False):
        if c is None:
            with self.engine.connect() as conn:
                return self.clip(clip_id, conn)
        q = select(simple_clips.c.data).where(simple_clips.c.id == clip_id)
        if lock:
            q = q.with_for_update()
        data = c.execute(q).scalar_one_or_none()
        if data is None:
            raise KeyError(clip_id)
        return SimpleClip.model_validate(data)

    def save_clip(self, c, clip):
        c.execute(update(simple_clips).where(simple_clips.c.id == clip.id).values(data=clip.model_dump(mode="json")))

    def list_clips(self):
        with self.engine.connect() as c:
            rows = [r[0] for r in c.execute(select(simple_clips.c.data))]
            return sorted(rows, key=lambda row: row["created_at"], reverse=True)

    def enqueue(self, c, pid, stage, scene_id=None, attempt=0, suffix=""):
        key = f"{pid}/{stage}/{scene_id or '-'}/{attempt}/{suffix}"
        found = c.execute(select(jobs.c.id).where(jobs.c.key == key)).scalar_one_or_none()
        if found:
            return found
        jid = uid()
        c.execute(insert(jobs).values(id=jid, key=key, project_id=pid, stage=stage, scene_id=scene_id,
            attempt=attempt, status="queued", fence=0, lease_until=0, next_at=0, started_at=time.time()))
        return jid

    def start(self, pid):
        with self.tx() as c:
            p = self.project(pid, c, True)
            if p.status != "draft":
                raise Conflict("El proyecto ya se ha iniciado")
            p.status = "queued"
            self.save(c, p)
            return self.enqueue(c, pid, "script")

    def claim(self, owner, lease_seconds=600):
        now = time.time()
        with self.tx() as c:
            # A crash in submit is ambiguous: never submit again automatically.
            c.execute(update(jobs).where(jobs.c.status == "submitting", jobs.c.lease_until < now)
                      .values(status="submission_unknown", error="Submit interrumpido; reconciliar operación antes de continuar"))
            # Serialize dispatch counters across replicas. This lock lasts milliseconds,
            # never across network I/O. PostgreSQL advisory transaction locks are released on crash.
            if self.engine.dialect.name == "postgresql":
                c.execute(text("SELECT pg_advisory_xact_lock(713501)"))
            q = select(jobs).where(jobs.c.status.in_(["queued", "polling", "leased"]),
                jobs.c.next_at <= now, jobs.c.lease_until < now).order_by(jobs.c.started_at).limit(100).with_for_update(skip_locked=True)
            candidates = c.execute(q).mappings().all()
            inflight = c.execute(select(func.count()).select_from(jobs).where(jobs.c.stage == "video", jobs.c.status.in_(["submitting","polling","leased"]))).scalar_one()
            row = next((r for r in candidates if r["stage"] != "video" or r["operation"] is not None or r["status"] == "leased" or inflight < 2), None)
            if not row:
                return None
            job = dict(row)
            job.update(owner=owner, fence=job["fence"] + 1, lease_until=now + lease_seconds, status="leased")
            c.execute(update(jobs).where(jobs.c.id == job["id"]).values(
                owner=owner, fence=job["fence"], lease_until=job["lease_until"], status="leased"))
            return job

    def check(self, c, job):
        row = c.execute(select(jobs).where(jobs.c.id == job["id"]).with_for_update()).mappings().one()
        if row["fence"] != job["fence"] or row["owner"] != job["owner"] or row["lease_until"] < time.time() or row["status"] == "cancelled":
            raise Conflict("Lease perdida o trabajo cancelado")
        return row

    def change(self, job, **values):
        with self.tx() as c:
            self.check(c, job)
            c.execute(update(jobs).where(jobs.c.id == job["id"]).values(**values))

    def reserve(self, job, amount, request):
        with self.tx() as c:
            p = self.project(job["project_id"], c, True)
            self.check(c, job)
            if p.status == "cancelled":
                raise Conflict("Proyecto cancelado")
            existing = c.execute(select(ledger).where(ledger.c.job_id == job["id"])).mappings().first()
            if not existing or existing["state"] == "released":
                costs = c.execute(select(ledger).where(ledger.c.project_id == p.id, ledger.c.state != "released")).mappings().all()
                total = sum(r["amount"] for r in costs)
                scene = sum(r["amount"] for r in costs if r["scene_id"] == job["scene_id"])
                if total + amount > p.brief.budget.project_microusd or (job["scene_id"] and scene + amount > p.brief.budget.scene_microusd):
                    raise BudgetExceeded("Presupuesto insuficiente: no se ha enviado la generación")
                if existing:
                    c.execute(update(ledger).where(ledger.c.id == existing["id"]).values(amount=amount,state="reserved"))
                else:
                    c.execute(insert(ledger).values(id=uid(), project_id=p.id, scene_id=job["scene_id"], job_id=job["id"], amount=amount, state="reserved"))
            c.execute(update(jobs).where(jobs.c.id == job["id"]).values(status="submitting", request=request))

    def finish(self, job, mutate, next_jobs=()):
        with self.tx() as c:
            p = self.project(job["project_id"], c, True)
            self.check(c, job)
            if p.status == "cancelled":
                raise Conflict("Proyecto cancelado")
            mutate(p)
            self.save(c, p)
            c.execute(update(jobs).where(jobs.c.id == job["id"]).values(status="succeeded", lease_until=0))
            c.execute(update(ledger).where(ledger.c.job_id == job["id"]).values(state="incurred_estimate"))
            pending = next_jobs(p) if callable(next_jobs) else next_jobs
            for stage, scene_id, attempt, *suffix in pending:
                self.enqueue(c, p.id, stage, scene_id, attempt, suffix[0] if suffix else "")

    def cancel(self, pid):
        with self.tx() as c:
            p = self.project(pid, c, True)
            p.status = "cancelled"
            self.save(c, p)
            # Keep remote handles and reservations for reconciliation; no refund assumption.
            c.execute(update(jobs).where(jobs.c.project_id == pid, jobs.c.status != "succeeded").values(status="cancelled"))

    def details(self, pid):
        with self.engine.connect() as c:
            return {"project": self.project(pid, c).model_dump(mode="json"),
                "jobs": [dict(r) for r in c.execute(select(jobs).where(jobs.c.project_id == pid)).mappings()],
                "ledger": [dict(r) for r in c.execute(select(ledger).where(ledger.c.project_id == pid)).mappings()]}
