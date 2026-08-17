-- Tabla de Ubicaciones
CREATE TABLE IF NOT EXISTS ubicaciones (
    id TEXT PRIMARY KEY,
    nombre TEXT NOT NULL
);

-- Tabla de Reservas
CREATE TABLE IF NOT EXISTS reservas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    fecha DATE NOT NULL,
    hora TIME NOT NULL,
    personas INTEGER NOT NULL,
    nombre TEXT NOT NULL,
    telefono TEXT NOT NULL,
    ubicacion_id TEXT,
    estado TEXT NOT NULL DEFAULT 'confirmada',
    codigo_confirmacion TEXT,
    creado_en TIMESTAMP DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY(ubicacion_id) REFERENCES ubicaciones(id)
);

-- Tabla de Mesas
CREATE TABLE IF NOT EXISTS mesas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    capacidad INTEGER NOT NULL,
    ubicacion_id TEXT NOT NULL,
    FOREIGN KEY(ubicacion_id) REFERENCES ubicaciones(id)
);

-- Relación Reservas-Mesas (Asignación física)
CREATE TABLE IF NOT EXISTS reservas_mesas (
    reserva_id INTEGER NOT NULL,
    mesa_id INTEGER NOT NULL,
    fecha DATE NOT NULL,
    hora_inicio TIME NOT NULL,
    hora_fin TIME NOT NULL,
    PRIMARY KEY(reserva_id, mesa_id),
    FOREIGN KEY(reserva_id) REFERENCES reservas(id),
    FOREIGN KEY(mesa_id) REFERENCES mesas(id)
);

CREATE INDEX IF NOT EXISTS idx_reservas_fecha_hora ON reservas(fecha, hora);
CREATE INDEX IF NOT EXISTS idx_asignacion_tiempo ON reservas_mesas(fecha, hora_inicio, hora_fin);
CREATE INDEX IF NOT EXISTS idx_asignacion_mesa_fecha ON reservas_mesas(mesa_id, fecha, hora_inicio, hora_fin);
