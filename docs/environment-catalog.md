# Configuración agrupada de los restaurantes

El catálogo compartido contiene metadatos revisados para 87 opciones: clave técnica, etiqueta, descripción en español, grupo y ámbito (production/development/optional). Pytest comprueba su cobertura de config.py y la igualdad con la copia del administrador. Las claves técnicas conservan su nombre para mantener los contratos externos.

Infraestructura muestra doce grupos desplegables, búsqueda por clave/etiqueta/descripción y Variables adicionales para claves desconocidas. Los enlaces a una variable abren su grupo y la destacan. Las descripciones explican unidades, dependencias y el significado de vacío/cero. Los secretos permanecen ocultos. El editor gestiona servicios Cloud Run; las variables propias del administrador permanecen en Vercel.

El guardado y el workflow completan solo ajustes productivos. MESSAGE_MODEL, MAX_MENSAJES_HISTORIAL, MAX_PARTY_SIZE y ambas variables RESERVATION_DURATION_* se eliminan. Un MESSAGE_MODEL histórico configurado se traslada a MESSAGE_CHANNEL si este está vacío. No se vuelven a introducir al completar el catálogo.

AUDIO_OUTPUT_DEVICE, DATABASE_URL, RESTAURANT_ASSETS_DIR y TELEFONIA_PORT se conservan en código para uso local. Las entradas vacías locales se retiran de Cloud Run; TELEFONIA_PORT se retira porque el contenedor productivo usa PORT. Una conexión o ruta local ya configurada se conserva para evitar pérdida silenciosa de configuración. Expo y la cuenta específica de voz siguen disponibles como opciones avanzadas: las entradas vacías no se materializan ni se guardan. Las credenciales regionales y el resto de valores se conservan.

La duración y el máximo general residen en restaurantes.reservation_duration_minutes y restaurantes.max_party_size. Antes de desplegar el backend que elimina los overrides, se debe ejecutar scripts/transfer_reservation_duration.py con el entorno de la revisión original: vista previa, aplicación auditada y segunda ejecución sin cambios. No es una migración de esquema. El traslado del 4 de octubre de 2026 conserva las duraciones efectivas: Alchi 120, Oviedo 60, Salinas 120 minutos; no modifica las reservas existentes.

ASSISTANT_MAX_PARTY_SIZE conserva su política: bloquea al bot desde el límite inclusive; 0 o vacío desactiva el bloqueo. PORT y K_* son variables de Cloud Run. INITIAL_APP_USERNAME/INITIAL_APP_PASSWORD pertenecen al seed de migraciones.

La publicación habitual utiliza GitHub Actions y la integración Git de Vercel. Cada job económico debe coincidir en imagen y entorno con su restaurante.
