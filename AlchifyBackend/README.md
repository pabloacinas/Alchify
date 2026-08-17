# AlchifyBackend

Backend del asistente conversacional para un restaurante. El núcleo reutilizable vive en `alchify/`; la personalización de este repositorio vive en `restaurant/`.

## Estructura

- `alchify/`: LLM, reservas, voz, telefonía y persistencia PostgreSQL.
- `restaurant/config.py`: nombre, saludo, zonas, límites y textos de marca. El horario operativo se lee de `restaurant/resources/horario.pdf`.
- `restaurant/resources/`: carta y horario del restaurante.
- `restaurant/assets/`: audios propios de telefonía.
- `database/`: bases SQLite generadas en runtime (no versionadas).
- `scripts/`: utilidades y la batería local.
- `tests/`: pruebas unitarias, integración local y pruebas externas opt-in.

## Instalación

Desde `AlchifyBackend`:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Crea `private_secrets.py` junto a este README para las credenciales de Google Cloud y Twilio. El archivo no se versiona.

## Ejecución

```powershell
# Chat de texto
python -m alchify.main --texto

# Voz local con Gemini Live
python -m alchify.main --voz

# FastAPI/Twilio
uvicorn alchify.telephony.server:app --port 5050
```

Para Twilio, expón el puerto con `ngrok http 5050` y configura el webhook de voz hacia `/voice`. El WebSocket de audio está en `/media` y WhatsApp en `/whatsapp/reply`.

## Base de datos y pruebas

La aplicación usa PostgreSQL y Alembic. Para desarrollo, Compose crea la base `alchify`; las pruebas de persistencia usan una base independiente llamada `alchify_test`.

```powershell
# Arrancar PostgreSQL y crear la base de pruebas una sola vez.
docker compose up -d postgres
docker compose exec postgres createdb -U alchify alchify_test

# Migrar la base de pruebas y ejecutar la batería local.
$env:TEST_DATABASE_URL = "postgresql+psycopg://alchify:alchify_local@localhost:5432/alchify_test"
$env:DATABASE_URL = $env:TEST_DATABASE_URL
python -m alembic upgrade head
python scripts/run_local_tests.py

# Pruebas Gemini Live, solo bajo demanda.
$env:RUN_EXTERNAL_TESTS = "1"
python -m pytest -q tests/test_live_exhaustive_real.py tests/test_integracion.py
```

## Adaptar a otro restaurante

1. Edita `restaurant/config.py`.
2. Sustituye carta, horario y assets dentro de `restaurant/`.
3. Configura secretos y Twilio.
4. Ejecuta las migraciones y la batería local; si procede, las pruebas externas.

No hace falta modificar `alchify/` para cambiar los elementos básicos del restaurante.
