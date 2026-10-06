# Asignación de mesas en reservas

Crear y editar reservas muestra Asignación de Mesa al final del formulario,
a todo el ancho, después de Cliente, Ubicación, Fecha y Hora y confirmación.
Elegir manualmente abre `FloorPlanCanvas`, el mismo componente de Mesas,
con `editable={false}`: conserva fondo, posiciones, tamaños y controles de
zoom; solo permite seleccionar mesas disponibles para la reserva.

Ambas pantallas consultan los mismos endpoints de plano por ubicación.
Las modificaciones de representación se implementan en el canvas compartido
y sus componentes de mesa. No existe un plano alternativo en el formulario.
La disponibilidad sigue dependiendo de la fecha y hora elegidas, excluye la
reserva que se edita y descarta selecciones que ya no están disponibles.
Mientras cambia la consulta se ocultan las mesas de la consulta anterior.

No requiere cambios de backend ni migraciones. El push de la aplicación
activa su publicación habitual en Vercel.
