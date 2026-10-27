# Pruebas y verificación

Comandos del repositorio revisados el 27 de octubre de 2026. Esta guía no es un
registro de ejecución: un comando o un recuento histórico no acredita que la
versión actual haya pasado las pruebas.

## Suites por componente

Ejecutar cada comando desde la carpeta indicada, con sus dependencias instaladas.

| Componente | Comprobaciones |
|---|---|
| `Restaurantes/RestaurantesBackend` | `python -m pytest -q`; integración PostgreSQL con `TEST_DATABASE_URL` |
| `Restaurantes/RestaurantesRealtimeTest` | `python -m pytest`; sesiones del menú separadas y con coste potencial de Gemini |
| `AlchifyAdministrador` | `npm run lint`, `npm run typecheck`, `npm test`, `npm run build` |
| `AlchifyAplicacion/Web` | `npm run lint`, `npm run typecheck`, `npm test`, `npm run export:web` |
| `AlchifyWeb` | `npm run lint`, `npm run build`; demos: `node --experimental-strip-types --test tests/demo-data.test.mjs` |
| `Clinicas/ClinicasBackend` | `python -m pytest -q` con PostgreSQL local desechable; ver su [guía](../Clinicas/ClinicasBackend/docs/verification.md) |

No hay paquetes MCP/Video Studio presentes para ejecutar sus antiguas suites.
Las pruebas de frontends usan mocks; no sustituyen migraciones reales ni una
prueba del transporte Twilio. No usar producción como base de pruebas.

## PostgreSQL de restaurantes

Crear una base exclusivamente de pruebas cuyo nombre contenga `test` o `pytest`.
No utilizar la base de desarrollo con datos que deban conservarse. Las fixtures
truncan tablas y la de instalación limpia borra y recrea el esquema `public`.

Desde `Restaurantes/RestaurantesBackend`, con una URL local preparada:

```powershell
$env:TEST_DATABASE_URL = 'postgresql+psycopg://USUARIO:CONTRASENA@127.0.0.1:PUERTO/alchify_test'
$env:DATABASE_URL = $env:TEST_DATABASE_URL
python -m alembic upgrade head
python -m pytest -q
```

La URL de ejemplo debe sustituirse por la base desechable real. Sin
`TEST_DATABASE_URL`, los tests que necesitan PostgreSQL se omiten; no presentar
esa ejecución como validación de integridad, migración o concurrencia.
Las pruebas bloquean adaptadores de envío. No habilitar Twilio/Gemini reales
para hacer pasar una prueba unitaria.

Pruebas enfocadas de pedidos y esquema:

```powershell
python -m pytest -q tests/test_pedidos_carta.py tests/test_pedidos.py tests/test_postgresql_migration.py
python -m pytest -q tests/test_environment_catalog.py tests/test_deployment_environment.py
```

Cubren los indicadores de producto y la compatibilidad de clientes anteriores,
precios exactos, mínimo, dirección, cambios de propuesta, confirmación posterior,
histórico, idempotencia, bloqueo concurrente, estados, eventos/outbox, callbacks
y APIs. Ver también `test_manual_confirmation.py` para reservas.

## Prueba de aceptación de pedidos

Usar un restaurante de pruebas identificado y un horario de cocina abierto.
Para un día cerrado, crear una excepción de cocina para esa fecha; no cambiar
el calendario semanal por una prueba puntual. La excepción también afecta a reservas.

1. Preparar carta con productos activos habilitados y otros de solo carta.
2. Probar por llamada y WhatsApp: consulta, ambigüedad, datos, resumen con total,
   corrección, nueva confirmación y una sola referencia tras registro exitoso.
3. Verificar rechazo bajo el mínimo, cocina cerrada y producto no habilitado.
4. Recogida no pide dirección; domicilio exige vía/número, localidad y código postal.
5. Comprobar Avisos, aceptación/rechazo, doble decisión y avance al final correcto.
6. Separar leído de gestión y comprobar una segunda sesión/dispositivo.
7. Con avisos desactivados, no esperar mensajes de aceptación/final. Conversar
   por WhatsApp y recibir el acuse de registro no requiere esas seis plantillas.
8. Con SID aprobados y avisos habilitados, comprobar transporte, variables,
   callbacks y despacho periódico; no provocar reenvíos de resultados inciertos.

Las pruebas reales registran pedidos y pueden enviar mensajes o consumir voz/IA.
Requieren autorización explícita y no se ejecutan como parte de esta guía.
No hay edición ni cancelación conversacional del pedido después del registro.

## Aceptación conversacional de carta y recuperación

Los casos de las llamadas 395/396 se conservan en
`tests/test_pedidos_context_and_recovery.py`. Las pruebas locales verifican datos,
contratos, presupuesto, cancelación, contexto y preservación de escrituras; no
certifican por sí solas el razonamiento del modelo ni el transporte telefónico.
Con autorización expresa para una sesión de pruebas real, comprobar:

| Caso | Datos de prueba y resultado esperado |
|---|---|
| Entrantes y precio | Croquetas 10,50 €, mínimo 20 €, tortos 9,50 €, tabla 16 € y un entrante de 2 €. Al pedir otro entrante lo más barato posible para alcanzar el mínimo, la carta completa está disponible y se recomienda el de 9,50 €, sin confundir búsqueda con disponibilidad. |
| Varios platos | Pedir carne y pescado, con aliases y descripciones. El modelo recibe todos los productos y sus IDs, sin buscar la frase conjunta ni inventar elecciones. |
| Datos parciales | Cambiar solo el pago conserva nombre y dirección; una corrección genera otro identificador de propuesta. |
| Aclaración de puerta | Un «sí» a «tercero B, ¿correcto?» no se interpreta automáticamente como aceptación del pedido completo. |
| Proveedor bloqueado | Simular envío o generación sin audio; agotar ocho segundos provoca una sola recuperación, conservando el estado y rechazando mensajes antiguos. |
| Registro previo al fallo | El pedido ya registrado conserva su referencia y solo existe una fila, incluso si falla la respuesta de voz. |
| Recuperación agotada | El aviso local se reproduce con Gemini no disponible y después se cierra la llamada. |

No habilitar `RUN_EXTERNAL_TESTS=1` para la verificación local ordinaria.

## Publicación

GitHub Actions ejecuta el backend antes de obtener credenciales cloud y aplicar
migraciones. Exigir workflow `success`, revisión lista y `/health/live` y
`/health/ready` correctos; después verificar los frontends dependientes `Ready`.
Una exportación local no despliega Vercel y un despliegue web no actualiza una APK
ya instalada. Ver [build.md](build.md).
