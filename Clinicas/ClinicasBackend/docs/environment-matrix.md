# Matriz de configuración

Instantánea histórica de origen: `alchify-alchi-burger-00228-b7n`; no es una lectura actual del servicio ni el catálogo vigente de restaurantes. Las variables de pedidos no se trasladan a clínicas. No se guardan credenciales, identificadores de recursos ni destinos del restaurante. Los valores de referencia son observados; el catálogo define los valores para nuevas claves.

| Original | Clínicas | Tratamiento | Ámbito | Referencia observada |
|---|---|---|---|---|
| BILLING_ADMIN_URL | BILLING_ADMIN_URL | preserved | production | [redacted: credential, identity or dedicated resource] |
| BILLING_BRIDGE_SECRET | BILLING_BRIDGE_SECRET | preserved | production | [redacted: credential, identity or dedicated resource] |
| ALCHIFY_CLOUD_RUN_CONCURRENCY | ALCHIFY_CLOUD_RUN_CONCURRENCY | preserved | production | 80 |
| ALCHIFY_CLOUD_RUN_CPU | ALCHIFY_CLOUD_RUN_CPU | preserved | production | 1 |
| ALCHIFY_CLOUD_RUN_MEMORY_GIB | ALCHIFY_CLOUD_RUN_MEMORY_GIB | preserved | production | 0.5 |
| ALCHIFY_MODE | ALCHIFY_MODE | preserved | production | complete |
| RESERVATIONS_REQUIRE_CONFIRMATION | APPOINTMENTS_REQUIRE_CONFIRMATION | renamed | production | false |
| ALCHI_ASTURIAN_MODE | ALCHI_ASTURIAN_MODE | preserved | production | false |
| APP_ENV | APP_ENV | preserved | production | production |
| APP_JWT_SECRET | APP_JWT_SECRET | preserved | production | [redacted: credential, identity or dedicated resource] |
| ASSISTANT_MAX_PARTY_SIZE | — | retired: restaurant inventory/menu/provider | production | 15 |
| MIN_BOOKING_NOTICE_MINUTES | MIN_BOOKING_NOTICE_MINUTES | preserved | production | 30 |
| AUDIO_OUTPUT_DEVICE | AUDIO_OUTPUT_DEVICE | preserved | development | [not declared: local/optional; see runtime fallback] |
| AUTH_ACCESS_MINUTES | AUTH_ACCESS_MINUTES | preserved | production | 120 |
| AUTH_COOKIE_SECURE | AUTH_COOKIE_SECURE | preserved | production | true |
| AUTH_REFRESH_HOURS | AUTH_REFRESH_HOURS | preserved | production | 12 |
| CALL_TRANSFER_ENABLED | CALL_TRANSFER_ENABLED | preserved | production | true |
| COLGAR_LLAMADA | COLGAR_LLAMADA | preserved | production | false |
| CORS_ALLOWED_ORIGINS | CORS_ALLOWED_ORIGINS | preserved | production | [redacted: credential, identity or dedicated resource] |
| COVERMANAGER_API_KEY | — | retired: restaurant inventory/menu/provider | production | [redacted: credential, identity or dedicated resource] |
| COVERMANAGER_RESTAURANT_SLUG | — | retired: restaurant inventory/menu/provider | production | — |
| COVERMANAGER_TRANSPORT | — | retired: restaurant inventory/menu/provider | production | — |
| DATABASE_URL | DATABASE_URL | preserved | development | [not declared: local/optional; see runtime fallback] |
| DB_MAX_OVERFLOW | DB_MAX_OVERFLOW | preserved | production | 1 |
| DB_NAME | DB_NAME | preserved | production | [redacted: credential, identity or dedicated resource] |
| DB_PASSWORD | DB_PASSWORD | preserved | production | [redacted: credential, identity or dedicated resource] |
| DB_POOL_RECYCLE | DB_POOL_RECYCLE | preserved | production | 1800 |
| DB_POOL_SIZE | DB_POOL_SIZE | preserved | production | 2 |
| DB_POOL_TIMEOUT | DB_POOL_TIMEOUT | preserved | production | 10 |
| DB_USER | DB_USER | preserved | production | [redacted: credential, identity or dedicated resource] |
| DEBUG_RESERVAS | DEBUG_CITAS | renamed | production | false |
| EXPO_ACCESS_TOKEN | EXPO_ACCESS_TOKEN | preserved | optional | [not declared: local/optional; see runtime fallback] |
| GCP_LOCATION | GCP_LOCATION | preserved | production | europe-southwest1 |
| GCP_PROJECT_ID | GCP_PROJECT_ID | preserved | production | alchify |
| GEMINI_API_KEY | GEMINI_API_KEY | preserved | production | [redacted: credential, identity or dedicated resource] |
| GEMINI_LIVE_LANGUAGE | GEMINI_LIVE_LANGUAGE | preserved | production | es-ES |
| GEMINI_LIVE_LOCATION | GEMINI_LIVE_LOCATION | preserved | production | europe-southwest1 |
| GEMINI_LIVE_MODEL | GEMINI_LIVE_MODEL | preserved | production | gemini-live-2.5-flash-native-audio |
| GEMINI_LIVE_PROVIDER | GEMINI_LIVE_PROVIDER | preserved | production | vertex |
| GEMINI_LIVE_VOICE | GEMINI_LIVE_VOICE | preserved | production | Leda |
| GEMINI_MENU_LOCATION | — | retired: restaurant inventory/menu/provider | production | eu |
| GEMINI_MENU_MODEL | — | retired: restaurant inventory/menu/provider | production | gemini-3.1-flash-lite |
| GEMINI_MAX_TOKENS | GEMINI_MAX_TOKENS | preserved | production | [redacted: credential, identity or dedicated resource] |
| GEMINI_TEMPERATURE | GEMINI_TEMPERATURE | preserved | production | 0.7 |
| GEMINI_TEXT_LOCATION | GEMINI_TEXT_LOCATION | preserved | production | eu |
| GEMINI_TEXT_MODEL | GEMINI_TEXT_MODEL | preserved | production | gemini-3.5-flash-lite |
| GEMINI_WHATSAPP_LOCATION | GEMINI_WHATSAPP_LOCATION | preserved | production | eu |
| GEMINI_WHATSAPP_MODEL | GEMINI_WHATSAPP_MODEL | preserved | production | gemini-3.5-flash-lite |
| INSTANCE_CONNECTION_NAME | INSTANCE_CONNECTION_NAME | preserved | production | [redacted: credential, identity or dedicated resource] |
| INTEGRATED_PROVIDER | — | retired: restaurant inventory/menu/provider | production | — |
| INTERNAL_DISPATCH_SECRET | INTERNAL_DISPATCH_SECRET | preserved | production | [redacted: credential, identity or dedicated resource] |
| LIVE_MAX_UTTERANCE_SECONDS | LIVE_MAX_UTTERANCE_SECONDS | preserved | production | 30 |
| LIVE_PREWARM_TIMEOUT_SECONDS | LIVE_PREWARM_TIMEOUT_SECONDS | preserved | production | 1.25 |
| LIVE_PREWARM_TTL_SECONDS | LIVE_PREWARM_TTL_SECONDS | preserved | production | 30 |
| LIVE_RESPONSE_TIMEOUT_SECONDS | LIVE_RESPONSE_TIMEOUT_SECONDS | preserved | production | 14 |
| LIVE_SILENCE_DURATION_MS | LIVE_SILENCE_DURATION_MS | preserved | production | 1400 |
| LIVE_UNINTELLIGIBLE_TIMEOUT_SECONDS | LIVE_UNINTELLIGIBLE_TIMEOUT_SECONDS | preserved | production | 18 |
| LOG_CALL_CONTENT | LOG_CALL_CONTENT | preserved | production | false |
| MESSAGE_CHANNEL | MESSAGE_CHANNEL | preserved | production | whatsapp |
| RESTAURANT_ASSETS_BUCKET | CLINIC_ASSETS_BUCKET | renamed | production | [redacted: credential, identity or dedicated resource] |
| RESTAURANT_ASSETS_DIR | CLINIC_ASSETS_DIR | renamed | development | [not declared: local/optional; see runtime fallback] |
| RESTAURANT_CONTACT_EMAIL | CLINIC_CONTACT_EMAIL | renamed | production | [redacted: credential, identity or dedicated resource] |
| RESTAURANT_ID | CLINIC_ID | renamed | production | [redacted: credential, identity or dedicated resource] |
| RESTAURANT_TIMEZONE | CLINIC_TIMEZONE | renamed | production | Europe/Madrid |
| SALUDO_GRABACION | SALUDO_GRABACION | preserved | production | true |
| SMS_DEFAULT_COUNTRY_CODE | SMS_DEFAULT_COUNTRY_CODE | preserved | production | +34 |
| SMS_ENABLED | SMS_ENABLED | preserved | production | false |
| TELEFONIA_PORT | TELEFONIA_PORT | preserved | development | [not declared: local/optional; see runtime fallback] |
| TELEFONIA_PUBLIC_HOST | TELEFONIA_PUBLIC_HOST | preserved | production | [redacted: credential, identity or dedicated resource] |
| TRANSFER_CALLER_ID | TRANSFER_CALLER_ID | preserved | production | [redacted: credential, identity or dedicated resource] |
| TRANSFER_TIMEOUT_SECONDS | TRANSFER_TIMEOUT_SECONDS | preserved | production | 25 |
| TWILIO_ACCOUNT_SID | TWILIO_ACCOUNT_SID | preserved | production | [redacted: credential, identity or dedicated resource] |
| TWILIO_AUTH_TOKEN | TWILIO_AUTH_TOKEN | preserved | production | [redacted: credential, identity or dedicated resource] |
| TWILIO_SMS_FROM_NUMBER | TWILIO_SMS_FROM_NUMBER | preserved | production | [redacted: credential, identity or dedicated resource] |
| TWILIO_TRANSFER_PHONE_NUMBER | TWILIO_TRANSFER_PHONE_NUMBER | preserved | production | [redacted: credential, identity or dedicated resource] |
| TWILIO_VALIDATE_SIGNATURES | TWILIO_VALIDATE_SIGNATURES | preserved | production | false |
| TWILIO_VOICE_ACCOUNT_SID | TWILIO_VOICE_ACCOUNT_SID | preserved | optional | [redacted: credential, identity or dedicated resource] |
| TWILIO_VOICE_API_KEY_SECRET | TWILIO_VOICE_API_KEY_SECRET | preserved | production | [redacted: credential, identity or dedicated resource] |
| TWILIO_VOICE_API_KEY_SID | TWILIO_VOICE_API_KEY_SID | preserved | production | [redacted: credential, identity or dedicated resource] |
| TWILIO_VOICE_EDGE | TWILIO_VOICE_EDGE | preserved | production | dublin |
| TWILIO_VOICE_REGION | TWILIO_VOICE_REGION | preserved | production | ie1 |
| TWILIO_WHATSAPP_CONTENT_SID_CANCELACION | TWILIO_WHATSAPP_CONTENT_SID_CANCELACION | preserved | production | [redacted: credential, identity or dedicated resource] |
| TWILIO_WHATSAPP_CONTENT_SID_COMPROBANTE_CHATBOT | TWILIO_WHATSAPP_CONTENT_SID_COMPROBANTE_CHATBOT | preserved | production | [redacted: credential, identity or dedicated resource] |
| TWILIO_WHATSAPP_FROM_NUMBER | TWILIO_WHATSAPP_FROM_NUMBER | preserved | production | [redacted: credential, identity or dedicated resource] |
| VAPID_PRIVATE_KEY | VAPID_PRIVATE_KEY | preserved | production | [redacted: credential, identity or dedicated resource] |
| VAPID_PUBLIC_KEY | VAPID_PUBLIC_KEY | preserved | production | [redacted: credential, identity or dedicated resource] |
| VAPID_SUBJECT | VAPID_SUBJECT | preserved | production | [redacted: credential, identity or dedicated resource] |
| WHATSAPP_CHATBOT_ENABLED | WHATSAPP_CHATBOT_ENABLED | preserved | production | true |
| WHATSAPP_DEFAULT_COUNTRY_CODE | WHATSAPP_DEFAULT_COUNTRY_CODE | preserved | production | +34 |
| WHATSAPP_ENABLED | WHATSAPP_ENABLED | preserved | production | true |
| WHATSAPP_RATE_LIMIT | WHATSAPP_RATE_LIMIT | preserved | production | 50 |
| WHATSAPP_RATE_WINDOW_MINUTES | WHATSAPP_RATE_WINDOW_MINUTES | preserved | production | 60 |

Los consumidores reales por archivo y las descripciones están en `environment-matrix.json`. Las claves heredadas `RESTAURANT_NAME` y `ASSISTANT_NAME` no están consumidas por Config: nombre y asistente residen en PostgreSQL.

`PORT` y `K_*` son plataforma. `INITIAL_APP_USERNAME` y `INITIAL_APP_PASSWORD` pertenecen solo al bootstrap administrativo. `DATABASE_URL`, `CLINIC_ASSETS_DIR`, `TELEFONIA_PORT` y `AUDIO_OUTPUT_DEVICE` son locales/opcionales.

## Diferencias deliberadas

- `CLINIC_ID`, base/usuario SQL, bucket, teléfonos, host, CORS, plantillas y secretos son propios. Nunca se copian destinos ni credenciales de sesión del restaurante.
- Producción exige cookies seguras y firmas Twilio activas. El perfil observado las tenía desactivadas; esta diferencia está declarada, no es una herencia silenciosa.
- `BILLING_ADMIN_URL` y `BILLING_BRIDGE_SECRET` quedan vacíos hasta existir un propietario de pagos para clínicas.
- La duración, horarios, mensajes y nombre viven en PostgreSQL, no en overrides de entorno.
- Los valores vacíos de opciones de desactivación se conservan. La cuenta regional de voz vacía hereda `TWILIO_ACCOUNT_SID`.
