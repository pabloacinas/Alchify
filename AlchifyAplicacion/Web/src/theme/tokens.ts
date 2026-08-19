export const colors = {
  // Base backgrounds & surfaces
  background: '#F8F5EE',       // Marfil suave para área operativa
  backgroundDark: '#171513',   // Carbón Alchify
  surface: '#FFFFFF',          // Papel blanco limpio para tarjetas y filas
  surfaceSubtle: '#F1EBE0',    // Superficie suave para inputs, tabs y chips
  surfaceHighlight: '#E8DEC9', // Highlight al presionar o hover suave
  surfaceDark: '#23201C',      // Superficie oscura secundaria

  // Tipografía & Contrastes
  ink: '#1C1917',              // Texto principal (alto contraste)
  inkSecondary: '#44403C',     // Subtítulos y etiquetas secundarias
  muted: '#78716C',            // Metadatos, ayudas y placeholders
  mutedLight: '#A8A29E',       // Iconos discretos y bordes sutiles

  // Bordes y Divisores
  line: '#E7DFD3',             // Borde estándar
  lineSubtle: '#F0E9DF',       // Divisor interno muy suave
  lineStrong: '#CBD5E1',       // Borde interactivo / focus
  borderDark: '#2E2A25',       // Borde para modo oscuro

  // Color Primario de Marca (Terracota / Ámbar Alchify)
  primary: '#E07A2B',          // Terracota / Ámbar Alchify oficial (AlchifyWeb)
  primaryHover: '#C8651B',     // Hover
  primaryActive: '#A04E24',    // Active / Pressed
  primarySubtle: '#FAF0E8',    // Fondo suave para elementos destacados primarios
  primaryBorder: '#E8C5B0',    // Borde suave de acento

  // Estados Semánticos
  success: '#2D6A4F',          // Verde bosque sobrio
  successBg: '#E8F4EE',
  successBorder: '#C2E4D2',

  warning: '#B45309',          // Ámbar discreto
  warningBg: '#FEF3C7',
  warningBorder: '#FDE68A',

  danger: '#B91C1C',           // Rojo suave
  dangerBg: '#FEE2E2',
  dangerBorder: '#FECACA',

  neutral: '#52525B',          // Gris para finalizadas
  neutralBg: '#F4F4F5',
  neutralBorder: '#E4E4E7',

  // Alias y compatibilidad con código existente
  charcoal: '#171513',
  charcoalSoft: '#23201C',
  ivory: '#F8F5EE',
  ivoryDeep: '#E8DEC9',
  paper: '#FFFFFF',
  copper: '#E07A2B',
  copperDark: '#C8651B',
  white: '#FFFFFF',
} as const;

export const spacing = {
  xxs: 2,
  xs: 4,
  sm: 8,
  md: 12,
  lg: 16,
  xl: 20,
  xxl: 28,
  xxxl: 40,
} as const;

export const radius = {
  xs: 4,
  sm: 8,
  md: 10,
  lg: 14,
  xl: 18,
  pill: 999,
} as const;

export const touchTarget = 48; // Accesibilidad táctil óptima

export const typography = {
  fontFamily: 'Inter, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif',
  brandFontFamily: 'Outfit, system-ui, -apple-system, BlinkMacSystemFont, sans-serif',
  pageTitle: { fontSize: 26, lineHeight: 32, fontWeight: '800' as const, letterSpacing: -0.5 },
  sectionTitle: { fontSize: 18, lineHeight: 24, fontWeight: '700' as const, letterSpacing: -0.3 },
  itemTitle: { fontSize: 16, lineHeight: 22, fontWeight: '600' as const },
  body: { fontSize: 15, lineHeight: 21, fontWeight: '400' as const },
  bodyMedium: { fontSize: 15, lineHeight: 21, fontWeight: '500' as const },
  caption: { fontSize: 13, lineHeight: 18, fontWeight: '400' as const },
  captionMedium: { fontSize: 13, lineHeight: 18, fontWeight: '500' as const },
  label: { fontSize: 13, lineHeight: 17, fontWeight: '600' as const, letterSpacing: 0.2 },
  badge: { fontSize: 11, lineHeight: 15, fontWeight: '700' as const, letterSpacing: 0.3 },
  time: { fontSize: 18, lineHeight: 22, fontWeight: '800' as const, fontVariant: ['tabular-nums' as const] },
} as const;

export const shadows = {
  sm: {
    shadowColor: '#171513',
    shadowOffset: { width: 0, height: 1 },
    shadowOpacity: 0.05,
    shadowRadius: 3,
    elevation: 1,
  },
  md: {
    shadowColor: '#171513',
    shadowOffset: { width: 0, height: 4 },
    shadowOpacity: 0.08,
    shadowRadius: 10,
    elevation: 3,
  },
  lg: {
    shadowColor: '#171513',
    shadowOffset: { width: 0, height: 8 },
    shadowOpacity: 0.12,
    shadowRadius: 20,
    elevation: 6,
  },
  fab: {
    shadowColor: '#C8651B',
    shadowOffset: { width: 0, height: 6 },
    shadowOpacity: 0.25,
    shadowRadius: 12,
    elevation: 5,
  },
} as const;
