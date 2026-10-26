from sqlalchemy import event
from sqlalchemy.orm import Session, with_loader_criteria
from alchify_clinics.config import Config
from .models import Base, Clinic


@event.listens_for(Session, "do_orm_execute")
def scope(state):
    if state.execution_options.get("skip_tenant_scope"):
        return
    tenant = state.session.info.get("clinic_id", Config.CLINIC_ID)
    stmt = state.statement
    if state.is_select:
        stmt = stmt.options(
            with_loader_criteria(Clinic, lambda c: c.id == tenant, include_aliases=True)
        )
        for mapper in Base.registry.mappers:
            model = mapper.class_
            if hasattr(model, "clinic_id"):
                stmt = stmt.options(
                    with_loader_criteria(
                        model, lambda c: c.clinic_id == tenant, include_aliases=True
                    )
                )
    elif state.is_update or state.is_delete:
        table = getattr(stmt, "table", None)
        if table is not None and "clinic_id" in table.c:
            stmt = stmt.where(table.c.clinic_id == tenant)
    state.statement = stmt


@event.listens_for(Session, "before_flush")
def tenant_writes(session, *args):
    tenant = session.info.get("clinic_id", Config.CLINIC_ID)
    for item in session.new.union(session.dirty):
        if hasattr(type(item), "clinic_id"):
            if item.clinic_id is None:
                item.clinic_id = tenant
            if item.clinic_id != tenant:
                raise ValueError("Cross-clinic write rejected")
