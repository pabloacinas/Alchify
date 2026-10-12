from contextlib import contextmanager

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from alchify.config import Config
from alchify.reservations.policy import requires_restaurant_confirmation
from alchify.restaurant import confirmation
from alchify.telephony.server import app


def test_authenticated_policy_change_is_live_audited_and_preserves_requests(db_session, monkeypatch):
    monkeypatch.setattr(Config, "ALCHIFY_MODE", "complete")
    monkeypatch.setattr(Config, "RESERVATIONS_REQUIRE_CONFIRMATION", False)
    client = TestClient(app)
    assert client.get('/api/v1/ajustes/confirmacion').status_code == 401
    login = client.post('/api/v1/auth/login', json={'username': 'alchiburger', 'password': 'alchiburger', 'client_type': 'web'})
    client.headers['Authorization'] = f"Bearer {login.json()['access_token']}"
    assert client.get('/api/v1/ajustes/confirmacion').json() == {'required': False}
    try:
        response = client.patch('/api/v1/ajustes/confirmacion', json={'required': True, 'expected': False})
        assert response.status_code == 200 and response.json() == {'required': True}
        assert requires_restaurant_confirmation('voz')
        assert not requires_restaurant_confirmation('aplicacion')
        from alchify.database.repository import PostgresRepository
        from tests.test_manual_confirmation import _future_request_time
        request = PostgresRepository().crear_solicitud_pendiente(_future_request_time(), 2, 'Ana', '600123456', '1')
        assert client.patch('/api/v1/ajustes/confirmacion', json={'required': False, 'expected': False}).status_code == 409
        assert client.patch('/api/v1/ajustes/confirmacion', json={'required': 'false', 'expected': True}).status_code == 422
        assert client.patch('/api/v1/ajustes/confirmacion', json={'required': False, 'expected': True}).status_code == 200
        assert not requires_restaurant_confirmation('voz')
        assert PostgresRepository().obtener_reserva_por_id(request['reserva_id'])['estado'] == 'pendiente'
        audits = db_session.execute(text("SELECT before_snapshot, after_snapshot FROM admin_audit_log WHERE action='reservation_confirmation.updated' AND restaurant_id=:tenant ORDER BY id DESC LIMIT 2"), {'tenant': Config.RESTAURANT_ID}).all()
        assert audits[0].before_snapshot == {'required': True} and audits[0].after_snapshot == {'required': False}
        monkeypatch.setattr(Config, 'ALCHIFY_MODE', 'integrated')
        assert client.patch('/api/v1/ajustes/confirmacion', json={'required': True, 'expected': False}).status_code == 403
    finally:
        db_session.execute(text('UPDATE restaurantes SET reservations_require_confirmation=NULL WHERE id=:tenant'), {'tenant': Config.RESTAURANT_ID})
        db_session.commit()


def test_failed_audit_does_not_save_policy(db_session, monkeypatch):
    monkeypatch.setattr(Config, 'RESERVATIONS_REQUIRE_CONFIRMATION', False)
    original = confirmation.get_db_session

    @contextmanager
    def failing_session():
        with original() as session:
            class Proxy:
                def execute(self, statement, *args, **kwargs):
                    if 'INSERT INTO admin_audit_log' in str(statement):
                        raise RuntimeError('audit unavailable')
                    return session.execute(statement, *args, **kwargs)
            yield Proxy()

    monkeypatch.setattr(confirmation, 'get_db_session', failing_session)
    with pytest.raises(RuntimeError, match='audit unavailable'):
        confirmation.update_confirmation(True, False, 'staff')
    assert db_session.scalar(text('SELECT reservations_require_confirmation FROM restaurantes WHERE id=:tenant'), {'tenant': Config.RESTAURANT_ID}) is None
