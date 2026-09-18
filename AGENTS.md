# Política de credenciales

- Nunca crear, usar ni recomendar Secret Manager u otro almacén de secretos para
  credenciales, tokens o claves de API de este proyecto.
- Cuando el usuario autorice una credencial, configurarla exclusivamente como
  variable de entorno del proceso o servicio correspondiente.
- Nunca incluir valores reales de credenciales en código, archivos versionados,
  documentación, comandos registrados ni logs.
- Antes de eliminar o sustituir una credencial externa, comprobar el alcance y
  pedir confirmación si la operación elimina recursos existentes.
