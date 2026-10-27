# Guion de pruebas manuales de reservas y pedidos

Realizar solo con autorización para usar Twilio/Gemini y el restaurante de prueba.
Una llamada, mensaje o registro de pedido en producción es real. No ejecutar
como parte de pytest ni borrar el histórico para preparar otra conversación.
Ver [pruebas](../../../docs/pruebas.md) para suites y aislamiento de PostgreSQL.

## Preparación

- Identificar tenant, servicio, número y aplicación; no asumir que «Alchi Burger»
  es el nombre visible actual de `alchi-burger`.
- Verificar readiness y que la revisión usa contexto, carta y políticas correctos.
- Tener cocina abierta; usar una excepción puntual si se necesita una prueba hoy.
- Preparar carta con productos admitidos, solo carta, variantes y precios conocidos.
- Revisar mensajes habilitados, SID y destinatarios. Con avisos apagados no esperar
  aceptación/listo/enviado; las respuestas del chatbot siguen siendo otra función.
- Para entorno local usar el puerto/host real y configurar firmas/webhooks; no
  copiar el antiguo ejemplo fijo `5050` o desactivar validaciones para probar.

## Reservas

1. Crear una reserva con fecha/hora, personas, ubicación, nombre y contacto.
   No inventar ubicaciones. El número capturado puede utilizarse sin dictarlo.
2. Comprobar resumen y aceptación en turno posterior antes de la escritura.
   Distinguir la confirmación del cliente de la revisión manual del restaurante.
3. Cambiar fecha/hora y observaciones, comprobando propuesta nueva y disponibilidad.
4. Probar un solape y una selección ambigua de reservas por WhatsApp.
5. Rechazar con motivo o aceptar desde Avisos, y verificar disponibilidad y versión.
6. Cancelar/finalizar por el flujo correspondiente y revisar mesas y eventos.

No tratar una respuesta WhatsApp «CONFIRMAR» posterior al comprobante como un
paso universal de alta: la confirmación necesaria pertenece al flujo conversacional.

## Pedidos por llamada y WhatsApp

1. Solicitar recogida con productos reales de la carta; comprobar cantidades,
   pago presencial y que no solicita dirección, fecha programada ni comensales.
2. Verificar que dice/muestra el total del backend en euros antes de confirmar.
3. Cambiar la comanda o pago; exigir otro resumen y otra aceptación.
4. Confirmar y comprobar una sola referencia, pedido, líneas y evento en Avisos.
5. Crear domicilio: pedir vía/número, localidad y código postal; piso/puerta según
   corresponda. Tarjeta requiere indicar datáfono al repartidor.
6. Probar cocina cerrada, importe inferior al mínimo, producto inexistente,
   ambiguo y de solo carta; ninguno debe provocar un registro inválido.
7. Aceptar/rechazar una pendiente y marcar el final correcto desde la app.
   Doble pulsación y otro dispositivo no deben repetir la transición.
8. Cambiar el precio/indicador de un producto tras un pedido registrado y comprobar
   que la comanda histórica se conserva. No editar ese pedido por conversación.
9. Con mensajes configurados, verificar aceptación/final, callbacks y deduplicación.
   Una entrega incierta se revisa antes de repetir; no simular fallos enviando a
   teléfonos reales no autorizados.

## Audio, transferencia y diagnóstico

Comprobar una interrupción con consulta informativa y retomar el flujo correcto;
ruido/silencio y petición de repetición; cierre según `COLGAR_LLAMADA`; y transferencia
solo tras solicitud o aceptación del cliente y resultado correcto de la herramienta.
No confundir la transcripción con prueba perceptual de calidad del audio.

Registrar revisión, hora con zona, referencia y resultado esperado/observado.
En logs usar `restaurant_id`/`call_sid` y no copiar teléfonos, credenciales ni
contenido de clientes a documentos versionados. Las pruebas de recepción/push
requieren también dispositivos e integraciones configurados.
