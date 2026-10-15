# Tutorial: gestionar suscripciones y pagos

La gestión comercial se hace desde **Alchify Administrador**. Tú acuerdas las condiciones, diseñas el plan, creas la contratación y envías su enlace al cliente. Stripe recoge la tarjeta y cobra; Alchify incorpora automáticamente los excesos de consumo en las renovaciones. **Stripe Tax está desactivado por defecto** y se activa expresamente en cada contratación.

## 1. Preparar Stripe y la instalación una sola vez

Antes de generar enlaces reales, aplica la migración de facturación `a6c9d0e1f2a3` y cualquier revisión posterior mediante el Job de migraciones del backend. Comprueba que Alembic head y `Config.EXPECTED_SCHEMA_REVISION` coinciden. Después publica backend, administrador y aplicación del cliente, en ese orden. Consulta [build.md](build.md) para el flujo de publicación habitual. Este tutorial no ejecuta despliegues.

El usuario SQL del administrador necesita lectura, inserción y actualización en las cuatro tablas nuevas de facturación, además de sus permisos existentes en contratos y auditoría. El propietario puede aplicar `Restaurantes/RestaurantesBackend/scripts/grant_billing_role.sql` con `psql -v billing_role=NOMBRE_DEL_ROL -f Restaurantes/RestaurantesBackend/scripts/grant_billing_role.sql`. Repite para el rol del backend si sus permisos por defecto no incluyen las tablas nuevas. No se cambia el esquema desde las aplicaciones.

### Variables del administrador

En **Vercel → proyecto Alchify Administrador → Settings → Environment Variables**, configura estas variables de servidor y redespliega:

| Variable | Qué escribir |
| --- | --- |
| `STRIPE_SECRET_KEY` | Clave secreta de Stripe del entorno elegido: pruebas o real. Se obtiene en Stripe Workbench / API keys. |
| `STRIPE_WEBHOOK_SECRET` | Secreto de firma `whsec_…` del destino de eventos creado más abajo. No es la clave API. |
| `BILLING_PUBLIC_URL` | Origen público del administrador, por ejemplo `https://admin.alchify.co`, sin ruta. Se utiliza para el regreso desde Checkout. |
| `BILLING_BRIDGE_SECRET` | Un secreto aleatorio compartido con el backend para autenticar las bajas del cliente. |

No hace falta una clave pública de Stripe en el navegador: el cliente paga en la página alojada de Stripe. No escribas claves en los planes ni en archivos versionados. Para desarrollo local, los nombres están en `AlchifyAdministrador/.env.example`; utiliza `.env.local` y una base de pruebas.

### Variables de cada restaurante

En el administrador abre **Configuración → Infraestructura**, selecciona el servicio del restaurante y configura:

| Variable | Qué escribir |
| --- | --- |
| `BILLING_ADMIN_URL` | La URL pública del administrador, por ejemplo `https://admin.alchify.co`. |
| `BILLING_BRIDGE_SECRET` | Exactamente el mismo secreto que en el administrador. |

Guarda con el flujo habitual de Infraestructura para crear la revisión de Cloud Run. Repite en cada restaurante. Estas variables permiten comunicar la baja a Stripe desde **Mi Plan**. La clave secreta de Stripe permanece únicamente en el administrador. La URL debe usar HTTPS; localmente se permite `http://localhost:PUERTO`.

### Crear el webhook

En **Stripe → Workbench → Webhooks / destinos de eventos**, crea un destino para los eventos de tu cuenta:

1. URL: `https://admin.alchify.co/api/stripe/webhook`, sustituyendo el dominio por el tuyo.
2. Usa la versión API **`2026-09-30.endive`**, correspondiente al SDK instalado.
3. Selecciona los siguientes eventos:

   ```text
   checkout.session.completed
   checkout.session.expired
   customer.subscription.created
   customer.subscription.updated
   customer.subscription.deleted
   invoice.created
   invoice.finalized
   invoice.paid
   invoice.payment_failed
   invoice.payment_action_required
   invoice.voided
   invoice.marked_uncollectible
   charge.refunded
   charge.dispute.created
   ```

4. Copia su secreto de firma en `STRIPE_WEBHOOK_SECRET` de Vercel.
5. Si Vercel tiene protección de despliegue u otra autenticación externa, asegúrate de que Stripe puede llamar al webhook y el backend puede llamar a `/api/stripe/operations`. Estos endpoints tienen sus propias firmas; las pantallas administrativas siguen exigiendo sesión.

Los entornos de pruebas y real tienen claves y destinos diferentes. Usa una instalación/base de pruebas separada para ensayar: las suscripciones y sus identificadores no se trasladan entre entornos cambiando una clave. Primero comprueba allí el alta, una renovación con excesos y una baja. [Documentación de webhooks de Stripe](https://docs.stripe.com/webhooks).

## 2. Diseñar el plan acordado con el cliente

1. Entra en **Planes** y crea un plan, o duplica uno existente para personalizarlo.
2. Escribe el nombre, descripción y moneda. Se admiten EUR, GBP y USD.
3. Configura los componentes contratados: cuota mensual, contador, unidades incluidas mensuales y precio de cada unidad de exceso. Activa los componentes que correspondan.
4. Guarda el plan antes de crear la suscripción.

Por ejemplo: cuota fija de **100 €/mes**, **100 minutos incluidos** y **0,10 € por minuto de exceso**. Si varios componentes usan el mismo contador, sus inclusiones se suman y deben tener el mismo precio de exceso. Un add-on habilitado también suma su cuota e inclusiones.

La contratación Stripe conserva una copia de estas condiciones. Editar después el catálogo no cambia lo que se cobra a un cliente ya contratado. Para un nuevo precio o alcance, acuerda el cambio y crea una nueva contratación cuando termine la anterior; esta versión no ofrece cambios de precio ni prorrateos de contratos Stripe activos.

## 3. Crear la suscripción manualmente

Dentro del plan, utiliza **Nueva suscripción o pool**:

1. En **Cobro**, elige **Stripe · pendiente hasta el primer pago**.
2. Indica el nombre visible del acuerdo, si quieres personalizarlo.
3. Selecciona la periodicidad: 1, 3, 6, 12 o 24 meses. La cuota mensual y las unidades incluidas se multiplican por el número de meses.
4. Escribe el **Correo del pagador**.
5. Selecciona uno o varios restaurantes. Varios restaurantes forman un pool con un único pagador y una única bolsa de consumo.
6. Deja **Usar Stripe Tax (opcional)** sin marcar, salvo que quieras activarlo y ya hayas preparado Stripe Tax.
7. Pulsa **Crear suscripción**. Se abrirá **Pagos**.

El acuerdo queda **Pendiente de primer pago**. Todavía no hay una suscripción activa de Stripe ni se sustituye el acuerdo local anterior. El comienzo del ciclo lo determina el primer pago confirmado por Stripe, con sus instantes exactos en UTC. La cuota fija debe ser mayor que cero.

Un restaurante no puede tener dos contratos Stripe vigentes ni dos contrataciones pendientes a la vez. Si creaste un borrador equivocado, cancélalo en **Pagos** antes de crear otro.

## 4. Generar y enviar el enlace

1. En **Pagos**, localiza la tarjeta de la suscripción por su número, nombre y pagador.
2. Pulsa **Generar enlace de pago**.
3. Utiliza **Abrir enlace** para revisarlo y **Copiar enlace** para enviarlo al cliente por tu canal habitual. Alchify no envía este mensaje por ti.
4. El cliente introduce sus datos y tarjeta en Stripe Checkout y paga la primera cuota.
5. El webhook confirma el pago, activa el acuerdo y asigna sus restaurantes. Si tenían un acuerdo local, se cierra su pertenencia anterior conservando el historial.

Volver a la página de pago completado no activa el contrato por sí solo: hace falta la confirmación de Stripe. El enlace tiene una fecha de caducidad visible. **Regenerar enlace** invalida el anterior. No regeneres un enlace ya pagado: usa **Sincronizar con Stripe** si el pago todavía no aparece.

## 5. Cómo funcionan los cobros y los gastos variables

Los importes variables son **excesos de los contadores comerciales del plan**, calculados con los precios que has acordado. No se trasladan directamente al cliente las facturas internas de Twilio, Google u otros proveedores.

Las mediciones reales de voz, SMS y WhatsApp registradas por el backend alimentan el consumo. No necesitas pasar esos excesos a Stripe manualmente. Los eventos con origen `demo` se excluyen de los cobros Stripe.

Con el ejemplo de 100 €/mes y 100 minutos incluidos:

| Momento | Consumo cerrado | Cobro, con Stripe Tax desactivado |
| --- | --- | --- |
| Primer pago | Todavía no hay ciclo anterior | 100 € de cuota anticipada. |
| Primera renovación | Se usaron 250 minutos: 150 de exceso × 0,10 € | Una factura de 115 €: 100 € del nuevo ciclo + 15 € del anterior. |
| Baja al final del ciclo siguiente | Quedan 8 € de excesos | Liquidación final de 8 €, sin otra cuota fija. |

Cada periodo tiene inicio inclusivo y fin exclusivo. En Stripe se usan sus fechas y horas exactas, comunes para todas las sedes del pool. El panel incorpora los excesos a la factura de renovación mientras está en borrador y después la finaliza. El cálculo del ciclo queda guardado para que los reintentos conserven los mismos importes.

En **Consumo** puedes consultar la estimación y corregir eventos; estos cambios quedan auditados. Una corrección o medición que llega después del cierre no modifica una factura ya calculada. Si afecta a un cobro emitido, revisa en Stripe la rectificación o devolución necesaria: esta versión no genera automáticamente facturas rectificativas ni devoluciones. Las facturas sincronizadas son la referencia del importe finalmente cobrado, incluidos los impuestos si activaste Stripe Tax.

## 6. Dar de baja desde el cliente

El cliente entra en la aplicación del restaurante, abre **Mi Plan**, pulsa **Solicitar baja al vencimiento** y después **Confirmar baja al vencimiento**, revisando la fecha indicada.

- La baja puede solicitarse en cualquier momento y se hace efectiva al vencimiento del ciclo. Hasta entonces el acuerdo sigue vigente.
- En un pool, solo se da de baja la sede autenticada. Mientras queden otras sedes, se mantiene la cuota y la bolsa del contrato.
- Cuando todas las sedes han solicitado la baja, Alchify programa la cancelación de Stripe al vencimiento y después liquida los excesos finales.
- Si no se consigue avisar a Stripe, la solicitud queda guardada como pendiente de sincronización. Aparece en **Pagos → Operaciones pendientes** para reintentarla; conviene resolverla antes del vencimiento.

Las bajas individuales de las sedes y sus fechas se muestran también en la tarjeta de la contratación en **Pagos**.

## 7. Cancelar manualmente como administrador

En **Pagos**, localiza el acuerdo y elige:

- **Cancelar al vencimiento**: termina el contrato completo y todas sus sedes al final del periodo vigente. Conserva las bajas individuales anteriores si su fecha es más temprana.
- **Cancelar inmediatamente**: termina el contrato completo ahora y liquida sus excesos pendientes. No devuelve automáticamente la cuota ya pagada ni la prorratea.

En contratos Stripe, en ambos casos se evita una nueva cuota fija y se cobran únicamente los excesos finales pendientes. La liquidación usa el método de pago guardado de la suscripción. Si no existen excesos, no se crea esa factura. Una contratación pendiente sin pagar se cancela invalidando su enlace. Los acuerdos locales siguen sin generar cobros.

Las cancelaciones y los impagos son estados comerciales: no apagan automáticamente voz, SMS o WhatsApp. Si necesitas detener un servicio técnico, utiliza su configuración operativa por separado.

## 8. Consultar facturas y resolver incidencias

En **Pagos → Facturas y cobros** puedes ver el estado, total, importe cobrado, **Abrir / pagar factura** y **PDF**, cuando Stripe facilita esos enlaces. No compartas el enlace del panel administrativo: comparte el enlace de Checkout o el de la factura correspondiente.

Ante un cobro fallido o una autenticación adicional de tarjeta, revisa la factura en Stripe y facilita al cliente su enlace de pago. Los reintentos de tarjeta, las comunicaciones de Stripe y el comportamiento tras impagos se configuran en Stripe Billing. El panel muestra el estado y no cambia por ello la configuración técnica del restaurante.

Si el panel y Stripe difieren, pulsa **Sincronizar con Stripe**. Para una operación fallida, usa **Reintentar operación** en la lista inferior. Los eventos fallidos de Stripe tienen **Reintentar evento**; también puedes reenviarlos desde Workbench. Reintentar utiliza el mismo identificador y comprueba las líneas existentes para evitar duplicados. Si la factura se finalizó antes de incorporar los excesos, se muestra un error para revisión; no se añade silenciosamente otro cobro.

Devoluciones y disputas quedan en la auditoría; sus importes y resolución se gestionan en Stripe. La sección de facturas conserva el total y el importe pagado de la factura, no constituye un informe neto de devoluciones.

## 9. Activar Stripe Tax cuando lo necesites

La configuración se hace en **dos lugares**:

1. **Stripe → Settings → Tax**, accesible en [Configuración de Stripe Tax](https://dashboard.stripe.com/settings/tax). Completa la dirección de tu actividad, la categoría fiscal predeterminada adecuada y los registros fiscales de las jurisdicciones correspondientes. El Checkout pide dirección de facturación y permite recoger la identificación fiscal del cliente.
2. **Alchify Administrador**, en la contratación concreta. Marca **Usar Stripe Tax (opcional)** al crearla, o pulsa **Activar Stripe Tax** en su tarjeta de **Pagos**.

No hay un campo para escribir manualmente un porcentaje de IVA en Alchify. Al activar Stripe Tax, Stripe determina los impuestos aplicables con los datos configurados. Los precios de esta integración son **sin impuestos incluidos**: cuando proceda, Stripe los añade por encima de la cuota y los excesos. Por ejemplo, una base de 115 € sería 139,15 € si correspondiera un 21 %; no se presupone ese porcentaje para todos los clientes.

Activar Tax en una contratación todavía sin pagar invalida el enlace anterior: genera otro para que el Checkout refleje la nueva opción. En contratos activos, el cambio afecta a las próximas facturas; no reescribe las emitidas. **Desactivar Stripe Tax** vuelve a deshabilitar el cálculo automático para las próximas facturas. El ajuste no cambia las obligaciones fiscales de tu actividad. [Configuración oficial de Stripe Tax](https://docs.stripe.com/tax/set-up).

## 10. Qué pasa con los acuerdos existentes

Los acuerdos anteriores conservan el modo **local**, sin cobros automáticos ni migración a Stripe. Para empezar a cobrar uno, diseña el plan y crea una nueva contratación Stripe siguiendo los pasos anteriores. Al confirmar el primer pago se sustituye la pertenencia local, conservando su historial.

No cambies identificadores Stripe ni condiciones congeladas directamente en PostgreSQL. El administrador, sus operaciones pendientes y los webhooks constituyen el flujo de gestión. **Auditoría** permite consultar las solicitudes, activaciones, cierres de ciclos y cancelaciones.
