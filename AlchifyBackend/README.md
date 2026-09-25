# AlchifyBackend

Backend conversacional multi-restaurante. Una sola imagen se despliega en un
servicio de Cloud Run distinto por restaurante; cada servicio fija su tenant
mediante `RESTAURANT_ID` y comparte PostgreSQL con el resto.

## Fuentes de configuración

- PostgreSQL: restaurantes, mensajes, horarios, ubicaciones, mesas y manifiesto de recursos.
- Cloud Storage: prompt, instrucciones, documentos PDF/Markdown/texto y saludo WAV.
- Cloud Run: identidad del restaurante, bucket, configuración técnica y credenciales mediante variables de entorno.

El runtime carga una instantánea completa al arrancar. Si falta una dependencia
obligatoria, `/health/ready` no queda disponible. Los datos generales y los
ajustes de voz, saludo y transferencia modificados desde la aplicación se
guardan por restaurante en Cloud SQL y se refrescan en cada instancia. Los
recursos y la configuración técnica de Cloud Run siguen sujetos a la revisión.

`ALCHIFY_MODE=integrated` delega las reservas conversacionales en
`INTEGRATED_PROVIDER`. CoverManager es el primer provider disponible y puede
probarse con `COVERMANAGER_TRANSPORT=mock`; ese transporte está prohibido en
producción.

## Modo asturiano de Alchi

`ALCHI_ASTURIAN_MODE=false` conserva la personalidad habitual. Al activarlo, el
backend añade al prompt una personalidad festiva de asturiano central y un
recordatorio final para la llamada Live. No se guarda en los recursos del
restaurante: apagar la variable recupera el comportamiento estándar sin editar
`prompts/system.md`.

## Cierre tras una gestión

`COLGAR_LLAMADA=false` hace que, tras crear, modificar o cancelar una reserva,
el asistente pregunte si puede ayudar con algo más y mantenga abierta la llamada.
Con `COLGAR_LLAMADA=true` conserva el cierre automático histórico. Las
transferencias a un camarero siguen cerrando el stream para que Twilio pueda
continuar con la transferencia.

## Saludo horario

Cuando `SALUDO_GRABACION=false`, el saludo pregrabado se elige según la hora local del restaurante: entre las
06:00 y las 12:59 usa `audio/buenos_dias`, entre las 13:00 y las 20:59,
`audio/buenas_tardes`; el resto del día, `audio/buenas_noches`. Cada carpeta
contiene `greeting_<voz>.wav`. Si una variante no existe, se usa como respaldo
`audio/greeting.wav`.

Con `SALUDO_GRABACION=true`, Gemini Live genera el saludo dinámico y no se
declara ni se carga ningún recurso `greeting_audio`. Esta variable y las de
voz y transferencia son valores iniciales; una edición posterior desde
Ajustes → Asistente tiene prioridad. Para cambiar al saludo grabado debe
existir un recurso WAV registrado y legible.

## Desarrollo

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt -r requirements-dev.txt
Copy-Item .env.example .env
docker compose up -d postgres
alembic upgrade head
```

Para recursos locales se puede configurar `RESTAURANT_ASSETS_DIR`; producción
exige `RESTAURANT_ASSETS_BUCKET` y usa Application Default Credentials.

El alta de un restaurante se realiza con un manifiesto, sin modificar código:

```powershell
$env:RESTAURANT_ID = "mi-restaurante"
python scripts/bootstrap_restaurant.py scripts/restaurant.manifest.example.json
python -m alchify.database.seed
```

El segundo comando crea el usuario inicial indicado por `INITIAL_APP_USERNAME`
y `INITIAL_APP_PASSWORD`. Para los tres restaurantes de demostración también
inserta, solo si faltan, los ejemplos de plan descritos más abajo.

## Ejecución y pruebas

```powershell
uvicorn alchify.telephony.server:app --host 0.0.0.0 --port 8080
python -m pytest -q
```

Las pruebas PostgreSQL requieren una URL cuyo nombre de base contenga `test` o
`pytest`:

```powershell
$env:TEST_DATABASE_URL = "postgresql+psycopg://.../alchify_test"
python -m pytest -q tests/test_postgresql_migration.py tests/test_multirestaurant.py
```

Consulta [multi-restaurant.md](../docs/multi-restaurant.md) para migración,
onboarding, despliegue, seguridad y rollback.

Consulta [build.md](../docs/build.md) para publicar producción mediante la skill
`build` de Codex.

Consulta [planes-y-consumo.md](../docs/planes-y-consumo.md) para configurar planes,
ciclos, add-ons, mediciones y pools compartidos. Los planes son informativos y
no bloquean voz ni mensajería; la capa no procesa pagos.
