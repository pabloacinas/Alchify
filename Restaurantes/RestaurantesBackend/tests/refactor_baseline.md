# Baseline del refactor de backend

> **Resultado histórico, no suite vigente.** Conserva el entorno y recuentos de
> aquella intervención. El Job de migración actual ejecuta solo Alembic; bootstrap
> y seed son independientes. Para comprobar el código actual usar
> [pruebas](../../../docs/pruebas.md) y [esquema](../../../docs/modelo-de-datos.md).

Fecha: 2026-08-17.

## Puntos de entrada actuales

- Texto: `python NucleoAlchi/main.py --texto` (o sin argumento).
- Voz local Gemini Live: `python NucleoAlchi/main.py --voz`.
- Telefonía FastAPI/Twilio: `uvicorn ServidorTelefonia.telefonia_server:app --port 5050`.
- Webhooks actuales: `/voice`, `/media` y `/whatsapp/reply`.

`main.py` conserva una rama histórica `args.server`, pero el argumento `--server`
ya no existe y la implementación apunta a `ServidorCentralita`, que no está en el
repositorio. Se eliminará como legado en el hito 3.

## Resultado de pruebas antes del refactor

El comando completo actual es:

```powershell
python -m unittest discover -s Tests -p 'test_*.py' -v
```

No es una batería de regresión determinista: mezcla pruebas unitarias, pruebas que
requieren una base de datos temporal y pruebas Gemini Live reales. La ejecución se
detuvo por tiempo tras 67 segundos.

Fallos locales confirmados:

- `Tests.test_horarios`: tres aserciones esperan el texto `"cocina está abierta"`,
  pero la aplicación responde `"la cocina está cerrada"`.
- `Tests.test_integracion` y `Tests.test_live_reservas`: sus fixtures insertan
  mesas sin `ubicacion_id`, aunque el esquema actual lo define como `NOT NULL`.

Las pruebas contra Gemini Live/Twilio se clasificarán como opt-in. El hito 0
preserva estos resultados como baseline; los siguientes hitos deberán dejar una
batería local aislada de red y credenciales.
