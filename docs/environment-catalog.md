# Variables explícitas de los restaurantes

El catálogo de `AlchifyBackend/alchify/environment-catalog.json` contiene las 91 variables configurables del runtime de producción. Infraestructura mantiene una copia comprobada por pytest. La prueba compara el catálogo con las lecturas reales de `config.py`: introducir una variable sin añadirla al catálogo falla en CI.

El workflow normal completa el entorno antes de desplegar cada restaurante. Conserva todos los valores y variables existentes; una cadena vacía declarada nunca se sustituye. Copia luego el entorno completo al job económico correspondiente. El administrador muestra propuestas para variables todavía ausentes, las distingue de las declaradas y las completa al guardar. Las propuestas no son una lectura ficticia de Cloud Run.

Las opciones opcionales se declaran vacías cuando están desactivadas o heredan otro ajuste. No se generan credenciales ni se activan integraciones. DATABASE_URL vacío conserva la conexión por DB_*; RESERVATION_DURATION_MINUTES vacío conserva el respaldo en horas/PostgreSQL; TWILIO_VOICE_ACCOUNT_SID vacío conserva la cuenta de Twilio general. Las credenciales IE1 ausentes de Caprichos permanecen vacías, con región us1.

PORT y K_SERVICE/K_REVISION/K_CONFIGURATION pertenecen a Cloud Run y no se añaden como variables editables. INITIAL_APP_USERNAME/INITIAL_APP_PASSWORD solo los consume el seed del job de migración. Las variables de bibliotecas, del contenedor y del proceso de CI no son opciones del restaurante. No se añaden valores locales de .env ni claves de autenticación ADC.

ASSISTANT_MAX_PARTY_SIZE bloquea reservas/modificaciones del bot con personas >= límite (voz y WhatsApp); 0 o vacío lo desactiva. El máximo general para la validación de reservas es restaurantes.max_party_size en PostgreSQL, y permite el propio máximo (bloquea personas > máximo). La variable histórica MAX_PARTY_SIZE ya no se lee en el runtime. Este cambio conserva esa variable existente y la identifica en el panel.

La revisión de producción del 2 de octubre de 2026 identificó 74 variables declaradas en Alchi Burger y 70 en cada Caprichos. Completar el catálogo da 94 en cada servicio: las 91 del catálogo más tres variables históricas conservadas. La comparación de todos los atributos de Config con los entornos reales antes/después dio cero cambios efectivos. Los nombres y valores no secretos añadidos constan en [el inventario de la operación](environment-completion-2026-10-02.json).

No hay cambios de esquema, tarifas, reservas ni credenciales. La operación se publica mediante GitHub Actions y la integración Git de Vercel.
