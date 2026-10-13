from contextlib import contextmanager
from types import SimpleNamespace
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from alchify.config import Config
from alchify.restaurant import automation
from alchify.assistant_policy import grupo_supera_limite_asistente
from alchify.telephony.server import app


def test_environment_and_inclusive_override(monkeypatch):
    monkeypatch.setattr(Config, "DATABASE_URL", "")
    monkeypatch.setattr(Config, "ASSISTANT_MAX_PARTY_SIZE", 20)
    monkeypatch.setattr(Config, "MIN_BOOKING_NOTICE_MINUTES", 60)
    assert automation.effective_policy() == {"max_people": 19, "notice_enabled": True, "notice_minutes": 60}
    assert grupo_supera_limite_asistente(20)
    assert not grupo_supera_limite_asistente(19)
    monkeypatch.setattr(automation, "automation_policy", lambda: {"max_people": 20, "notice_enabled": False, "notice_minutes": 60})
    assert not grupo_supera_limite_asistente(20)
    assert grupo_supera_limite_asistente(21)
    assert automation.booking_notice_minutes() == 0


def test_live_authenticated_updates_conflicts_validation_and_audit(db_session, monkeypatch):
    monkeypatch.setattr(Config, "ASSISTANT_MAX_PARTY_SIZE", 20)
    monkeypatch.setattr(Config, "MIN_BOOKING_NOTICE_MINUTES", 0)
    client = TestClient(app)
    assert client.get("/api/v1/ajustes/automatizacion").status_code == 401
    login = client.post('/api/v1/auth/login', json={'username': 'alchiburger', 'password': 'alchiburger', 'client_type': 'web'})
    client.headers['Authorization'] = f"Bearer {login.json()['access_token']}"
    initial = client.get('/api/v1/ajustes/automatizacion').json()
    values = {"max_people": 10, "notice_enabled": True, "notice_minutes": 90}
    try:
        assert client.patch('/api/v1/ajustes/automatizacion', json={"values": values, "expected": initial}).status_code == 200
        assert automation.booking_notice_minutes() == 90
        assert not grupo_supera_limite_asistente(10)
        assert grupo_supera_limite_asistente(11)
        assert client.patch('/api/v1/ajustes/automatizacion', json={"values": values, "expected": initial}).status_code == 409
        for invalid in ({**values, "notice_minutes": 0}, {**values, "max_people": True}, {**values, "max_people": -1}):
            assert client.patch('/api/v1/ajustes/automatizacion', json={"values": invalid, "expected": values}).status_code == 422
        disabled = {**values, "notice_enabled": False}
        monkeypatch.setattr(Config, 'ALCHIFY_MODE', 'integrated')
        assert client.patch('/api/v1/ajustes/automatizacion', json={"values": disabled, "expected": values}).status_code == 200
        assert automation.booking_notice_minutes() == 0
        assert automation.automation_policy()['notice_minutes'] == 90
        audit = db_session.execute(text("SELECT before_snapshot, after_snapshot FROM admin_audit_log WHERE action='reservation_automation.updated' ORDER BY id DESC LIMIT 1")).one()
        assert audit.before_snapshot == values and audit.after_snapshot == disabled
    finally:
        db_session.execute(text('UPDATE restaurantes SET assistant_max_people=NULL, booking_notice_enabled=NULL, booking_notice_minutes=NULL WHERE id=:id'), {'id': Config.RESTAURANT_ID})
        db_session.commit()


def test_audit_failure_rolls_back(db_session, monkeypatch):
    original = automation.get_db_session
    @contextmanager
    def failing():
        with original() as session:
            class Proxy:
                def execute(self, statement, *args, **kwargs):
                    if 'INSERT INTO admin_audit_log' in str(statement):
                        raise RuntimeError('audit unavailable')
                    return session.execute(statement, *args, **kwargs)
            yield Proxy()
    before = automation.automation_policy()
    monkeypatch.setattr(automation, 'get_db_session', failing)
    with pytest.raises(RuntimeError, match='audit unavailable'):
        automation.update_automation({**before, 'max_people': 5}, before, 'staff')
    monkeypatch.setattr(automation, 'get_db_session', original)
    assert automation.automation_policy() == before
