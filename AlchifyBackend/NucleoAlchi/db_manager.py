import sqlite3
import os
import threading
from datetime import datetime, timedelta
from itertools import combinations

class DBManager:
    """
    Gestor de base de datos SQLite con asignación dinámica de mesas.
    Controla el bloqueo de 1 hora por reserva.
    """
    _write_lock = threading.Lock()
    
    def __init__(self, db_path, schema_path):
        self.db_path = db_path
        self.schema_path = schema_path
        self._local = threading.local()
        self._inicializar_db()

    def _get_connection(self):
        if not hasattr(self._local, "conn"):
            conn = sqlite3.connect(self.db_path, check_same_thread=True, timeout=10.0)
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute("PRAGMA synchronous=NORMAL;")
            self._local.conn = conn
        return self._local.conn

    def _inicializar_db(self):
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        with self._get_connection() as conn:
            with open(self.schema_path, 'r', encoding='utf-8') as f:
                conn.executescript(f.read())
            self._migrar_tabla_reservas(conn)
            conn.commit()

    def _migrar_tabla_reservas(self, conn):
        """Aplica migraciones simples para instalaciones previas sin columnas nuevas."""
        cursor = conn.execute("PRAGMA table_info(reservas)")
        columnas = {fila[1] for fila in cursor.fetchall()}

        if "estado" not in columnas:
            conn.execute("ALTER TABLE reservas ADD COLUMN estado TEXT NOT NULL DEFAULT 'confirmada'")
        if "codigo_confirmacion" not in columnas:
            conn.execute("ALTER TABLE reservas ADD COLUMN codigo_confirmacion TEXT")
        if "confirmado_en" not in columnas:
            conn.execute("ALTER TABLE reservas ADD COLUMN confirmado_en TIMESTAMP")
        if "ubicacion_id" not in columnas:
            conn.execute("ALTER TABLE reservas ADD COLUMN ubicacion_id TEXT")

        conn.execute("UPDATE reservas SET estado = 'confirmada' WHERE estado IS NULL OR estado = ''")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_reservas_estado ON reservas(estado)")
        conn.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_reservas_codigo_confirmacion "
            "ON reservas(codigo_confirmacion) WHERE codigo_confirmacion IS NOT NULL"
        )

    def calcular_hora_fin(self, hora_inicio_str, horas_duracion=1):
        """Calcula el final del turno de reserva."""
        inicio = datetime.strptime(hora_inicio_str, "%H:%M")
        fin = inicio + timedelta(hours=horas_duracion)
        return fin.strftime("%H:%M")

    def _obtener_mesas_libres(self, fecha_iso, hora_inicio, exclude_reserva_id=None, ubicacion_id=None):
        """Devuelve todas las mesas libres para una franja horaria."""
        hora_fin = self.calcular_hora_fin(hora_inicio)

        query = """
            SELECT id, capacidad
            FROM mesas
            WHERE id NOT IN (
                SELECT mesa_id
                FROM reservas_mesas
                WHERE fecha = ?
                AND (hora_inicio < ? AND hora_fin > ?)
                {}
            )
        """
        
        params = [fecha_iso, hora_fin, hora_inicio]
        if exclude_reserva_id:
            query = query.format("AND reserva_id != ?")
            params.append(exclude_reserva_id)
        else:
            query = query.format("")
            
        if ubicacion_id:
            query += " AND mesas.ubicacion_id = ?"
            params.append(ubicacion_id)
            
        query += " ORDER BY capacidad DESC, id ASC"

        with self._get_connection() as conn:
            cursor = conn.execute(query, tuple(params))
            return [{"id": fila[0], "capacidad": fila[1]} for fila in cursor.fetchall()]

    def encontrar_combinacion_mesas_disponibles(self, fecha_iso, hora_inicio, personas, exclude_reserva_id=None, ubicacion_id=None):
        """
        Busca la mejor combinación de mesas libres que cubra el aforo solicitado.
        Criterio: menor exceso de capacidad y, a igualdad, menor número de mesas.
        """
        mesas_libres = self._obtener_mesas_libres(fecha_iso, hora_inicio, exclude_reserva_id, ubicacion_id)
        if not mesas_libres:
            return []

        mejor = None
        mejor_score = None

        for r in range(1, len(mesas_libres) + 1):
            for combo in combinations(mesas_libres, r):
                capacidad_total = sum(mesa["capacidad"] for mesa in combo)
                if capacidad_total < personas:
                    continue

                exceso = capacidad_total - personas
                score = (exceso, r)

                if mejor is None or score < mejor_score:
                    mejor = list(combo)
                    mejor_score = score

            if mejor_score is not None and mejor_score[0] == 0:
                # No puede existir mejor que capacidad exacta con ese o menor número de mesas.
                break

        return mejor or []

    def encontrar_mesa_disponible(self, fecha_iso, hora_inicio, personas, ubicacion_id=None):
        """
        Busca una mesa libre que quepa el número de personas.
        Utiliza lógica de solapamiento de intervalos:
        Una mesa está ocupada si (inicio_nueva < fin_existente) Y (fin_nueva > inicio_existente).
        """
        combinacion = self.encontrar_combinacion_mesas_disponibles(fecha_iso, hora_inicio, personas, ubicacion_id=ubicacion_id)
        if len(combinacion) == 1:
            return combinacion[0]
        return None

    def crear_reserva_con_mesa(self, fecha_iso, hora_inicio, personas, nombre, telefono, mesa_id):
        """Compatibilidad: inserta reserva con una mesa."""
        return self.crear_reserva_con_mesas(
            fecha_iso,
            hora_inicio,
            personas,
            nombre,
            telefono,
            [mesa_id],
        )

    def crear_reserva_con_mesas(self, fecha_iso, hora_inicio, personas, nombre, telefono, mesa_ids):
        """Inserta la reserva y la asignación de una o más mesas en una transacción."""
        if not mesa_ids:
            return False

        hora_fin = self.calcular_hora_fin(hora_inicio)

        try:
            with self._get_connection() as conn:
                cursor = conn.execute(
                    "INSERT INTO reservas (fecha, hora, personas, nombre, telefono, estado, creado_en) VALUES (?, ?, ?, ?, ?, 'confirmada', datetime('now', 'localtime'))",
                    (fecha_iso, hora_inicio, personas, nombre, telefono)
                )
                reserva_id = cursor.lastrowid

                for mesa_id in mesa_ids:
                    conn.execute(
                        "INSERT INTO reservas_mesas (reserva_id, mesa_id, fecha, hora_inicio, hora_fin) VALUES (?, ?, ?, ?, ?)",
                        (reserva_id, mesa_id, fecha_iso, hora_inicio, hora_fin)
                    )

                conn.commit()
                mesas_txt = ", ".join(str(mid) for mid in mesa_ids)
                print(f"[DB] Mesas [{mesas_txt}] asignadas a {nombre} para las {hora_inicio}")
                return True
        except Exception as e:
            print(f"[DB] Error al grabar reserva con mesas: {e}")
            return False

    def crear_reserva_confirmada(self, fecha_iso, hora_inicio, personas, nombre, telefono, codigo_confirmacion, ubicacion_id=None):
        """Crea directamente una reserva confirmada con asignación automática de mesas y código."""
        with self._write_lock:
            try:
                mesas = self.encontrar_combinacion_mesas_disponibles(fecha_iso, hora_inicio, personas, ubicacion_id=ubicacion_id)
                if not mesas:
                    alternativas = self.buscar_huecos_alternativos(fecha_iso, hora_inicio, personas, ubicacion_id=ubicacion_id)
                    return {
                        "ok": False,
                        "reason": "sin_disponibilidad",
                        "alternativas": alternativas,
                    }

                hora_fin = self.calcular_hora_fin(hora_inicio)
                mesa_ids = [mesa["id"] for mesa in mesas]

                with self._get_connection() as conn:
                    cursor = conn.execute(
                        """
                        INSERT INTO reservas (fecha, hora, personas, nombre, telefono, ubicacion_id, estado, codigo_confirmacion, confirmado_en, creado_en)
                        VALUES (?, ?, ?, ?, ?, ?, 'confirmada', ?, datetime('now', 'localtime'), datetime('now', 'localtime'))
                        """,
                        (fecha_iso, hora_inicio, personas, nombre, telefono, ubicacion_id, codigo_confirmacion)
                    )
                    reserva_id = cursor.lastrowid

                    for mesa_id in mesa_ids:
                        conn.execute(
                            "INSERT INTO reservas_mesas (reserva_id, mesa_id, fecha, hora_inicio, hora_fin) VALUES (?, ?, ?, ?, ?)",
                            (reserva_id, mesa_id, fecha_iso, hora_inicio, hora_fin)
                        )

                    conn.commit()
                    mesas_txt = ", ".join(str(mid) for mid in mesa_ids)
                    print(f"[DB] Reserva {reserva_id} confirmada con mesas [{mesas_txt}] para {nombre} a las {hora_inicio} (código {codigo_confirmacion})")
                    return {
                        "ok": True,
                        "reserva_id": reserva_id,
                        "fecha": fecha_iso,
                        "hora": hora_inicio,
                        "personas": personas,
                        "nombre": nombre,
                        "telefono": telefono,
                        "mesa_ids": mesa_ids,
                    }
            except Exception as e:
                print(f"[DB] Error al crear reserva confirmada: {e}")
                return {"ok": False, "reason": str(e)}

    def buscar_huecos_alternativos(self, fecha_iso, hora_original, personas, ubicacion_id=None):
        """Busca huecos donde haya combinación de mesas disponible."""
        formato_hora = "%H:%M"
        hora_dt = datetime.strptime(hora_original, formato_hora)
        huecos_disponibles = []
        
        for i in range(1, 7):  # solo hacia adelante
            nueva_hora_dt = hora_dt + timedelta(minutes=30 * i)
            nueva_hora = nueva_hora_dt.strftime(formato_hora)

            if self.encontrar_combinacion_mesas_disponibles(fecha_iso, nueva_hora, personas, ubicacion_id=ubicacion_id):
                huecos_disponibles.append(nueva_hora)
                if len(huecos_disponibles) >= 3:
                    break
                
        return huecos_disponibles

    def _es_reserva_vigente(self, reserva):
        """Comprueba si la reserva no ha transcurrido aún en fecha/hora."""
        if not reserva:
            return False
        fecha_str = str(reserva.get("fecha") or "")
        hora_str = str(reserva.get("hora") or "00:00")
        try:
            dt = datetime.strptime(f"{fecha_str} {hora_str}", "%Y-%m-%d %H:%M")
            return dt >= datetime.now()
        except Exception:
            try:
                dt = datetime.strptime(fecha_str, "%Y-%m-%d")
                return dt.date() >= datetime.now().date()
            except Exception:
                return False

    def obtener_reserva_por_codigo(self, codigo_confirmacion):
        codigo = (codigo_confirmacion or "").strip().upper()
        if not codigo: return None
        try:
            with self._get_connection() as conn:
                prev_row_factory = conn.row_factory
                conn.row_factory = sqlite3.Row
                try:
                    fila = conn.execute(
                        "SELECT * FROM reservas WHERE codigo_confirmacion = ? AND estado IN ('confirmada', 'pendiente')",
                        (codigo,)
                    ).fetchone()
                    if fila:
                        res = dict(fila)
                        if self._es_reserva_vigente(res):
                            return res
                    return None
                finally:
                    conn.row_factory = prev_row_factory
        except Exception as e:
            print(f"[DB] Error al obtener reserva por código: {e}")
            return None

    def obtener_reservas_por_nombre(self, nombre):
        if not nombre: return []
        try:
            with self._get_connection() as conn:
                prev_row_factory = conn.row_factory
                conn.row_factory = sqlite3.Row
                try:
                    filas = conn.execute(
                        "SELECT * FROM reservas WHERE nombre LIKE ? AND estado IN ('confirmada', 'pendiente') ORDER BY fecha ASC, hora ASC",
                        (f"%{nombre.strip()}%",)
                    ).fetchall()
                    reservas = [dict(f) for f in filas]
                    return [r for r in reservas if self._es_reserva_vigente(r)]
                finally:
                    conn.row_factory = prev_row_factory
        except Exception as e:
            print(f"[DB] Error al obtener reservas por nombre: {e}")
            return []

    def cancelar_reserva(self, reserva_id):
        try:
            with self._get_connection() as conn:
                conn.execute("UPDATE reservas SET estado = 'cancelada' WHERE id = ?", (reserva_id,))
                conn.execute("DELETE FROM reservas_mesas WHERE reserva_id = ?", (reserva_id,))
                conn.commit()
                return True
        except Exception as e:
            print(f"[DB] Error al cancelar reserva: {e}")
            return False

    def modificar_reserva_confirmada(self, reserva_id, nueva_fecha, nueva_hora, nuevas_personas, nuevo_codigo, nueva_ubicacion=None):
        """
        Modifica directamente una reserva existente con nuevos datos, reasigna mesas y la mantiene confirmada.
        """
        with self._write_lock:
            try:
                mesas = self.encontrar_combinacion_mesas_disponibles(nueva_fecha, nueva_hora, nuevas_personas, exclude_reserva_id=reserva_id, ubicacion_id=nueva_ubicacion)
                if not mesas:
                    return False
                hora_fin = self.calcular_hora_fin(nueva_hora)
                mesa_ids = [m["id"] for m in mesas]

                with self._get_connection() as conn:
                    conn.execute(
                        """
                        UPDATE reservas 
                        SET fecha = ?, hora = ?, personas = ?, ubicacion_id = COALESCE(?, ubicacion_id), estado = 'confirmada', codigo_confirmacion = ?, confirmado_en = datetime('now', 'localtime')
                        WHERE id = ?
                        """,
                        (nueva_fecha, nueva_hora, nuevas_personas, nueva_ubicacion, nuevo_codigo, reserva_id)
                    )
                    conn.execute("DELETE FROM reservas_mesas WHERE reserva_id = ?", (reserva_id,))
                    for mesa_id in mesa_ids:
                        conn.execute(
                            "INSERT INTO reservas_mesas (reserva_id, mesa_id, fecha, hora_inicio, hora_fin) VALUES (?, ?, ?, ?, ?)",
                            (reserva_id, mesa_id, nueva_fecha, nueva_hora, hora_fin)
                        )
                    conn.commit()
                    print(f"[DB] Reserva {reserva_id} modificada y confirmada con nuevas mesas {mesa_ids}")
                    return True
            except Exception as e:
                print(f"[DB] Error al modificar reserva confirmada: {e}")
                return False

    def obtener_reserva_activa_por_telefono(self, telefono):
        """Devuelve la reserva confirmada más reciente para un número de teléfono.
        
        Acepta el teléfono en cualquier formato (con/sin prefijo, con/sin 'whatsapp:').
        Busca coincidencias flexibles: si la BD tiene '612345678' y se busca '+34612345678',
        también coincidirá.
        """
        import re
        if not telefono:
            return None
        # Limpiar: quitar "whatsapp:", espacios, guiones, paréntesis
        limpio = re.sub(r"^whatsapp:", "", str(telefono), flags=re.IGNORECASE)
        limpio = re.sub(r"[\s\-\(\)\+]", "", limpio)
        # Quedarnos con los últimos 9 dígitos (formato español)
        if len(limpio) >= 9:
            sufijo = limpio[-9:]
        else:
            sufijo = limpio

        try:
            with self._get_connection() as conn:
                prev_row_factory = conn.row_factory
                conn.row_factory = sqlite3.Row
                try:
                    # Buscar por los últimos 9 dígitos del teléfono para máxima flexibilidad
                    filas = conn.execute(
                        """
                        SELECT * FROM reservas
                        WHERE estado = 'confirmada'
                        ORDER BY id DESC
                        """
                    ).fetchall()

                    for fila in filas:
                        res_dict = dict(fila)
                        if not self._es_reserva_vigente(res_dict):
                            continue
                        tel_db = re.sub(r"[\s\-\(\)\+]", "", str(res_dict["telefono"] or ""))
                        if len(tel_db) >= 9:
                            tel_db_sufijo = tel_db[-9:]
                        else:
                            tel_db_sufijo = tel_db
                        if tel_db_sufijo == sufijo:
                            return res_dict
                    return None
                finally:
                    conn.row_factory = prev_row_factory
        except Exception as e:
            print(f"[DB] Error al obtener reserva activa por teléfono: {e}")
            return None
