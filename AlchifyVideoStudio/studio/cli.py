import argparse
import json
import os
from pathlib import Path
import time
import sys

import yaml

from .domain import CreativeBrief, VideoProject
from .settings import Settings
from .pipeline import Studio, Worker


def main():
    if hasattr(sys.stdout,"reconfigure"): sys.stdout.reconfigure(encoding="utf-8")
    parser=argparse.ArgumentParser(prog="alchify-video")
    sub=parser.add_subparsers(dest="command",required=True)
    for name in ("create","estimate"):
        p=sub.add_parser(name)
        p.add_argument("brief",type=Path)
        p.add_argument("--mode",choices=["fixture","vertex"],default="fixture")
        if name == "create": p.add_argument("--autopilot",action="store_true")
    p=sub.add_parser("worker"); p.add_argument("--once",action="store_true")
    p=sub.add_parser("show"); p.add_argument("project")
    p=sub.add_parser("cancel"); p.add_argument("project")
    p=sub.add_parser("start"); p.add_argument("project")
    p=sub.add_parser("resume"); p.add_argument("job")
    p=sub.add_parser("reconcile"); p.add_argument("job"); p.add_argument("--operation",type=Path,required=True)
    p=sub.add_parser("render"); p.add_argument("manifest",type=Path)
    p=sub.add_parser("asset"); p.add_argument("path",type=Path); p.add_argument("--id",required=True); p.add_argument("--kind",default="brand"); p.add_argument("--rights",required=True); p.add_argument("--approved",action="store_true")
    sub.add_parser("doctor")
    sub.add_parser("schemas")
    args=parser.parse_args()
    settings=Settings(); studio=Studio(settings)
    try:
        if args.command in ("create","estimate"):
            brief=CreativeBrief.model_validate(yaml.safe_load(args.brief.read_text(encoding="utf-8")))
            if args.command == "estimate":
                print(json.dumps(studio.estimate(brief,args.mode),ensure_ascii=False,indent=2)); return
            p=studio.create(brief,args.mode)
            if args.autopilot:
                studio.store.start(p.id)
                Worker(studio).drain()
                p=studio.store.project(p.id)
            print(p.model_dump_json(indent=2))
            if p.status in ("needs_review","budget_blocked","submission_unknown"): raise SystemExit(2)
        elif args.command == "worker":
            worker=Worker(studio)
            while True:
                count=worker.drain()
                if args.once: break
                if not count: time.sleep(2)
        elif args.command == "show": print(json.dumps(studio.store.details(args.project),indent=2,ensure_ascii=False))
        elif args.command == "cancel": studio.store.cancel(args.project)
        elif args.command == "start": print(studio.store.start(args.project))
        elif args.command in ("resume","reconcile"):
            from sqlalchemy import select,update
            from .db import jobs,Conflict
            with studio.store.tx() as c:
                job=c.execute(select(jobs).where(jobs.c.id == args.job).with_for_update()).mappings().one()
                if job["status"] not in ("needs_review","budget_blocked","submission_unknown"):
                    raise Conflict("El trabajo no está detenido")
                operation=job["operation"]
                if args.command == "reconcile":
                    operation=json.loads(args.operation.read_text(encoding="utf-8"))
                    if not isinstance(operation.get("id"),str): raise ValueError("Operation handle inválido")
                elif job["status"] == "submission_unknown":
                    raise Conflict("No reenviar una operación ambigua; usa reconcile con su handle remoto")
                c.execute(update(jobs).where(jobs.c.id == args.job).values(status="polling" if operation else "queued",operation=operation,lease_until=0,next_at=0,error=None))
                p=studio.store.project(job["project_id"],c,True); p.status="queued"; studio.store.save(c,p)
        elif args.command == "asset":
            print(studio.library.ingest(args.path,args.id,args.kind,args.rights,args.approved).model_dump_json(indent=2))
        elif args.command == "render":
            from .media import render
            manifest=json.loads(args.manifest.read_text(encoding="utf-8"))
            p=VideoProject.model_validate(manifest["project"])
            output,_=render(p,studio.library,args.manifest.parent / "rerender",manifest["engine"])
            print(output)
        elif args.command == "schemas":
            Path("contracts").mkdir(exist_ok=True)
            Path("contracts/project.schema.json").write_text(json.dumps(VideoProject.model_json_schema(),indent=2),encoding="utf-8")
        elif args.command == "doctor":
            from .media import ffmpeg,run
            report={"database":studio.store.engine.dialect.name,"data_dir":str(settings.root),"ffmpeg":run([ffmpeg(),"-version"]).decode().splitlines()[0],
                "paid_enabled":settings.allow_paid,"bucket_configured":bool(settings.bucket),"registry":studio.registry.data["version"],
                "paid_configuration_verified":studio.registry.data["paid_configuration_verified"],"render_engine":settings.render_engine}
            try:
                import google.auth
                credentials,_=google.auth.default(); report["adc_available"]=True
            except Exception:
                report["adc_available"]=False
            print(json.dumps(report,indent=2))
    except (ValueError,KeyError) as exc:
        parser.exit(2,f"Error: {exc}\n")


if __name__ == "__main__": main()
