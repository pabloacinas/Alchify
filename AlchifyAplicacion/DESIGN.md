---
name: Alchify Aplicacion
description: Una agenda de sala reglada, calmada y tactil donde el tiempo y los cambios se leen de un vistazo.
colors:
  charcoal: "#171513"
  charcoal-soft: "#23201C"
  ivory: "#F8F5EE"
  ivory-deep: "#F1EBE0"
  paper: "#FFFFFF"
  copper: "#A85229"
  copper-dark: "#8E4324"
  ink: "#1C1917"
  muted: "#78716C"
  line: "#E7DFD3"
  success: "#2D6A4F"
  warning: "#B45309"
  danger: "#B91C1C"
  white: "#FFFFFF"
typography:
  display:
    fontFamily: "Inter, system-ui, Segoe UI, Roboto, sans-serif"
    fontSize: "42px"
    fontWeight: 900
    letterSpacing: "2px"
  headline:
    fontFamily: "Inter, system-ui, Segoe UI, Roboto, sans-serif"
    fontSize: "32px"
    fontWeight: 900
    lineHeight: 1.1875
    letterSpacing: "-0.8px"
  title:
    fontFamily: "Inter, system-ui, Segoe UI, Roboto, sans-serif"
    fontSize: "20px"
    fontWeight: 900
  body:
    fontFamily: "Inter, system-ui, Segoe UI, Roboto, sans-serif"
    fontSize: "15px"
    fontWeight: 400
    lineHeight: 1.4
  label:
    fontFamily: "Inter, system-ui, Segoe UI, Roboto, sans-serif"
    fontSize: "13px"
    fontWeight: 700
rounded:
  sm: "6px"
  md: "10px"
  lg: "16px"
  pill: "999px"
spacing:
  xs: "4px"
  sm: "8px"
  md: "12px"
  lg: "16px"
  xl: "24px"
  xxl: "32px"
components:
  button-primary:
    backgroundColor: "{colors.copper}"
    textColor: "{colors.white}"
    typography: "{typography.body}"
    rounded: "{rounded.md}"
    padding: "0 24px"
    height: "48px"
  button-quiet:
    backgroundColor: "transparent"
    textColor: "{colors.charcoal}"
    typography: "{typography.body}"
    rounded: "{rounded.md}"
    padding: "0 24px"
    height: "48px"
  button-danger:
    backgroundColor: "{colors.danger}"
    textColor: "{colors.white}"
    typography: "{typography.body}"
    rounded: "{rounded.md}"
    padding: "0 24px"
    height: "48px"
  input-field:
    backgroundColor: "{colors.paper}"
    textColor: "{colors.ink}"
    typography: "{typography.body}"
    rounded: "{rounded.md}"
    padding: "0 12px"
    height: "48px"
  filter-chip:
    backgroundColor: "transparent"
    textColor: "{colors.muted}"
    typography: "{typography.label}"
    rounded: "{rounded.pill}"
    padding: "0 12px"
    height: "48px"
  filter-chip-selected:
    backgroundColor: "{colors.charcoal}"
    textColor: "{colors.ivory}"
    typography: "{typography.label}"
    rounded: "{rounded.pill}"
    padding: "0 12px"
    height: "48px"
  navigation-item-active:
    backgroundColor: "{colors.charcoal-soft}"
    textColor: "{colors.white}"
    typography: "{typography.label}"
    rounded: "{rounded.md}"
    padding: "0 12px"
    height: "48px"
  table-choice:
    backgroundColor: "{colors.paper}"
    textColor: "{colors.ink}"
    typography: "{typography.label}"
    rounded: "{rounded.md}"
    padding: "12px"
    width: "132px"
    height: "106px"
---

# Design System: Alchify Aplicacion

## Overview

**Creative North Star: "La Sala Reglada"**

Alchify se comporta como una agenda de sala donde el tiempo, la ocupacion y los cambios se leen de un vistazo. Su voz visual es calmada, rapida, precisa, hospitalaria y fiable: marca oscura, papel marfil, cobre funcional y una secuencia operativa que mantiene al equipo orientado durante el servicio.

La interfaz rechaza el dashboard generico de tarjetas. Organiza la informacion con filas regladas, separadores, columnas flexibles y controles tactiles sobrios; el camarero identifica el turno, actua sobre una reserva y vuelve a la agenda sin perder contexto. La marca vive en el contraste carbon-marfil y en pequenos acentos de cobre, no en decoracion.

**Key Characteristics:**

- Agenda horaria dominante, con numerales tabulares y una guia vertical de cobre.
- Superficies mate y calidas: carbon, papel marfil y reglas discretas.
- Densidad operativa legible, objetivos tactiles de 48 px y estados explicitos.
- Navegacion estable que cambia de rail lateral a barra inferior segun el ancho.
- Profundidad casi plana; solo la accion flotante se separa mediante sombra.

## Colors

La paleta combina carbon mate y papel marfil con un cobre reservado para accion, orientacion y atencion; los colores semanticos siempre aparecen junto a texto o contexto.

### Primary

- **Cobre hospitalario:** impulsa acciones principales, marca la linea temporal, identifica avisos no leidos y aporta el acento de marca.
- **Cobre profundo:** sostiene mensajes y acciones de cobre que necesitan mayor contraste sobre fondos claros.

### Neutral

- **Carbon mate:** ancla la marca, la navegacion y los controles seleccionados.
- **Carbon suave:** diferencia el estado activo dentro de la navegacion oscura.
- **Marfil de sala:** es el fondo general continuo de la aplicacion.
- **Marfil profundo:** expresa estados presionados, contenedores secundarios y superficies no disponibles.
- **Papel limpio:** contiene campos y controles sobre el fondo marfil.
- **Tinta calida:** lleva texto principal, iconos y reglas de mayor jerarquia.
- **Texto atenuado:** lleva metadatos, ayudas y texto secundario.
- **Regla de papel:** separa filas, campos y grupos sin convertirlos en tarjetas.
- **Blanco:** asegura contraste en acciones y distintivos sobre fondos oscuros o de cobre.

### Tertiary

- **Verde servicio:** confirma disponibilidad, exito y reserva activa.
- **Ambar de capacidad:** advierte deficits que requieren decision sin bloquear automaticamente.
- **Rojo de cancelacion:** comunica errores, conflictos y acciones destructivas.

### Named Rules

**The Cobre Funcional Rule.** El cobre orienta, activa o alerta; no se usa como ornamento extensivo.

**The Estado Explicito Rule.** Ningun estado depende solo del color: siempre incluye etiqueta, mensaje, icono o contexto textual.

## Typography

**Display Font:** Aptos (con Segoe UI y sans serif del sistema como respaldo)
**Body Font:** Aptos (con Segoe UI y sans serif del sistema como respaldo)

**Character:** Una unica familia sans serif mantiene la lectura inmediata y fiable. El contraste nace de pesos firmes, tamanos contenidos y espaciado preciso, no de mezclar familias decorativas.

### Hierarchy

- **Display** (900, 42 px): wordmark de acceso, con espaciado amplio entre letras.
- **Headline** (900, 32 px, 38 px): titulo principal de cada pantalla; se compacta visualmente con espaciado negativo.
- **Title** (900, 20 px): secciones operativas, estados y bloques de formulario.
- **Body** (400, 15 px, 21 px): explicaciones y subtitulos; los controles de entrada suben a 16 px para lectura y escritura tactil.
- **Label** (700, 13 px): metadatos y etiquetas; estados y modos pueden usar pesos 800–900 y mayusculas con espaciado controlado.

### Named Rules

**The Peso Da Jerarquia Rule.** Mantener una sola familia y construir jerarquia con peso, tamano y alineacion; no introducir una tipografia de exhibicion ajena.

**The Tiempo Tabular Rule.** Las horas de la agenda usan cifras tabulares para que la columna temporal permanezca alineada al recorrer la lista.

## Layout

La composicion es mobile-first y ocupa todo el alto disponible. En anchos compactos, una cabecera de carbon abre la pantalla, el contenido usa 16 px de margen y la navegacion queda fija abajo; desde 760 px, el marco cambia a un rail lateral de 224 px y el contenido se centra hasta un maximo de 1160 px, con 32 px de margen horizontal y 40 px vertical.

La agenda coloca fecha y busqueda en una barra flexible que envuelve cuando falta ancho, seguida por filtros, resumen y secuencia horaria. Los formularios se distribuyen en columnas flexibles de base 290 px y vuelven a una sola columna de forma natural. El ritmo usa la escala 4, 8, 12, 16, 24 y 32 px; todos los controles tactiles parten de 48 px y el contenido reserva espacio inferior para la navegacion y el alta flotante.

**The Agenda Primero Rule.** La primera vista prioriza marca, fecha, busqueda, secuencia horaria y una ruta siempre alcanzable hacia nueva reserva.

**The Regla Antes Que Tarjeta Rule.** Separar informacion repetida con lineas, ritmo y alineacion; no envolver cada unidad en un contenedor elevado.

## Elevation & Depth

La profundidad es mayormente plana. Carbon, marfil, papel y marfil profundo crean capas tonales; reglas de 1 px y cabeceras de 2 px explican agrupacion y limites. No hay sombras en navegacion, campos, filas, panel de acceso ni secciones. Solo el boton flotante de nueva reserva usa una sombra estructural para mantenerse alcanzable por encima de la agenda y de la navegacion inferior.

### Shadow Vocabulary

- **Accion flotante** (`0 5px 10px rgba(23, 21, 19, 0.20)`): exclusivamente para elevar el alta de reserva sobre el flujo de la agenda.

### Named Rules

**The Plano Por Defecto Rule.** Expresar profundidad con tono, borde y posicion; reservar la sombra para el unico control realmente flotante.

## Shapes

La forma es sobria y tactil: campos, botones y elementos de navegacion usan esquinas suavemente redondeadas; paneles mayores admiten una curva mas amplia; filtros, distintivos, avatares y el FAB son pildoras o circulos. Las filas de agenda y avisos permanecen rectilineas y abiertas, definidas por reglas en lugar de cajas.

Los bordes finos describen campos y opciones en reposo; una seleccion sustituye papel y borde por carbon continuo. Los radios no se mezclan arbitrariamente: pequeno para detalles, medio para controles, grande para paneles y pildora para filtros o indicadores compactos.

## Components

### Buttons

- **Shape:** control tactil firme con esquinas suavemente redondeadas, altura minima de 48 px y relleno horizontal generoso.
- **Primary:** cobre con texto blanco y peso 700; representa guardar, entrar y otras acciones dominantes.
- **Quiet:** fondo transparente, borde de carbon y texto de carbon para acciones secundarias o reversibles.
- **Danger:** rojo de cancelacion con texto blanco para acciones destructivas explicitas.
- **Pressed / Disabled / Focus:** presionado y deshabilitado reducen la opacidad a 0.58; en web, el foco visible usa un contorno de 3 px con 2 px de separacion.

### Chips

- **Style:** filtros en pildora de 48 px con borde de regla y texto atenuado.
- **State:** la seleccion llena la pildora de carbon y cambia el texto a marfil; las opciones de formulario usan el mismo cambio de papel a carbon con radio medio.

### Cards / Containers

- **Corner Style:** las superficies operativas recurrentes no son tarjetas; permanecen abiertas y regladas. El panel de acceso es la excepcion, con radio grande.
- **Background:** marfil para el lienzo, papel para controles y marfil profundo para presion o indisponibilidad.
- **Shadow Strategy:** plana por defecto; consultar Elevation & Depth para la unica excepcion.
- **Border:** reglas finas separan filas y controles; una regla superior de 2 px abre secciones importantes.
- **Internal Padding:** se deriva estrictamente de la escala de 4–32 px.

### Inputs / Fields

- **Style:** papel limpio, borde de regla, radio medio, altura minima de 48 px y texto de 16 px.
- **Focus:** contorno web visible de 3 px con 2 px de separacion; la busqueda elimina el contorno interno para que el foco recaiga en su envolvente unica.
- **Error / Disabled:** el error cambia el borde a rojo y anade un mensaje textual; los controles bloqueados conservan el contexto y reducen su intensidad.

### Navigation

La navegacion usa carbon como superficie estable, iconos y etiquetas marfil, y carbon suave para el destino activo. En ancho expandido aparece como rail lateral de 224 px con marca, destinos y modo operativo; en compacto se convierte en barra inferior de tres destinos, mientras la cabecera conserva la marca. Los avisos pendientes usan un distintivo de cobre con cifra visible.

### Agenda Row

Cada reserva es una fila abierta de al menos 96 px. La hora ocupa un rail fijo de 66 px con cifras tabulares y linea vertical de cobre; nombre, estado textual, comensales, zona, mesas y telefono forman una unica lectura continua. La presion cambia el fondo a marfil profundo y el chevron confirma que la fila abre detalle.

### Table Choice

Cada mesa es un control de 132 por al menos 106 px que muestra nombre, capacidad y disponibilidad. Papel y borde describen reposo; carbon indica seleccion; marfil profundo y opacidad reducida indican indisponibilidad. Los conflictos conservan una ruta textual subrayada hacia la reserva ocupante.

## Do's and Don'ts

### Do:

- **Do** mantener la agenda como secuencia horaria dominante y preservar el contexto al entrar y volver de una reserva.
- **Do** usar objetivos tactiles de al menos 48 px, foco visible, texto escalable y estados redundantes con palabras o iconos.
- **Do** construir jerarquia con reglas, alineacion, tono y pesos tipograficos firmes.
- **Do** reservar el cobre para acciones, orientacion temporal, avisos y puntos de atencion reales.
- **Do** adaptar la navegacion de barra inferior a rail lateral al crecer el ancho.

### Don't:

- **Don't** convertir la aplicacion en un dashboard generico de tarjetas o mosaicos decorativos.
- **Don't** introducir neon, estetica cyber, IA decorativa, gamificacion, gradientes o glass.
- **Don't** elevar campos, filas, secciones o navegacion con sombras; la sombra pertenece al FAB.
- **Don't** codificar confirmacion, advertencia, cancelacion, lectura o seleccion solo mediante color.
- **Don't** reducir controles por debajo del objetivo tactil establecido ni ocultar la accion de alta fuera del alcance operativo.


## Implementación operativa vigente (27/10/2026)

Los tokens consumidos por los componentes están en `Web/src/theme/tokens.ts`:
Inter/system, título de página 26/32 con peso 800, sección 18/24 con peso 700,
cuerpo 15/21, etiqueta 13/17 y área táctil mínima 48. Espaciado 2, 4, 8, 12,
16, 20, 28 y 40; radios 4, 8, 10, 14, 18 y píldora. Los ejemplos de jerarquía
gráfica anteriores son criterios de diseño, no un segundo objeto de tokens.
Las superficies y componentes reales se contrastan con `Web/src/components/ui.tsx`.

Avisos reúne reservas y pedidos sin un nuevo destino principal de navegación.
El pedido destaca la comanda histórica y el total; iconos/recorrido acompañan el
estado y sus acciones. La carta muestra por separado vigencia y disponibilidad
para pedidos. No representar leído, aceptado y enviado como el mismo estado.
