# Planes, consumo y pools compartidos

## Alcance

`Mi Plan` y `Consumo` son vistas comerciales e informativas. La configuración
técnica de cada restaurante es la única que habilita voz, SMS, WhatsApp y
chatbot; ningún plan o componente bloquea un servicio. Alcanzar un límite
incluido tampoco bloquea: el uso posterior se registra como exceso.

Los acuerdos locales conservan el cálculo informativo. Las nuevas contrataciones
Stripe cobran cuota anticipada y excesos del periodo anterior en la renovación;
sus condiciones se guardan en un snapshot. Stripe Tax es opcional, desactivado
por defecto. Véase el [tutorial de suscripciones y pagos](tutorial-suscripciones-y-pagos.md).
Los ejemplos y cambios SQL de esta guía se refieren a acuerdos locales;
gestiona contratos Stripe desde el administrador.

## Modelo de datos

| Tabla | Responsabilidad |
| --- | --- |
| `billing_plans` | Catálogo de planes. `name`, `description` y `currency` son editables. |
| `billing_plan_components` | Cuotas, inclusiones, precios de exceso y add-ons de un plan. |
| `billing_subscriptions` | Plan contratado, nombre visible opcional, fecha de alta y periodicidad. |
| `billing_subscription_restaurants` | Periodos de pertenencia de cada restaurante a una suscripción o pool. |
| `billing_usage_events` | Mediciones idempotentes por restaurante, contador y fecha. |
| `billing_payment_operations` | Operaciones de pago y sus reintentos/idempotencia. |
| `billing_cycles` | Cierres de ciclo con condiciones y cálculos conservados. |
| `billing_invoices` | Facturas, importes y estado de cobro del servicio Alchify. |
| `billing_stripe_events` | Recepción y deduplicación de eventos de Stripe. |

Un restaurante solo puede tener una pertenencia vigente a la vez. Una
suscripción puede incluir cualquier número de restaurantes y las pertenencias
cerradas conservan `joined_at` y `left_at` para validar el consumo histórico.

### Contadores disponibles en el ejemplo

| `meter_code` | Unidad visual | Uso |
| --- | --- | --- |
| `voice_minutes` | minutos | Atención telefónica IA |
| `sms_messages` | SMS | Mensajes SMS |
| `whatsapp_messages` | mensajes | WhatsApp normal y asistente IA |
| `whatsapp_chatbot_messages` | mensajes | Interacciones del asistente WhatsApp IA |

Varios componentes pueden aportar unidades al mismo contador. En el plan medio,
el add-on WhatsApp aporta 1.000 mensajes y el asistente IA otros 2.000; por eso
la vista de consumo muestra una bolsa total de 3.000 mensajes al mes.

## Ejemplos incluidos

Los datos orientativos se crean desde `alchify.billing.sample_data` únicamente
si todavía no existen. Una edición posterior en PostgreSQL no se sobrescribe al
reiniciar o volver a ejecutar el seed.

Para cargarlos de forma independiente al alta de usuarios:

```powershell
python -m alchify.billing.sample_data
```

El comando es idempotente y está pensado para ejecutarse una sola vez después
de la migración. Inserta únicamente planes, componentes, suscripciones,
membresías y eventos de demostración ausentes.

### Alchi Burger

- Nombre visible: `Plan Base medio`.
- Periodicidad: mensual.
- Voz: 2.500 min por 199 €/mes; exceso a 0,10 €/min.
- SMS: 500 por 59 €/mes; exceso a 0,14 €/SMS.
- WhatsApp: 1.000 por 19 €/mes; exceso a 0,03 €/mensaje.
- Asistente WhatsApp IA: chatbot y 2.000 mensajes por 49 €/mes; exceso a
  0,03 €/mensaje.
- Fijo mensual total: 326 €.
- Consumo de demostración: 2.740 minutos, 560 SMS y 3.210 mensajes WhatsApp.
- Variable de demostración: 38,70 €; estimación total: 364,70 €.

### Caprichos Salinas y Caprichos Oviedo

- Cada sede tiene una suscripción mensual individual configurada al coste del
  servicio y comienza sin eventos de consumo de demostración.
- Salinas incluye 900 minutos, 315 SMS, 315 mensajes WhatsApp y 315 mensajes de
  chatbot. Cuota fija orientativa: 67 €/mes.
- Oviedo incluye 1.300 minutos, 455 SMS, 455 mensajes WhatsApp y 455 mensajes de
  chatbot. Cuota fija orientativa: 88 €/mes.
- Estos planes pueden convertirse en un pool desde el administrador asignando
  ambas sedes a una misma suscripción.

Los importes y consumos de esta sección son datos de demostración, no una oferta
comercial definitiva.

## Cálculo del ciclo

`starts_on` es el día de anclaje. `billing_interval_months` admite de 1 a 120
meses. El fin y el siguiente inicio se calculan sumando esa cantidad de meses;
si el día no existe en el mes de destino, se usa su último día. Por ejemplo, un
alta el 31 de enero renueva el 28 o 29 de febrero.

En un ciclo de `N` meses:

```text
cuota fija del ciclo = suma(fixed_fee de componentes habilitados) × N
incluido del contador = suma(included_units del contador) × N
exceso = max(consumo - incluido, 0)
variable = exceso × overage_unit_price
estimación actual = cuota fija del ciclo + suma(variable por contador)
```

El periodo local usa la zona horaria del restaurante autenticado. Stripe usa
sus instantes exactos UTC para todas las sedes del pool y admite ciclos de
1, 3, 6, 12 o 24 meses. El inicio es inclusivo y el fin exclusivo.

## Configuración habitual en PostgreSQL

Ejecutar siempre los cambios dentro de una transacción y guardar una copia de
los valores anteriores.

### Personalizar el nombre visible

El nombre de catálogo se conserva en el plan y cada suscripción puede mostrar
otro nombre:

```sql
BEGIN;

UPDATE billing_subscriptions
SET display_name = 'Plan Alchify Asturias', updated_at = now()
WHERE id = 1;

COMMIT;
```

Si `display_name` es `NULL`, la API usa `billing_plans.name`.

### Cambiar fecha o periodicidad

```sql
UPDATE billing_subscriptions
SET starts_on = DATE '2026-08-12',
    billing_interval_months = 6,
    updated_at = now()
WHERE id = 1;
```

La nueva periodicidad afecta tanto a la cuota fija como a las unidades incluidas
del ciclo mostrado.

### Cambiar límites, extras o precios

```sql
UPDATE billing_plan_components
SET included_units = 3000,
    overage_unit_price = 0.09,
    fixed_fee = 219.00
WHERE plan_id = 'base-medio-completo'
  AND code = 'voice';

UPDATE billing_plan_components
SET enabled = false
WHERE plan_id = 'base-medio-completo'
  AND code = 'sms';
```

`enabled = false` solo oculta el componente del acuerdo y del cálculo; no
deshabilita el servicio en la aplicación.

Los componentes que compartan `meter_code` deben usar el mismo
`overage_unit_price`. El cálculo escoge el mayor precio si hubiera una
configuración inconsistente.

### Crear o modificar un pool

```sql
BEGIN;

-- Cerrar la membresía anterior sin borrar su historial.
UPDATE billing_subscription_restaurants
SET left_at = now()
WHERE restaurant_id IN ('caprichos-salinas', 'caprichos-oviedo')
  AND left_at IS NULL;

INSERT INTO billing_subscription_restaurants (subscription_id, restaurant_id, joined_at)
VALUES
  (2, 'caprichos-salinas', now()),
  (2, 'caprichos-oviedo', now());

COMMIT;
```

No se deben borrar los eventos históricos al mover un restaurante. Cada evento
mantiene la suscripción y el restaurante con los que se registró.

## Registrar consumo

El backend registra automáticamente las llamadas atendidas por IA, los envíos
aceptados por Twilio y las interacciones válidas del chatbot cuando el
restaurante tiene una suscripción activa y un contador configurado. Si falta
esa configuración comercial, el servicio continúa sin bloquearse y el evento
queda sin asignar. Los eventos manuales se conservan para ajustes auditados.

La API pública solo lee. Un importador interno, tarea programada o proceso ETL
debe insertar las mediciones provenientes de Google Cloud/Twilio u otro
proveedor. `reference` hace la importación idempotente por suscripción.

```sql
INSERT INTO billing_usage_events (
  subscription_id,
  restaurant_id,
  meter_code,
  quantity,
  occurred_at,
  source,
  reference,
  details
)
VALUES (
  1,
  'alchi-burger',
  'voice_minutes',
  18.50,
  now(),
  'google-cloud-import',
  'gcp:2026-08-31:call-01JABC',
  '{"provider": "google-cloud", "sample": false}'::jsonb
)
ON CONFLICT (subscription_id, reference) DO NOTHING;
```

Para correcciones se recomienda insertar un evento compensatorio únicamente si
se amplía el modelo para admitir cantidades negativas. La versión actual exige
`quantity >= 0`; por tanto, una medición incorrecta se corrige actualizando o
eliminando explícitamente ese evento dentro de una operación auditada.

## API de la aplicación

Ambos endpoints requieren el mismo token Bearer que el resto de la aplicación:

- `GET /api/v1/cuenta/plan`: plan, componentes, fechas, periodicidad y miembros.
- `GET /api/v1/cuenta/consumo`: contadores, fijo, variable, total y desglose del pool.

Si el restaurante no tiene suscripción activa se devuelve `404` con
`code = plan_no_configurado`. La aplicación ofrece reintentar y no altera el
resto de la sesión.

## Despliegue y verificación

```powershell
cd Restaurantes/RestaurantesBackend
alembic upgrade head
python -m alchify.billing.sample_data

$env:TEST_DATABASE_URL = "postgresql+psycopg://.../alchify_test"
python -m pytest -q tests/test_billing.py

cd ..\..\AlchifyAplicacion\Web
npm run typecheck
npm test
npm run export:web
```

La revisión `0a1b2c3d4e5f` introdujo el modelo inicial; no es el head actual.
Consultar [modelo de datos](modelo-de-datos.md) y verificar Alembic/Config.
En producción usar el Job global y [la publicación habitual](build.md), no
ejecutar Alembic o datos de demostración como parte de una prueba del servicio.

## Cobros y límites

El cierre de ciclos, snapshots de condiciones, facturas, auditoría y operaciones
Stripe ya tienen implementación en el administrador. No son una lista de trabajo
pendiente de esta versión. El [tutorial de pagos](tutorial-suscripciones-y-pagos.md)
describe configuración, impuestos opcionales, webhooks y comprobaciones. Activar
pagos reales sigue requiriendo configurar y validar esa integración por separado.

Esto corresponde al cobro del **servicio Alchify**, no del pedido del comensal:
los pedidos de restaurante se pagan presencialmente en efectivo o con tarjeta,
sin Checkout ni captura de datos bancarios. Ningún plan bloquea técnicamente los
canales o los pedidos por agotar una cuota. Las tarifas de ejemplo no acreditan
precios actuales del proveedor ni contratos efectivos de un tenant.
