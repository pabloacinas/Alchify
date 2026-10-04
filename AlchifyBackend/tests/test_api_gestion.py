"""Pruebas de integración de la API V1 contra PostgreSQL real."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update

from alchify.database.models import Mesa, Reserva, ReservaMesa, NotificationEvent, MessageDelivery
from alchify.database.repository import PostgresRepository
from alchify.telephony.server import app
from alchify.restaurant.runtime import SchedulePeriod, configure_restaurant, get_restaurant_config


@pytest.fixture
def client(db_session):
    client = TestClient(app)
    response = client.post(
        "/api/v1/auth/login",
        json={"username": "alchiburger", "password": "alchiburger", "client_type": "web"},
    )
    assert response.status_code == 200, response.text
    client.headers.update({"Authorization": f"Bearer {response.json()['access_token']}"})
    return client


def _fecha_hora_abierta() -> tuple[str, str]:
    ahora = datetime.now(ZoneInfo("Europe/Madrid"))
    config = get_restaurant_config()
    open_days = {item.weekday for item in config.schedule_periods if item.period_type == "kitchen"}
    for offset in range(2, 30):
        candidata = (ahora + timedelta(days=offset)).date()
        if candidata.weekday() not in open_days:
            continue
        hour = next(
            item.start_time.strftime("%H:%M")
            for item in reversed(config.schedule_periods)
            if item.period_type == "kitchen" and item.weekday == candidata.weekday()
        )
        return candidata.isoformat(), hour
    raise AssertionError("No se encontró un día abierto de prueba")


def test_ocupacion_manual_bloquea_disponibilidad_y_liberar_finaliza(client, db_session):
    antes = datetime.now(timezone.utc)
    response = client.post('/api/v1/reservas/ocupacion', json={'ubicacion_id': '1', 'mesa_pks': [1, 2]})
    assert response.status_code == 201, response.text
    ocupacion = response.json()
    inicio = datetime.fromisoformat(ocupacion['inicio'].replace('Z', '+00:00'))
    fin = datetime.fromisoformat(ocupacion['fin'].replace('Z', '+00:00'))
    assert antes <= inicio <= datetime.now(timezone.utc)
    assert fin - inicio == timedelta(minutes=get_restaurant_config().reservation_duration_minutes)
    assert ocupacion['tipo'] == 'ocupacion_manual'
    assert ocupacion['nombre'] == 'Ocupación manual'
    assert ocupacion['telefono'] == ''
    assert ocupacion['estado'] == 'confirmada'
    assert {mesa['id'] for mesa in ocupacion['mesas']} == {1, 2}
    assert db_session.scalar(select(NotificationEvent)) is None
    assert db_session.scalar(select(MessageDelivery)) is None

    ahora = client.get('/api/v1/disponibilidad/mesas/ahora', params={'ubicacion_id': '1'})
    assert ahora.status_code == 200, ahora.text
    mesa = next(item for item in ahora.json()['mesas'] if item['id'] == 1)
    assert mesa['disponible'] is False
    assert mesa['conflicto']['tipo'] == 'ocupacion_manual'
    # The shared allocator used by the assistant must also exclude the tables.
    db_session.execute(update(Mesa).where(Mesa.id.notin_([1, 2])).values(activa=False))
    db_session.commit()
    libres = PostgresRepository().encontrar_combinacion_mesas_disponibles(inicio, fin, 1, ubicacion_id='1')
    assert libres == []
    duplicada = client.post('/api/v1/reservas/ocupacion', json={'ubicacion_id': '1', 'mesa_pks': [1]})
    assert duplicada.status_code == 409, duplicada.text

    agenda = client.get('/api/v1/reservas', params={'desde': ocupacion['fecha_local'], 'hasta': ocupacion['fecha_local']})
    assert agenda.status_code == 200
    assert ocupacion['id'] not in [item['id'] for item in agenda.json()['items']]
    assert PostgresRepository().obtener_reserva_por_codigo(ocupacion['codigo_confirmacion']) is None
    assert client.patch(f"/api/v1/reservas/{ocupacion['id']}", json={'nombre': 'Cambio'}).status_code == 409
    assert client.post(f"/api/v1/reservas/{ocupacion['id']}/cancelacion", json={'notificar': True}).status_code == 409

    liberada = client.post(f"/api/v1/reservas/{ocupacion['id']}/finalizacion")
    assert liberada.status_code == 200, liberada.text
    assert liberada.json()['estado'] == 'finalizada'
    assert liberada.json()['finalizada_en'] is not None
    assert client.post(f"/api/v1/reservas/{ocupacion['id']}/finalizacion").status_code == 200
    mesas = client.get('/api/v1/disponibilidad/mesas/ahora', params={'ubicacion_id': '1'}).json()['mesas']
    assert all(item['disponible'] for item in mesas if item['id'] in {1, 2})


def test_ocupar_respeta_reservas_posteriores_sin_bloqueos_parciales(client, db_session):
    inicio = datetime.now(timezone.utc) + timedelta(minutes=30)
    futura = PostgresRepository().crear_reserva_confirmada(
        inicio, 2, 'Reserva posterior', '600123456', '1', modo_asignacion='manual', mesa_pks=[2], origen='aplicacion',
    )
    assert futura['ok']
    response = client.post('/api/v1/reservas/ocupacion', json={'ubicacion_id': '1', 'mesa_pks': [1, 2]})
    assert response.status_code == 409, response.text
    assert db_session.scalar(select(Reserva).where(Reserva.tipo == 'ocupacion_manual')) is None
    ahora = client.get('/api/v1/disponibilidad/mesas/ahora', params={'ubicacion_id': '1'}).json()['mesas']
    assert next(item for item in ahora if item['id'] == 1)['disponible']
    assert db_session.get(Reserva, futura['reserva_id']).estado == 'confirmada'


@pytest.mark.parametrize('payload,status', [
    ({'ubicacion_id': '1', 'mesa_pks': []}, 422),
    ({'ubicacion_id': '1', 'mesa_pks': [1, 1]}, 422),
    ({'ubicacion_id': '1', 'mesa_pks': [-1]}, 422),
    ({'ubicacion_id': '1', 'mesa_pks': [99999]}, 404),
    ({'ubicacion_id': '1', 'mesa_pks': [11]}, 400),
    ({'ubicacion_id': '1', 'mesa_pks': [1], 'restaurant_id': 'other'}, 422),
])
def test_ocupar_valida_mesas_y_tenant(client, payload, status):
    response = client.post('/api/v1/reservas/ocupacion', json=payload)
    assert response.status_code == status, response.text


def test_ocupacion_caduca_y_no_admite_mesas_inactivas(client, db_session):
    db_session.execute(update(Mesa).where(Mesa.id == 1).values(activa=False))
    db_session.commit()
    assert client.post('/api/v1/reservas/ocupacion', json={'ubicacion_id': '1', 'mesa_pks': [1]}).status_code == 409
    response = client.post('/api/v1/reservas/ocupacion', json={'ubicacion_id': '1', 'mesa_pks': [2]})
    assert response.status_code == 201
    ocupacion = response.json()
    fin = datetime.fromisoformat(ocupacion['fin'].replace('Z', '+00:00'))
    repo = PostgresRepository()
    assert repo.finalizar_reservas_vencidas(fin + timedelta(seconds=1)) == 1
    assert repo.obtener_reserva_por_id(ocupacion['id'])['estado'] == 'finalizada'
    mesas = repo.consultar_disponibilidad_mesas(fin, fin + timedelta(hours=1), ubicacion_id='1')
    assert next(item for item in mesas if item['id'] == 2)['disponible']


def test_ocupacion_concurrente_solo_crea_un_bloqueo(client, db_session):
    def ocupar(_):
        return client.post('/api/v1/reservas/ocupacion', json={'ubicacion_id': '1', 'mesa_pks': [1]})
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(ocupar, range(2)))
    assert sorted(result.status_code for result in results) == [201, 409]
    assert len(db_session.scalars(select(Reserva).where(Reserva.tipo == 'ocupacion_manual')).all()) == 1


def test_ocupacion_distingue_mesas_con_el_mismo_numero_en_distintas_zonas(client):
    assert client.patch('/api/v1/ajustes/mesas', json={'numeracion_por_zona': True}).status_code == 200
    terrace = client.post('/api/v1/mesas', json={'id': 1, 'capacidad': 4, 'ubicacion_id': '2'})
    assert terrace.status_code == 201, terrace.text
    table = terrace.json()
    occupation = client.post('/api/v1/reservas/ocupacion', json={'ubicacion_id': '2', 'mesa_pks': [table['pk']]})
    assert occupation.status_code == 201, occupation.text
    assert occupation.json()['mesas'][0]['pk'] == table['pk']
    dining = client.get('/api/v1/disponibilidad/mesas/ahora', params={'ubicacion_id': '1'}).json()['mesas']
    assert next(item for item in dining if item['id'] == 1)['disponible']
    terrace_tables = client.get('/api/v1/disponibilidad/mesas/ahora', params={'ubicacion_id': '2'}).json()['mesas']
    assert not next(item for item in terrace_tables if item['pk'] == table['pk'])['disponible']


def test_ocupacion_exige_autenticacion_y_modo_completo(client, monkeypatch):
    from alchify.config import Config
    headers = client.headers.pop('Authorization')
    assert client.post('/api/v1/reservas/ocupacion', json={'ubicacion_id': '1', 'mesa_pks': [1]}).status_code == 401
    assert client.get('/api/v1/disponibilidad/mesas/ahora', params={'ubicacion_id': '1'}).status_code == 401
    client.headers['Authorization'] = headers
    monkeypatch.setattr(Config, 'ALCHIFY_MODE', 'integrated')
    assert client.post('/api/v1/reservas/ocupacion', json={'ubicacion_id': '1', 'mesa_pks': [1]}).status_code == 403


def test_openapi_mantiene_health_y_webhooks_fuera_de_api(client):
    paths = app.openapi()["paths"]

    assert "/api/v1/reservas" in paths
    assert "/api/v1/auth/login" in paths
    assert "/api/v1/disponibilidad" in paths
    assert "/api/v1/ubicaciones" in paths
    assert "/api/v1/mesas" in paths
    assert "/health/live" in paths
    assert "/health/ready" in paths
    assert "/voice" in paths
    assert "/whatsapp/reply" in paths
    assert client.get("/health/live").json() == {"status": "ok"}


def test_api_crud_es_atomico_idempotente_y_con_aviso_fallido(client, db_session, monkeypatch):
    fecha, hora = _fecha_hora_abierta()
    payload = {
        "fecha": fecha,
        "hora": hora,
        "personas": 2,
        "nombre": "Panel API",
        "telefono": "+34 600 100 200",
        "ubicacion_id": "1",
    }

    comprobantes = []
    cancelaciones = []

    def solicitar_comprobante(*args):
        comprobantes.append(args)
        return {
            "solicitado": True,
            "aceptado": False,
            "canal": "whatsapp",
            "error": "envio_no_programado",
        }

    def solicitar_cancelacion(*args):
        cancelaciones.append(args)
        return {
            "solicitado": True,
            "aceptado": False,
            "canal": "whatsapp",
            "error": "envio_no_programado",
        }

    monkeypatch.setattr(
        "alchify.reservations.management_service.solicitar_comprobante_reserva",
        solicitar_comprobante,
    )
    monkeypatch.setattr(
        "alchify.reservations.management_service.solicitar_cancelacion",
        solicitar_cancelacion,
    )
    creada = client.post("/api/v1/reservas", json={**payload, "notificar": True})
    assert creada.status_code == 201, creada.text
    detalle = creada.json()
    reserva_id = detalle["id"]
    assert detalle["ubicacion"]["id"] == "1"
    assert detalle["mesas"]
    assert detalle["inicio"].endswith(("Z", "+00:00"))
    assert detalle["fecha_local"] == fecha
    assert detalle["aviso_cliente"]["aceptado"] is False

    listado = client.get(
        "/api/v1/reservas",
        params={"desde": fecha, "hasta": fecha, "q": "Panel API"},
    )
    assert listado.status_code == 200, listado.text
    assert [item["id"] for item in listado.json()["items"]] == [reserva_id]

    modificada = client.patch(
        f"/api/v1/reservas/{reserva_id}",
        json={"personas": 3, "notificar": True},
    )
    assert modificada.status_code == 200, modificada.text
    assert modificada.json()["personas"] == 3
    assert modificada.json()["codigo_confirmacion"] != detalle["codigo_confirmacion"]
    assert modificada.json()["aviso_cliente"]["canal"] == "whatsapp"
    assert len(comprobantes) == 2
    assert comprobantes[-1][3:5] == (3, "+34 600 100 200")

    cancelada = client.post(f"/api/v1/reservas/{reserva_id}/cancelacion", json={"notificar": True})
    assert cancelada.status_code == 200, cancelada.text
    assert cancelada.json()["estado"] == "cancelada"
    assert cancelada.json()["aviso_cliente"]["canal"] == "whatsapp"
    assert cancelaciones == [("+34 600 100 200", "Panel API")]

    segunda_cancelacion = client.post(f"/api/v1/reservas/{reserva_id}/cancelacion")
    assert segunda_cancelacion.status_code == 200, segunda_cancelacion.text
    assert segunda_cancelacion.json()["estado"] == "cancelada"


def test_asignacion_manual_permite_deficit_y_bloquea_solapes(client, db_session):
    fecha, hora = _fecha_hora_abierta()
    hora_reserva = (
        datetime.strptime(f"{fecha} {hora}", "%Y-%m-%d %H:%M") + timedelta(minutes=30)
    ).strftime("%H:%M")
    creada = client.post(
        "/api/v1/reservas",
        json={
            "fecha": fecha,
            "hora": hora_reserva,
            "personas": 6,
            "nombre": "Déficit permitido",
            "telefono": "+34 600 100 210",
            "ubicacion_id": "1",
            "modo_asignacion": "manual",
            "mesa_pks": [1],
        },
    )
    assert creada.status_code == 201, creada.text
    detalle = creada.json()
    assert detalle["modo_asignacion"] == "manual"
    assert detalle["capacidad_asignada"] < detalle["personas"]
    assert detalle["saldo_capacidad"] < 0
    assert detalle["aviso_capacidad"] is True

    disponibilidad = client.get(
        "/api/v1/disponibilidad/mesas",
        params={"fecha": fecha, "hora": hora_reserva, "ubicacion_id": "1"},
    )
    assert disponibilidad.status_code == 200, disponibilidad.text
    mesa = next(item for item in disponibilidad.json()["mesas"] if item["id"] == 1)
    assert mesa["disponible"] is False
    assert mesa["ocupada_en_hora_consultada"] is True
    assert mesa["conflicto"]["reserva_id"] == detalle["id"]
    assert mesa["conflicto"]["codigo_confirmacion"] == detalle["codigo_confirmacion"]

    # El plano de mesas refleja únicamente la ocupación en el instante elegido.
    # La validación de una nueva reserva completa se comprueba por separado.
    disponibilidad_previa = client.get(
        "/api/v1/disponibilidad/mesas",
        params={"fecha": fecha, "hora": hora, "ubicacion_id": "1", "solo_instante": True},
    )
    assert disponibilidad_previa.status_code == 200, disponibilidad_previa.text
    mesa_previa = next(item for item in disponibilidad_previa.json()["mesas"] if item["id"] == 1)
    assert mesa_previa["disponible"] is True
    assert mesa_previa["ocupada_en_hora_consultada"] is False
    assert mesa_previa["conflicto"] is None

    solapada = client.post(
        "/api/v1/reservas",
        json={
            "fecha": fecha,
            "hora": hora,
            "personas": 1,
            "nombre": "Solape",
            "telefono": "+34 600 100 211",
            "ubicacion_id": "1",
            "modo_asignacion": "manual",
            "mesa_pks": [1],
        },
    )
    assert solapada.status_code == 409


def test_edicion_completa_y_finalizacion_liberan_mesas(client, db_session):
    fecha, hora = _fecha_hora_abierta()
    creada = client.post(
        "/api/v1/reservas",
        json={
            "fecha": fecha,
            "hora": hora,
            "personas": 2,
            "nombre": "Antes",
            "telefono": "+34 600 100 220",
            "ubicacion_id": "1",
            "modo_asignacion": "manual",
            "mesa_pks": [2],
        },
    )
    assert creada.status_code == 201, creada.text
    reserva_id = creada.json()["id"]
    editada = client.patch(
        f"/api/v1/reservas/{reserva_id}",
        json={"nombre": "Después", "telefono": "+34 600 100 221", "mesa_pks": [3]},
    )
    assert editada.status_code == 200, editada.text
    assert editada.json()["nombre"] == "Después"
    assert editada.json()["telefono"] == "+34 600 100 221"
    assert [mesa["id"] for mesa in editada.json()["mesas"]] == [3]

    ahora = datetime.now(ZoneInfo("Europe/Madrid"))
    inicio = ahora - timedelta(minutes=5)
    fin = ahora + timedelta(hours=1)
    db_session.execute(
        update(Reserva).where(Reserva.id == reserva_id).values(inicio=inicio, fin=fin)
    )
    db_session.execute(
        update(ReservaMesa).where(ReservaMesa.reserva_id == reserva_id).values(inicio=inicio, fin=fin)
    )
    db_session.commit()

    finalizada = client.post(f"/api/v1/reservas/{reserva_id}/finalizacion")
    assert finalizada.status_code == 200, finalizada.text
    assert finalizada.json()["estado"] == "finalizada"
    assert finalizada.json()["finalizada_en"] is not None
    repetida = client.post(f"/api/v1/reservas/{reserva_id}/finalizacion")
    assert repetida.status_code == 200
    ocupacion = db_session.execute(
        select(ReservaMesa).where(ReservaMesa.reserva_id == reserva_id)
    ).scalar_one()
    assert ocupacion.fin < fin


def test_editar_reserva_manual_conservando_mesa_no_colisiona_consigo_misma(client):
    fecha, hora = _fecha_hora_abierta()
    creada = client.post(
        "/api/v1/reservas",
        json={
            "fecha": fecha,
            "hora": hora,
            "personas": 2,
            "nombre": "Antes",
            "telefono": "+34 600 100 230",
            "ubicacion_id": "1",
            "modo_asignacion": "manual",
            "mesa_pks": [2],
        },
    )
    assert creada.status_code == 201, creada.text
    reserva_id = creada.json()["id"]

    editada = client.patch(
        f"/api/v1/reservas/{reserva_id}",
        json={
            "nombre": "Después",
            "modo_asignacion": "manual",
            "mesa_pks": [2],
        },
    )

    assert editada.status_code == 200, editada.text
    assert editada.json()["nombre"] == "Después"
    assert [mesa["id"] for mesa in editada.json()["mesas"]] == [2]


def test_edicion_recalcula_fin_con_la_duracion_configurada(client):
    from dataclasses import replace

    config = get_restaurant_config()
    configure_restaurant(replace(config, reservation_duration_minutes=180))
    fecha, hora = _fecha_hora_abierta()
    creada = client.post(
        "/api/v1/reservas",
        json={
            "fecha": fecha,
            "hora": hora,
            "personas": 2,
            "nombre": "Duración",
            "telefono": "+34 600 100 223",
            "ubicacion_id": "1",
        },
    )
    assert creada.status_code == 201, creada.text

    editada = client.patch(
        f"/api/v1/reservas/{creada.json()['id']}",
        json={"nombre": "Duración editada"},
    )

    assert editada.status_code == 200, editada.text
    inicio = datetime.fromisoformat(editada.json()["inicio"])
    fin = datetime.fromisoformat(editada.json()["fin"])
    assert fin - inicio == timedelta(hours=3)


def test_consultar_agenda_finaliza_reservas_cuya_duracion_ha_terminado(client, db_session):
    fecha, hora = _fecha_hora_abierta()
    creada = client.post(
        "/api/v1/reservas",
        json={
            "fecha": fecha,
            "hora": hora,
            "personas": 2,
            "nombre": "Finalización automática",
            "telefono": "+34 600 100 222",
            "ubicacion_id": "1",
            "modo_asignacion": "manual",
            "mesa_pks": [2],
        },
    )
    assert creada.status_code == 201, creada.text
    reserva_id = creada.json()["id"]

    ahora = datetime.now(ZoneInfo("Europe/Madrid"))
    inicio = ahora - timedelta(hours=2)
    fin = ahora - timedelta(minutes=5)
    db_session.execute(update(Reserva).where(Reserva.id == reserva_id).values(inicio=inicio, fin=fin))
    db_session.execute(
        update(ReservaMesa).where(ReservaMesa.reserva_id == reserva_id).values(inicio=inicio, fin=fin)
    )
    db_session.commit()

    agenda = client.get(
        "/api/v1/reservas",
        params={"desde": inicio.date().isoformat(), "hasta": ahora.date().isoformat()},
    )
    assert agenda.status_code == 200, agenda.text
    reserva = next(item for item in agenda.json()["items"] if item["id"] == reserva_id)
    assert reserva["estado"] == "finalizada"
    assert reserva["finalizada_en"] is not None

    db_session.expire_all()
    ocupacion = db_session.execute(
        select(ReservaMesa).where(ReservaMesa.reserva_id == reserva_id)
    ).scalar_one()
    assert ocupacion.fin == fin


def test_consultar_agenda_conserva_reserva_que_ya_empezo_pero_sigue_en_curso(client, db_session):
    fecha, hora = _fecha_hora_abierta()
    creada = client.post(
        "/api/v1/reservas",
        json={
            "fecha": fecha,
            "hora": hora,
            "personas": 2,
            "nombre": "Reserva en curso",
            "telefono": "+34 600 100 224",
            "ubicacion_id": "1",
            "modo_asignacion": "manual",
            "mesa_pks": [2],
        },
    )
    assert creada.status_code == 201, creada.text
    reserva_id = creada.json()["id"]

    ahora = datetime.now(ZoneInfo("Europe/Madrid"))
    inicio = ahora - timedelta(minutes=5)
    fin = ahora + timedelta(hours=1)
    db_session.execute(update(Reserva).where(Reserva.id == reserva_id).values(inicio=inicio, fin=fin))
    db_session.execute(
        update(ReservaMesa).where(ReservaMesa.reserva_id == reserva_id).values(inicio=inicio, fin=fin)
    )
    db_session.commit()

    agenda = client.get(
        "/api/v1/reservas",
        params={"desde": ahora.date().isoformat(), "hasta": ahora.date().isoformat()},
    )

    assert agenda.status_code == 200, agenda.text
    reserva = next(item for item in agenda.json()["items"] if item["id"] == reserva_id)
    assert reserva["estado"] == "confirmada"
    assert reserva["finalizada_en"] is None
    db_session.expire_all()
    ocupacion = db_session.execute(
        select(ReservaMesa).where(ReservaMesa.reserva_id == reserva_id)
    ).scalar_one()
    assert ocupacion.fin == fin


def test_listado_usa_cursor_estable(client, db_session):
    fecha, hora = _fecha_hora_abierta()
    for indice in range(2):
        response = client.post(
            "/api/v1/reservas",
            json={
                "fecha": fecha,
                "hora": hora,
                "personas": 2,
                "nombre": f"Cursor {indice}",
                "telefono": f"+34 600 100 2{indice:02d}",
                "ubicacion_id": "1",
            },
        )
        assert response.status_code == 201, response.text

    primera = client.get(
        "/api/v1/reservas",
        params={"desde": fecha, "hasta": fecha, "limit": 1},
    )
    assert primera.status_code == 200, primera.text
    datos = primera.json()
    assert len(datos["items"]) == 1
    assert datos["next_cursor"]

    segunda = client.get(
        "/api/v1/reservas",
        params={"desde": fecha, "hasta": fecha, "limit": 1, "cursor": datos["next_cursor"]},
    )
    assert segunda.status_code == 200, segunda.text
    assert len(segunda.json()["items"]) == 1
    assert segunda.json()["items"][0]["id"] != datos["items"][0]["id"]


def test_disponibilidad_respeta_ubicacion_y_validacion(client, db_session):
    fecha, hora = _fecha_hora_abierta()
    comedor = client.get(
        "/api/v1/disponibilidad",
        params={"fecha": fecha, "hora": hora, "personas": 2, "ubicacion_id": "1"},
    )
    assert comedor.status_code == 200, comedor.text
    assert comedor.json()["disponible"] is True
    assert all(mesa["id"] <= 10 for mesa in comedor.json()["mesas"])

    terraza = client.get(
        "/api/v1/disponibilidad",
        params={"fecha": fecha, "hora": hora, "personas": 2, "ubicacion_id": "2"},
    )
    assert terraza.status_code == 200, terraza.text
    assert terraza.json()["ubicacion"]["id"] == "2"
    assert all(mesa["id"] >= 11 for mesa in terraza.json()["mesas"])

    inexistente = client.get(
        "/api/v1/disponibilidad",
        params={"fecha": fecha, "hora": hora, "personas": 2, "ubicacion_id": "99"},
    )
    assert inexistente.status_code == 404
    assert inexistente.json()["code"] == "ubicacion_no_encontrada"


def test_inventario_mesas_permite_crear_modificar_y_retirar(client, db_session):
    creada = client.post(
        "/api/v1/mesas",
        json={"id": 90, "capacidad": 2, "ubicacion_id": "1"},
    )
    assert creada.status_code == 201, creada.text
    pk = creada.json()["pk"]
    assert creada.json() == {"pk": pk, "id": 90, "capacidad": 2, "activa": True, "ubicacion_id": "1"}

    modificada = client.patch(
        f"/api/v1/mesas/por-pk/{pk}",
        json={"id": 91, "capacidad": 8, "ubicacion_id": "2"},
    )
    assert modificada.status_code == 200, modificada.text
    assert modificada.json() == {"pk": pk, "id": 91, "capacidad": 8, "activa": True, "ubicacion_id": "2"}

    retirada = client.delete(f"/api/v1/mesas/por-pk/{pk}")
    assert retirada.status_code == 204, retirada.text
    assert all(mesa["id"] != 91 for mesa in client.get("/api/v1/mesas").json())
    assert db_session.scalar(select(Mesa).where(Mesa.id == 91)) is None


def test_eliminar_mesa_borra_sus_asignaciones_y_permite_reutilizar_numero(client, db_session):
    creada_mesa = client.post(
        "/api/v1/mesas",
        json={"id": 92, "capacidad": 4, "ubicacion_id": "1"},
    )
    assert creada_mesa.status_code == 201, creada_mesa.text
    pk = creada_mesa.json()["pk"]

    fecha, hora = _fecha_hora_abierta()
    creada_reserva = client.post(
        "/api/v1/reservas",
        json={
            "fecha": fecha,
            "hora": hora,
            "personas": 4,
            "nombre": "Mesa protegida",
            "telefono": "+34 600 100 292",
            "ubicacion_id": "1",
            "modo_asignacion": "manual",
            "mesa_pks": [pk],
        },
    )
    assert creada_reserva.status_code == 201, creada_reserva.text
    reserva_id = creada_reserva.json()["id"]

    retirada = client.delete(f"/api/v1/mesas/por-pk/{pk}")
    assert retirada.status_code == 204, retirada.text
    assert db_session.scalar(select(Mesa).where(Mesa.id == 92)) is None
    assert db_session.scalar(select(ReservaMesa).where(ReservaMesa.mesa_pk == pk)) is None
    assert db_session.get(Reserva, reserva_id) is not None
    recreada = client.post('/api/v1/mesas', json={"id": 92, "capacidad": 2, "ubicacion_id": "2"})
    assert recreada.status_code == 201, recreada.text
    assert client.get(f'/api/v1/reservas/{reserva_id}').json()['mesas'] == []


def test_eliminar_mesas_inactivas_y_ultima_mesa_admite_arranque_vacio(client, db_session):
    from alchify.restaurant.runtime import load_restaurant_config
    db_session.execute(update(Mesa).values(activa=False))
    db_session.commit()
    ids = db_session.scalars(select(Mesa.pk)).all()
    for mesa_id in ids:
        response = client.delete(f'/api/v1/mesas/por-pk/{mesa_id}')
        assert response.status_code == 204, response.text
    assert db_session.scalar(select(Mesa)) is None
    assert client.get('/api/v1/mesas').json() == []
    assert client.get('/api/v1/ubicaciones/1/plano').json()['posiciones'] == []
    config = load_restaurant_config(resource_reader=lambda path: (
        get_restaurant_config().greeting_wavs['buenos_dias'] if path.endswith('.wav') else b'Hola {restaurant_name}'
    ))
    assert config.tables == ()


def test_api_rechaza_hora_pasada_del_dia_actual(client, db_session, monkeypatch):
    # El día actual del entorno puede ser un día de cierre; para probar
    # específicamente la comparación de hora, se mantiene el horario real y
    # se abre sólo el conjunto de días de la fixture.
    from dataclasses import replace
    config = get_restaurant_config()
    ranges = [(item.start_time, item.end_time) for item in config.schedule_periods if item.period_type == "kitchen" and item.weekday == 2]
    configure_restaurant(replace(
        config,
        schedule_periods=tuple(
            SchedulePeriod(day, "kitchen", start, end)
            for day in range(7) for start, end in ranges
        ),
    ))
    ahora = datetime.now(ZoneInfo("Europe/Madrid"))
    response = client.post(
        "/api/v1/reservas",
        json={
            "fecha": ahora.date().isoformat(),
            "hora": ahora.strftime("%H:%M"),
            "personas": 2,
            "nombre": "Hora pasada",
            "telefono": "+34 600 100 299",
            "ubicacion_id": "1",
        },
    )

    assert response.status_code == 400
    assert response.json()["code"] == "fecha_hora_pasada"


def test_alta_concurrente_http_devuelve_un_409(client, db_session):
    # Dejar una única mesa de dos plazas para forzar la carrera sobre la
    # restricción EXCLUDE real de PostgreSQL.
    db_session.execute(
        update(Mesa)
        .where(Mesa.ubicacion_id == "1", Mesa.id != 6)
        .values(activa=False)
    )
    db_session.commit()
    fecha, hora = _fecha_hora_abierta()
    payload_base = {
        "fecha": fecha,
        "hora": hora,
        "personas": 2,
        "telefono": "+34 600 100 298",
        "ubicacion_id": "1",
    }
    authorization = client.headers["Authorization"]

    def alta(indice: int):
        thread_client = TestClient(app)
        try:
            return thread_client.post(
                "/api/v1/reservas",
                json={**payload_base, "nombre": f"Carrera {indice}"},
                headers={"Authorization": authorization},
            )
        finally:
            thread_client.close()

    with ThreadPoolExecutor(max_workers=2) as executor:
        responses = list(executor.map(alta, (1, 2)))

    assert sorted(response.status_code for response in responses) == [201, 409]
    assert sum(response.json().get("code") == "sin_disponibilidad" for response in responses) == 1
