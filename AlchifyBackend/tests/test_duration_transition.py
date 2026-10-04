from uuid import uuid4

import pytest
from sqlalchemy import select, text

from alchify.config import Config
from alchify.database.models import Restaurant
from alchify.restaurant.duration_transition import transfer_duration


def test_duration_preview_apply_and_repeat_are_audited_and_tenant_scoped(db_session):
    session = db_session
    row = session.execute(select(Restaurant).where(Restaurant.id == Config.RESTAURANT_ID)).scalar_one()
    original = row.reservation_duration_minutes
    minutes = 120 if original != 120 else 60
    batch = str(uuid4())
    kwargs = {"minutes": minutes, "batch_id": batch, "operator": "pytest-operations", "source_revision": "test-revision"}
    result = transfer_duration(session, **kwargs)
    assert result['changed'] and row.reservation_duration_minutes == original
    result = transfer_duration(session, apply=True, **kwargs)
    assert result['applied'] and row.reservation_duration_minutes == minutes
    assert not transfer_duration(session, apply=True, **kwargs)['changed']
    rows = session.execute(text("SELECT restaurant_id, before_snapshot, after_snapshot FROM admin_audit_log WHERE batch_id = CAST(:batch AS uuid)"), {"batch": batch}).all()
    assert len(rows) == 1
    assert rows[0].restaurant_id == Config.RESTAURANT_ID
    assert rows[0].before_snapshot['reservation_duration_minutes'] == original
    assert rows[0].after_snapshot['reservation_duration_minutes'] == minutes


def test_invalid_duration_cannot_write_or_audit(db_session):
    with pytest.raises(ValueError):
        transfer_duration(db_session, minutes=0, batch_id=str(uuid4()), operator='pytest', source_revision='test', apply=True)


def test_audit_failure_rolls_back_the_duration(db_session, monkeypatch):
    session = db_session
    row = session.execute(select(Restaurant).where(Restaurant.id == Config.RESTAURANT_ID)).scalar_one()
    original = row.reservation_duration_minutes
    execute = session.execute
    def fail_audit(statement, *args, **kwargs):
        if 'INSERT INTO admin_audit_log' in str(statement):
            raise RuntimeError('audit unavailable')
        return execute(statement, *args, **kwargs)
    monkeypatch.setattr(session, 'execute', fail_audit)
    with pytest.raises(RuntimeError, match='audit unavailable'):
        with session.begin_nested():
            transfer_duration(session, minutes=120 if original != 120 else 60, batch_id=str(uuid4()), operator='pytest', source_revision='test', apply=True)
    session.refresh(row)
    assert row.reservation_duration_minutes == original
