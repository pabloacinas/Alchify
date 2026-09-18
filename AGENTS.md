# Navegación asistida del backend

Estas reglas aplican cuando una tarea afecte a `AlchifyBackend/`.

## Empieza por el mapa, no por un escaneo completo

El grafo canónico de backend vive en `graphify-out/` (en la raíz del repositorio) y cubre exclusivamente `AlchifyBackend/`.

1. Lee `BACKEND_AGENT_MAP.md` para elegir el dominio funcional.
2. Desde la raíz del repositorio, ejecuta `graphify query "<pregunta concreta>"` antes de abrir código.
3. Abre únicamente los ficheros que devuelva la consulta, sus dependencias inmediatas y las pruebas asociadas. No recorras `AlchifyBackend/` de forma indiscriminada.
4. Antes de modificar una interfaz transversal (configuración, repositorio, reservas, telefonía, WhatsApp o facturación), consulta también `graphify-out/GRAPH_REPORT.md` y verifica el impacto en sus comunidades vecinas.

## Artefactos útiles

- `graphify-out/graph.html`: mapa interactivo para inspección visual.
- `graphify-out/graph.json`: datos consultables del grafo.
- `graphify-out/GRAPH_REPORT.md`: nodos centrales, límites de comunidad y preguntas de arquitectura.
- `graphify-out/manifest.json`: base para actualizaciones incrementales del mapa.

Si cambió el backend desde la última generación, usa el flujo incremental de Graphify (`--update`) sobre `AlchifyBackend/`; no reconstruyas ni sustituyas los artefactos sin preservar el manifiesto.
