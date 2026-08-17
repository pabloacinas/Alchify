# AlchifyBackend

Backend del asistente conversacional para un restaurante. El núcleo reutilizable vive en `alchify/`; la personalización de este repositorio vive en `restaurant/`.

## Estructura

- `alchify/`: LLM, reservas, voz, telefonía y SQLite.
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

La aplicación crea `database/alchi_restaurante.db` y sincroniza las zonas de `restaurant.config` al inicializarla. `alchify/database/schema.sql` es el esquema versionado.

```powershell
# Pruebas locales: no requieren red, Gemini ni Twilio.
python scripts/run_local_tests.py

# Pruebas externas Gemini Live/Twilio, solo bajo demanda.
$env:RUN_EXTERNAL_TESTS = "1"
python -m unittest tests.test_live_exhaustive_real tests.test_integracion -v
```

## Adaptar a otro restaurante

1. Edita `restaurant/config.py`.
2. Sustituye carta, horario y assets dentro de `restaurant/`.
3. Configura secretos y Twilio.
4. Elimina la base runtime si quieres una inicialización limpia.
5. Ejecuta la batería local y, si procede, las pruebas externas.

No hace falta modificar `alchify/` para cambiar los elementos básicos del restaurante.
