from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from alchify.config import Config
from alchify.database.engine import engine
from alchify.database.models import Mesa
from alchify.telephony.server import app


@pytest.fixture
def client(db_session):
    client = TestClient(app)
    response = client.post('/api/v1/auth/login', json={'username': 'alchiburger', 'password': 'alchiburger', 'client_type': 'web'})
    assert response.status_code == 200
    client.headers['Authorization'] = f"Bearer {response.json()['access_token']}"
    return client


def enable(client):
    result = client.patch('/api/v1/ajustes/mesas', json={'numeracion_por_zona': True})
    assert result.status_code == 200, result.text


def create(client, number, zone):
    return client.post('/api/v1/mesas', json={'id': number, 'capacidad': 4, 'ubicacion_id': zone})


def test_zone_numbers_have_distinct_identity_and_global_mode_reports_conflicts(client, db_session):
    assert create(client, 1, '2').status_code == 409
    enable(client)
    terrace = create(client, 1, '2')
    assert terrace.status_code == 201, terrace.text
    assert terrace.json()['pk'] != terrace.json()['id']
    assert create(client, 1, '2').status_code == 409
    result = client.patch('/api/v1/ajustes/mesas', json={'numeracion_por_zona': False})
    assert result.status_code == 409
    assert result.json()['details']['numeros'] == [1]
    assert client.get('/api/v1/ajustes/mesas').json()['numeracion_por_zona'] is True
    assert db_session.scalar(text("SELECT count(*) FROM admin_audit_log WHERE action='table_numbering.updated'")) >= 1


def test_two_zone_tables_can_be_reserved_independently_and_renumber_keeps_pk(client, repository, db_session):
    from test_api_gestion import _fecha_hora_abierta
    enable(client)
    terrace = create(client, 1, '2').json()
    comedor = next(t for t in client.get('/api/v1/mesas').json() if t['id'] == 1 and t['ubicacion_id'] == '1')
    date, hour = _fecha_hora_abierta()
    def reserve(table):
        return client.post('/api/v1/reservas', json={'fecha': date, 'hora': hour, 'personas': 4,
            'nombre': 'Test PK', 'telefono': '600100990', 'ubicacion_id': table['ubicacion_id'],
            'modo_asignacion': 'manual', 'mesa_pks': [table['pk']]})
    first, second = reserve(comedor), reserve(terrace)
    assert first.status_code == second.status_code == 201, (first.text, second.text)
    assert reserve(terrace).status_code == 409
    changed = client.patch(f"/api/v1/mesas/por-pk/{terrace['pk']}", json={'id': 80, 'capacidad': 4, 'ubicacion_id': '2'})
    assert changed.status_code == 200, changed.text
    assert changed.json()['pk'] == terrace['pk']
    detail = client.get(f"/api/v1/reservas/{second.json()['id']}").json()
    assert detail['mesas'][0]['id'] == 80
    assert detail['mesas'][0]['pk'] == terrace['pk']
    assert client.patch('/api/v1/ajustes/mesas', json={'numeracion_por_zona': False}).status_code == 200
    # Deleting one identity cannot remove assignments on the other Mesa 1.
    assert client.delete(f"/api/v1/mesas/por-pk/{terrace['pk']}").status_code == 204
    assert client.get(f"/api/v1/reservas/{first.json()['id']}").json()['mesas'][0]['pk'] == comedor['pk']
    recreated = create(client, 80, '2').json()
    assert recreated['pk'] != terrace['pk']
    assert client.get(f"/api/v1/reservas/{second.json()['id']}").json()['mesas'] == []


def test_sql_writers_obey_numbering_and_automatic_numbers(client, db_session):
    with pytest.raises(IntegrityError):
        db_session.execute(text("INSERT INTO mesas (restaurant_id,id,ubicacion_id,capacidad) VALUES (:r,1,'2',4)"), {'r': Config.RESTAURANT_ID})
    db_session.rollback()
    enable(client)
    db_session.execute(text("INSERT INTO mesas (restaurant_id,id,ubicacion_id,capacidad) VALUES (:r,1,'2',4)"), {'r': Config.RESTAURANT_ID})
    db_session.commit()
    with pytest.raises(IntegrityError):
        db_session.execute(text("UPDATE restaurantes SET numeracion_por_zona=false WHERE id=:r"), {'r': Config.RESTAURANT_ID})
    db_session.rollback()
    automatic = Mesa(restaurant_id=Config.RESTAURANT_ID, ubicacion_id='1', capacidad=4)
    db_session.add(automatic)
    db_session.commit()
    assert automatic.id == 11  # Terraza numbers 11..15 do not affect Comedor.


@pytest.mark.parametrize('by_zone', [False, True])
def test_concurrent_sql_inserts_cannot_create_duplicate_numbers(client, by_zone):
    if by_zone:
        enable(client)
    def insert(zone):
        try:
            with engine.begin() as c:
                c.execute(text("INSERT INTO mesas (restaurant_id,id,ubicacion_id,capacidad) VALUES (:r,99,:z,4)"), {'r': Config.RESTAURANT_ID, 'z': zone})
            return True
        except IntegrityError:
            return False
    zones = ['1', '1'] if by_zone else ['1', '2']
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(insert, zones)) == [False, True]


def test_concurrent_mode_change_and_insert_preserve_a_valid_state(client):
    def change():
        with engine.begin() as c:
            c.execute(text("UPDATE restaurantes SET numeracion_por_zona=true WHERE id=:r"), {'r': Config.RESTAURANT_ID})
    def insert():
        try:
            with engine.begin() as c:
                c.execute(text("INSERT INTO mesas (restaurant_id,id,ubicacion_id,capacidad) VALUES (:r,1,'2',4)"), {'r': Config.RESTAURANT_ID})
        except IntegrityError:
            pass
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(lambda f: f(), [change, insert]))
    with engine.connect() as c:
        assert c.scalar(text("SELECT numeracion_por_zona FROM restaurantes WHERE id=:r"), {'r': Config.RESTAURANT_ID})
        assert c.scalar(text("SELECT count(*) FROM mesas WHERE restaurant_id=:r AND id=1"), {'r': Config.RESTAURANT_ID}) in (1, 2)


def test_concurrent_renumbering_cannot_create_global_duplicates(client):
    def renumber(pk):
        try:
            with engine.begin() as connection:
                connection.execute(text('UPDATE mesas SET id=99 WHERE restaurant_id=:r AND pk=:pk'), {'r': Config.RESTAURANT_ID, 'pk': pk})
            return True
        except IntegrityError:
            return False
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(renumber, [1, 11])) == [False, True]


def test_legacy_requests_and_cross_tenant_pks_are_rejected(client, db_session):
    assert client.delete('/api/v1/mesas/1').status_code == 410
    assert client.patch('/api/v1/mesas/1', json={'id': 2}).status_code == 410
    assert client.post('/api/v1/reservas', json={'mesa_ids': [1]}).status_code == 422
    plan = client.get('/api/v1/ubicaciones/1/plano').json()
    payload = {k: plan[k] for k in ('version', 'ancho', 'alto')}
    payload['posiciones'] = [{'id': p['pk'], 'x': p['x'], 'y': p['y']} for p in plan['posiciones']]
    import json
    assert client.put('/api/v1/ubicaciones/1/plano', data={'datos': json.dumps(payload)}).status_code == 400
    columns = [c.name for c in __import__('alchify.database.models', fromlist=['Restaurant']).Restaurant.__table__.columns if c.name != 'id']
    names = ','.join(columns)
    db_session.execute(text(f"INSERT INTO restaurantes (id,{names}) SELECT 'other-tables-test',{names} FROM restaurantes WHERE id=:r ON CONFLICT (id) DO NOTHING"), {'r': Config.RESTAURANT_ID})
    db_session.execute(text("INSERT INTO ubicaciones (restaurant_id,id,nombre) VALUES ('other-tables-test','1','Sala')"))
    other_pk = db_session.scalar(text("INSERT INTO mesas (restaurant_id,id,ubicacion_id,capacidad) VALUES ('other-tables-test',1,'1',4) RETURNING pk"))
    db_session.commit()
    assert client.delete(f'/api/v1/mesas/por-pk/{other_pk}').status_code == 404
    assert client.patch(f'/api/v1/mesas/por-pk/{other_pk}', json={'id': 3, 'capacidad': 4, 'ubicacion_id': '1'}).status_code == 404
    from test_postgresql_migration import futuro
    reservation = __import__('alchify.database.repository', fromlist=['PostgresRepository']).PostgresRepository().crear_reserva_confirmada(futuro(), 2, 'Tenant', '600100992', '1', '810992')
    assert reservation['ok']
    with pytest.raises(IntegrityError):
        db_session.execute(text('INSERT INTO reservas_mesas (restaurant_id,reserva_id,mesa_pk,inicio,fin) VALUES (:r,:reservation,:pk,:start,:end)'),
            {'r': Config.RESTAURANT_ID, 'reservation': reservation['reserva_id'], 'pk': other_pk, 'start': futuro(), 'end': futuro(15)})
    db_session.rollback()


def test_migration_roundtrip_preserves_table_identity_positions_and_assignments(repository, db_session):
    from alembic import command
    from alembic.config import Config as AlembicConfig
    from test_postgresql_migration import futuro

    reservation = repository.crear_reserva_confirmada(futuro(), 2, 'Migration', '600100991', '1', '810991')
    assert reservation['ok']
    with engine.begin() as connection:
        connection.execute(text('UPDATE mesas SET id=90, plano_x=0.25, plano_y=0.75 WHERE pk=:pk'), {'pk': reservation['mesa_pks'][0]})
        tables = connection.execute(text('SELECT pk,id,restaurant_id,ubicacion_id,plano_x,plano_y FROM mesas ORDER BY pk')).all()
        assignments = connection.execute(text('SELECT restaurant_id,reserva_id,mesa_pk,inicio,fin FROM reservas_mesas')).all()
    config = AlembicConfig(str(Path(__file__).resolve().parents[1] / 'alembic.ini'))
    config.set_main_option('sqlalchemy.url', engine.url.render_as_string(hide_password=False).replace('%', '%%'))
    try:
        command.downgrade(config, 'f5b8c9d0e1f2')
        with engine.connect() as connection:
            assert connection.scalar(text('SELECT mesa_id FROM reservas_mesas')) == 90
        command.upgrade(config, 'head')
        with engine.connect() as connection:
            assert connection.execute(text('SELECT pk,id,restaurant_id,ubicacion_id,plano_x,plano_y FROM mesas ORDER BY pk')).all() == tables
            assert connection.execute(text('SELECT restaurant_id,reserva_id,mesa_pk,inicio,fin FROM reservas_mesas')).all() == assignments
            assert not connection.scalar(text('SELECT numeracion_por_zona FROM restaurantes WHERE id=:r'), {'r': Config.RESTAURANT_ID})
    finally:
        command.upgrade(config, 'head')
