# Carta fija canónica y transición de los servicios activos

La carta fija procede solo de PostgreSQL. Los documentos generales y el menú del
día siguen siendo independientes. Voz recibe la carta activa al abrir y reconstruir
sesión; WhatsApp por turno. No hay nueva caché ni clasificación gastronómica.
Las modalidades apagadas no impiden informar sobre la carta de sala.

## Preparación e importación

Destinos de esta operación: `alchi-burger`, `caprichos-oviedo`,
`caprichos-salinas`. Artesa Ferrol queda excluido.

Alchi Burger mantiene sus 87 productos, IDs, precios y booleanos. Los archivos
`Restaurantes/RestaurantesBackend/data/catalogs/caprichos-*.json` contienen 73
productos por restaurante. Son una importación histórica explícita, no una fuente
alternativa consultada en runtime. Incluyen los tamaños de hamburguesas, sabores
de croquetas, huevos rotos y el menú fijo Mar y Montaña para dos. No incluyen
tamaños marcados no disponibles ni pescados sin producto/precio concreto. El menú
del día no se convierte en productos de pedido.

Con conexión administrativa al tenant correcto y desde el backend:

```powershell
python -m scripts.import_catalog data/catalogs/caprichos-oviedo.json --source COPIA_VIGENTE_carta.md
# Tras verificar el resultado, añadir --apply. Repetir para Salinas.
```

La huella SHA-256 debe coincidir con la fuente. El dry-run no escribe; aplicar
inserta en una transacción con auditoría y sin habilitar pedidos. Una repetición
omite productos idénticos; diferencias o nombres duplicados abortan sin sobrescribir.
No usar una base de producción para las pruebas.

## Publicación y retirada

El destino `active` del workflow selecciona exactamente los tres servicios
anteriores y es el destino de los pushes automáticos. Los destinos manuales se
conservan. Se exige suite correcta, misma imagen por servicio, revisión lista,
`/health/live` y `/health/ready`. No hay migración de esquema.

Después de importar y desplegar, desde el backend y con el tenant correcto:

```powershell
python -m scripts.retire_menu_documents --backup-dir RUTA_FUERA_DEL_CONTEXTO
# Verificar los respaldos y repetir con --apply.
```

La herramienta comprueba la importación de Caprichos y conserva bytes y metadatos
antes de retirar `context/carta.md` y, cuando exista, `context/carta-bebidas.md`.
Usa la baja existente: deshabilitar manifiesto, borrar objeto con comprobación de
versión y retirar su fila. No borrar recursos manualmente sin actualizar manifiesto.
Los respaldos nunca deben volver a registrarse como contexto de respaldo automático.
Ante una reversión que necesite documentos, restaurar sus objetos y manifiestos
desde el respaldo antes de usar una versión antigua.

## Contratos y aceptación

Las líneas se normalizan y validan aunque falten datos personales. Las inválidas
no sustituyen la comanda válida. Las respuestas públicas incluyen nombres
verificados. Un ID ajeno se informa como inexistente, sin nombres de otro tenant.
`productos_no_disponibles` distingue `no_existe`, `inactivo` y
`no_habilitado_pedidos`; `errores` identifica campos, sin incluir sus valores.
El backend vuelve a validar precios y disponibilidad al preparar y registrar.
Los errores del borrador no generan otra respuesta correctiva interna. Un fallo
al confirmar el registro conserva esa protección para evitar anunciar éxito.

Reproducir sin confirmar pedidos reales: entrantes; carnes y pescados; croquetas y
el complemento más barato que cubra el mínimo; sangría; y cambio domicilio/recogida
añadiendo después únicamente nombre o pago. En la llamada 397, el ID 44 era
Verdejo por copa, no sangría; 56 y 57 eran sangrías deshabilitadas. El modelo dispone
ahora de los nombres y booleanos reales desde el inicio. Estos datos no garantizan
por sí solos que toda interpretación semántica sea correcta.

Las pruebas incluyen PostgreSQL desechable y migrado, importaciones repetidas y
conflictivas, aislamiento, errores antes de completar datos, contexto largo,
menú diario y reproducción de audio tras errores sin regeneración interna.
Las pruebas reales de Gemini/Twilio/WhatsApp requieren autorización expresa.
Los ocho segundos de recuperación, VAD, interrupciones y confirmaciones no cambian.
