# Validación final del refactor

Fecha: 2026-08-17.

- `python -m compileall -q alchify restaurant scripts tests`: correcto.
- `python -m unittest discover -s tests -p 'test_*.py'`: 80 pruebas correctas;
  12 pruebas externas se omiten salvo que se defina `RUN_EXTERNAL_TESTS=1`.
- La persistencia runtime usa exclusivamente PostgreSQL; no quedan artefactos del motor anterior versionados.
- El código de `alchify/` no contiene referencias a `NucleoAlchi`,
  `ServidorTelefonia`, `ServidorCentralita` ni inserciones de `sys.path`.
