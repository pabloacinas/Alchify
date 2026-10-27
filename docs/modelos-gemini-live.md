# Modelos Gemini y proveedores de voz

Referencia del adaptador implementado, revisada el 27 de octubre de 2026.
No es un catálogo de disponibilidad, cuotas ni precios actuales del proveedor.
Antes de una prueba real comprobar acceso al modelo/región en el proyecto.

## Configuración del repositorio

`alchify/config.py` define el modelo Live por defecto
`gemini-live-2.5-flash-native-audio`. El cliente se construye en
`alchify/voice/live/client.py`; la revisión Cloud Run puede sobrescribir esos
valores. No deducir el modelo efectivo de una llamada de un README o del nombre
comercial del restaurante.

| Proveedor | Configuración y autenticación |
|---|---|
| `vertex` | `GCP_PROJECT_ID`, `GEMINI_LIVE_LOCATION`, `GEMINI_LIVE_MODEL`; ADC de la cuenta runtime |
| `gemini_api` | `GEMINI_API_KEY` fuera de Git y `GEMINI_LIVE_MODEL` compatible con esa API |

El adaptador ya distingue la reanudación por handle: solo Vertex envía
`transparent`. También omite `language_code` en Gemini API. No afirmar que toda
la reanudación de Gemini API esté pendiente de implementar. Esa compatibilidad
no certifica automáticamente cada modelo, tools asíncronas o funciones nuevas.

El texto auxiliar y el chatbot tienen configuraciones distintas. Los defaults
actuales de restaurantes son `gemini-3.5-flash-lite` para texto y
`gemini-3.5-flash`/`eu` para WhatsApp. Compose declara sus propios defaults de
WhatsApp; inspeccionar el entorno efectivo antes de cambiar un despliegue.

## Cambio controlado

1. Consultar proveedor, modelo y región actuales en el administrador, y verificar
   la compatibilidad del modelo elegido mediante el proveedor.
2. Cambiar proveedor/modelo conjuntamente cuando corresponda y configurar las
   credenciales necesarias. No enviar una clave por comandos que se registren.
3. Usar **Guardar y desplegar** en Configuración y comprobar la nueva revisión.
4. Readiness comprueba la configuración, pero no abre una sesión Live para
   certificar acceso o calidad. Hacer una llamada real solo si se ha autorizado.
5. Revisar conexión, reanudación, herramientas, audio y errores con su código;
   no atribuir todo `Resource exhausted` a una cuota concreta sin evidencia.

Para volver al default de Vertex, seleccionar `vertex` y el modelo Live
predeterminado, conservando la región autorizada para el proyecto. Una voz o
modelo nuevos requieren validación, no una sustitución basada en una tabla antigua.
Ver [diagnóstico](../Restaurantes/RestaurantesBackend/README.md) y
[pruebas](pruebas.md).
