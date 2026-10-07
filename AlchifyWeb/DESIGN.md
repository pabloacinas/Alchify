---
name: Alchify 2026
description: Sistema editorial de alto contraste para la web pública de Alchify.
colors:
  alchify-orange: "#ff5a1f"
  alchify-orange-dark: "#d83c08"
  alchify-black: "#11100f"
  alchify-paper: "#fffaf3"
  alchify-white: "#ffffff"
typography:
  display:
    fontFamily: "Outfit, system-ui, sans-serif"
    fontSize: "clamp(3rem, 8vw, 7.8rem)"
    fontWeight: 800
    lineHeight: 0.9
    letterSpacing: "-0.06em"
  headline:
    fontFamily: "Outfit, system-ui, sans-serif"
    fontWeight: 800
    lineHeight: 1
    letterSpacing: "-0.045em"
  body:
    fontFamily: "Geist, system-ui, sans-serif"
    fontWeight: 400
    lineHeight: 1.55
  label:
    fontFamily: "Geist, system-ui, sans-serif"
    fontWeight: 800
    letterSpacing: "0.12em"
rounded:
  editorial: "0px"
spacing:
  xs: "8px"
  sm: "16px"
  md: "24px"
  lg: "40px"
  xl: "64px"
components:
  button-primary:
    backgroundColor: "{colors.alchify-black}"
    textColor: "{colors.alchify-white}"
    rounded: "{rounded.editorial}"
    padding: "16px 28px"
  button-accent:
    backgroundColor: "{colors.alchify-orange}"
    textColor: "{colors.alchify-black}"
    rounded: "{rounded.editorial}"
    padding: "16px 28px"
  card-light:
    backgroundColor: "{colors.alchify-paper}"
    textColor: "{colors.alchify-black}"
    rounded: "{rounded.editorial}"
  card-dark:
    backgroundColor: "{colors.alchify-black}"
    textColor: "{colors.alchify-white}"
    rounded: "{rounded.editorial}"
---

# Design System: Alchify 2026

## Overview

**Creative North Star: “Editorial de sala”.**

Alchify debe sentirse como una marca de hostelería con criterio editorial, no como una landing genérica de SaaS. El lenguaje visual se construye con bloques de color contundentes, tipografía grande, reglas finas, jerarquía muy clara y geometría cuadrada. La referencia visual principal es la portada naranja actual: directa, gráfica, funcional y reconocible incluso sin ilustraciones.

**Key Characteristics:**
- naranja, papel y negro como única arquitectura cromática principal;
- títulos Outfit muy pesados y compactos;
- superficies planas con bordes visibles;
- composición por bloques, no por tarjetas flotantes;
- responsive diseñado explícitamente para móvil, no una versión apilada del escritorio.

## Colors

La paleta es deliberadamente corta. El naranja es identidad y señal; el negro estructura y contraste; el papel permite respirar.

### Primary
- **Alchify Orange** (`#ff5a1f`): hero, estados activos, acentos, iconos y CTAs destacados.
- **Alchify Orange Dark** (`#d83c08`): hover o estados donde el naranja principal necesite más contraste.

### Neutral
- **Alchify Black** (`#11100f`): texto principal, bloques oscuros, CTA principal y reglas de alto contraste.
- **Alchify Paper** (`#fffaf3`): fondo claro principal.
- **White** (`#ffffff`): texto sobre negro/naranja y superficies funcionales cuando sea necesario.

### Named Rules
**The Three-Color Rule.** No introducir ámbar, cobre, marrón, gris azulado, púrpura ni paletas “tech”. Si una pieza heredada usa `amber`, `copper`, `obsidian`, `stone` o similares, debe reinterpretarse dentro de naranja/papel/negro.

## Typography

**Display Font:** Outfit
**Body Font:** Geist

Outfit aporta la voz de marca en titulares; Geist mantiene legibilidad en formularios, datos, controles y textos largos.

### Hierarchy
- **Display:** 800, tracking muy cerrado, line-height 0.82–0.95. Reservado para hero y titulares de máxima jerarquía.
- **Headline:** 700–800, compacto, preferentemente alineado a una retícula editorial.
- **Body:** 400–600, line-height 1.45–1.6, ancho controlado.
- **Label:** 700–800, mayúsculas, tracking amplio. Usar como etiqueta editorial, no como badge redondeado.

### Named Rules
**The Deliberate Line-Break Rule.** En titulares grandes, especialmente móvil, los saltos de línea se diseñan; no se dejan completamente al reflow del navegador cuando producen líneas huérfanas.

## Layout

La web alterna superficies completas y bloques internos. El contenedor principal puede mantenerse en `max-w-7xl`, pero los componentes deben alinearse a bordes y reglas claras. En móvil se prioriza contenido visible pronto: evitar `100vh` innecesario, huecos decorativos grandes y sidebars de escritorio simplemente apiladas.

El ritmo vertical base es 64 px en móvil y 96–128 px en escritorio según densidad. Las secciones interactivas pueden ser más densas que las secciones narrativas.

## Elevation & Depth

El sistema es plano. **No hay sombras decorativas, glassmorphism, glow, halos ambientales ni gradientes.** La profundidad se expresa mediante contraste de superficies, bordes de 1–2 px, bloques negros y cambios de fondo.

## Shapes

La geometría es cuadrada: `border-radius: 0` para tarjetas, botones, inputs, tabs, badges y contenedores. Las formas circulares solo se permiten cuando representan un control intrínsecamente circular o un dato que lo exige funcionalmente; no usar círculos grandes como decoración de fondo.

## Components

### Buttons
- Primario: negro con texto blanco o naranja con texto negro.
- Secundario: transparente/papel con borde negro de 1–2 px.
- Sin píldoras. Altura compacta y etiqueta fuerte.
- Hover mediante inversión de color, no sombra ni glow.

### Cards / Containers
- Rectangulares, planas, con borde explícito.
- En claro: papel/blanco + negro.
- En oscuro: negro + blanco + naranja.
- Evitar “tarjeta dentro de tarjeta dentro de tarjeta” cuando una regla o división de columnas resuelva la jerarquía.

### Inputs / Fields
- Fondo blanco o negro según superficie.
- Borde visible, radio cero, foco naranja.
- Controles +/- y selects deben seguir el mismo lenguaje rectangular.

### Navigation
- Header blanco, regla inferior negra, logo protagonista.
- En móvil, “Acceder” puede permanecer visible y el menú debe ser compacto y cuadrado.
- El acceso a la descarga Android permanece visible en escritorio y móvil, siempre con texto inequívoco y una superficie táctil mínima de 44 px.

### Android Download
- `/descargar` es la única página pública de instalación. Un único bloque naranja contiene título, botón de descarga, metadatos y tres pasos en una lista sencilla, sin ilustración ni tarjetas de instrucciones. El enlace del header apunta a `/descargar#descarga` para llegar siempre al contenido de instalación.
- El CTA ocupa todo el ancho disponible en móvil y conserva una altura mínima de 56 px; el acceso persistente del header mantiene una superficie táctil mínima de 44 px en escritorio y móvil.
- La URL y los metadatos del botón proceden de `src/data/android-release.json`; nunca se codifican directamente en el componente. La interfaz muestra versión, compilación y tamaño, mientras el manifiesto versionado conserva además fecha, SHA-256 y URL pública.
- El APK se publica fuera de Git en Vercel Blob. `npm run sync:android:apk` selecciona o recibe la APK, la sube y actualiza el manifiesto; el flujo `/build apk` añade validación, compilación, comprobación de URL y checksum, y publicación de Git/Vercel.
- Los avisos sobre fuentes desconocidas deben limitar el permiso al navegador o gestor usado y recomendar desactivarlo después.

### Interactive / Data Surfaces
- Calculadora ROI, selector de voces y demo mantienen toda su funcionalidad, pero usan naranja Alchify en lugar del ámbar antiguo.
- Los paneles oscuros son negro canónico, sin marrones, transparencias ambientales ni círculos de luz.

## Do's and Don'ts

### Do:
- **Do** usar `#ff5a1f`, `#11100f`, `#fffaf3` y blanco como sistema base.
- **Do** diseñar cada breakpoint con intención, especialmente los bloques densos en móvil.
- **Do** usar bordes, reglas y bloques de color para separar jerarquías.
- **Do** preservar las funcionalidades existentes de voz, demo, reservas y acceso durante cambios visuales.

### Don't:
- **Don't** reintroducir la antigua dirección “Hospitality Acoustics” de ámbar/cobre/obsidiana.
- **Don't** usar gradientes, blur ambiental, glows, glassmorphism o sombras grandes.
- **Don't** usar `rounded-full`, `rounded-3xl` o píldoras como lenguaje general.
- **Don't** añadir decoraciones circulares gigantes detrás de contenido.
- **Don't** convertir la página en una colección de cards de SaaS genéricas.


## Product exploration — September 2026

The public shell remains orange/paper/black, with typography and thin rules. Use
`src/app/product.css` for the product surfaces; do not extend the legacy class
normalization rules for new components. The hero includes a small interactive
preview, followed by visible call, WhatsApp and Alchify App demonstrations
in that order, each with a direct anchor. Telephone setup is explained in the FAQ. Hover, focus and touch navigation must all work.

**Operational preview exception:** `.app-demo` deliberately mirrors the real app's
compact controls, copper primary color and semantic status colors from
`AlchifyAplicacion/Web/src/theme/tokens.ts`. Its small rounded controls are allowed
inside this explicit boundary. Chat bubbles may use their conventional shape.
This exception does not change the public brand palette or geometry.

Motion must explain a user action: playback, changing a view or advancing a chat.
No autoplay audio, decorative scrolling loops or mandatory animations. Honor
reduced motion. Demo dialogs use native modal focus handling and Escape dismissal.

All demo data are fictional and come from `src/lib/demo-data.ts`. Never embed
customer data or credentials. The App demo can simulate creation, editing, acceptance,
rejection and occupation locally. It must identify those actions as simulations,
offer reset and never send changes to a backend or persist visitor input.
