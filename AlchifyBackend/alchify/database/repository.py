import logging
import secrets
import re
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Any

from sqlalchemy import select, and_, or_, func, text
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm.exc import NoResultFound

from alchify.database.models import Reserva, Mesa, ReservaMesa
from alchify.database.engine import get_db_session
from restaurant.config import RESERVATION_DURATION_HOURS

logger = logging.getLogger(__name__)

class PostgresRepository:
    """
    Repositorio PostgreSQL para reservas. Reemplaza al antiguo DBManager.
    Usa transacciones atómicas y restricciones exclusivas (EXCLUDE) de PostgreSQL
    para prevenir concurrencia, en lugar de locks en memoria.
    """

    def _normalizar_telefono(self, telefono: str) -> str:
        """Centraliza la normalización de teléfonos."""
        if not telefono:
            return ""
        limpio = re.sub(r"^whatsapp:", "", str(telefono), flags=re.IGNORECASE)
        limpio = re.sub(r"[\s\-\(\)\+]", "", limpio)
        if len(limpio) >= 9:
            return limpio[-9:]
        return limpio

    def _generar_codigo(self) -> str:
        """Genera un código de 6 dígitos."""
        # Se genera un código de 6 dígitos
        return f"{secrets.randbelow(1000000):06d}"

    def calcular_hora_fin(self, inicio: datetime, horas_duracion: int = None) -> datetime:
        if horas_duracion is None:
            horas_duracion = RESERVATION_DURATION_HOURS
        return inicio + timedelta(hours=horas_duracion)

    def _es_reserva_vigente(self, reserva: Reserva) -> bool:
        """Comprueba si la reserva no ha transcurrido aún."""
        return reserva.inicio >= datetime.now(reserva.inicio.tzinfo)

    def encontrar_combinacion_mesas_disponibles(
        self, session: Session, inicio: datetime, fin: datetime, personas: int,
        exclude_reserva_id: Optional[int] = None, ubicacion_id: Optional[str] = None
    ) -> List[Mesa]:
        """
        Busca mesas disponibles para el aforo bloqueándolas con SELECT FOR UPDATE para evitar carreras.
        """
        # 1. Bloquear mesas candidatas en orden de ID para evitar deadlocks
        query_mesas = select(Mesa).where(Mesa.activa == True).order_by(Mesa.id.asc()).with_for_update()
        if ubicacion_id:
            query_mesas = query_mesas.where(Mesa.ubicacion_id == ubicacion_id)
        
        mesas_candidatas = session.execute(query_mesas).scalars().all()

        # 2. Consultar ocupación
        query_ocupadas = select(ReservaMesa.mesa_id).where(
            and_(
                ReservaMesa.inicio < fin,
                ReservaMesa.fin > inicio
            )
        )
        if exclude_reserva_id is not None:
            query_ocupadas = query_ocupadas.where(ReservaMesa.reserva_id != exclude_reserva_id)
            
        mesas_ocupadas_ids = set(session.execute(query_ocupadas).scalars().all())

        mesas_libres = [m for m in mesas_candidatas if m.id not in mesas_ocupadas_ids]

        if not mesas_libres:
            return []

        # 3. Calcular la combinación óptima
        mejor_combo = []
        mejor_score = None
        
        from itertools import combinations
        for r in range(1, len(mesas_libres) + 1):
            for combo in combinations(mesas_libres, r):
                capacidad_total = sum(m.capacidad for m in combo)
                if capacidad_total < personas:
                    continue

                exceso = capacidad_total - personas
                score = (exceso, r)

                if mejor_score is None or score < mejor_score:
                    mejor_combo = list(combo)
                    mejor_score = score

            if mejor_score is not None and mejor_score[0] == 0:
                break

        return mejor_combo

    def crear_reserva_confirmada(
        self, inicio: datetime, personas: int, nombre: str, telefono: str, ubicacion_id: str
    ) -> Dict[str, Any]:
        fin = self.calcular_hora_fin(inicio)
        tel_norm = self._normalizar_telefono(telefono)
        
        # Reintentar generación de código hasta 5 veces en caso de colisión
        intentos = 0
        while intentos < 5:
            try:
                with get_db_session() as session:
                    mesas = self.encontrar_combinacion_mesas_disponibles(session, inicio, fin, personas, ubicacion_id=ubicacion_id)
                    if not mesas:
                        # No hay disponibilidad, buscar alternativas
                        alternativas = self.buscar_huecos_alternativos(inicio, personas, ubicacion_id)
                        return {
                            "ok": False,
                            "reason": "sin_disponibilidad",
                            "alternativas": alternativas
                        }
                    
                    codigo = self._generar_codigo()
                    
                    reserva = Reserva(
                        ubicacion_id=ubicacion_id,
                        inicio=inicio,
                        fin=fin,
                        personas=personas,
                        nombre=nombre,
                        telefono=telefono,
                        telefono_normalizado=tel_norm,
                        estado="confirmada",
                        codigo_confirmacion=codigo
                    )
                    session.add(reserva)
                    session.flush() # Para obtener el ID

                    mesa_ids = []
                    for mesa in mesas:
                        rm = ReservaMesa(
                            reserva_id=reserva.id,
                            mesa_id=mesa.id,
                            inicio=inicio,
                            fin=fin
                        )
                        session.add(rm)
                        mesa_ids.append(mesa.id)
                    
                    # El commit se hace automáticamente en get_db_session
                    return {
                        "ok": True,
                        "reserva_id": reserva.id,
                        "fecha": inicio.strftime("%Y-%m-%d"),
                        "hora": inicio.strftime("%H:%M"),
                        "personas": personas,
                        "nombre": nombre,
                        "telefono": telefono,
                        "mesa_ids": mesa_ids,
                        "codigo_confirmacion": codigo
                    }
            except IntegrityError as e:
                # Verificar si es un error de código único o colisión de rango
                if "uq_mesas_sin_solapamiento" in str(e):
                    logger.warning("Carrera de condición detectada: colisión de exclusión de mesa.")
                    intentos += 1
                    # En caso de exclusión, podemos intentar de nuevo (podría encontrar otra mesa)
                elif "codigo_confirmacion" in str(e):
                    logger.warning(f"Colisión de código {codigo}. Reintentando...")
                    intentos += 1
                else:
                    logger.error(f"Error de base de datos al crear reserva: {e}")
                    return {"ok": False, "reason": str(e)}
            except Exception as e:
                logger.error(f"Error inesperado al crear reserva: {e}")
                return {"ok": False, "reason": str(e)}
                
        return {"ok": False, "reason": "sin_disponibilidad"}

    def buscar_huecos_alternativos(self, inicio: datetime, personas: int, ubicacion_id: Optional[str] = None) -> List[str]:
        huecos_disponibles = []
        try:
            with get_db_session() as session:
                for i in range(1, 7):
                    nueva_hora = inicio + timedelta(minutes=30 * i)
                    fin = self.calcular_hora_fin(nueva_hora)
                    mesas = self.encontrar_combinacion_mesas_disponibles(session, nueva_hora, fin, personas, ubicacion_id=ubicacion_id)
                    if mesas:
                        huecos_disponibles.append(nueva_hora.strftime("%H:%M"))
                        if len(huecos_disponibles) >= 3:
                            break
        except Exception as e:
            logger.error(f"Error buscando alternativas: {e}")
        return huecos_disponibles

    def _reserva_to_dict(self, r: Reserva) -> Dict[str, Any]:
        """Convierte modelo Reserva a dict para mantener el contrato actual."""
        return {
            "id": r.id,
            "ubicacion_id": r.ubicacion_id,
            "fecha": r.inicio.strftime("%Y-%m-%d"),
            "hora": r.inicio.strftime("%H:%M"),
            "personas": r.personas,
            "nombre": r.nombre,
            "telefono": r.telefono,
            "estado": r.estado,
            "codigo_confirmacion": r.codigo_confirmacion
        }

    def obtener_reserva_por_codigo(self, codigo_confirmacion: str) -> Optional[Dict[str, Any]]:
        codigo = (codigo_confirmacion or "").strip().upper()
        if not codigo: return None
        try:
            with get_db_session() as session:
                reserva = session.execute(
                    select(Reserva).where(
                        and_(Reserva.codigo_confirmacion == codigo, Reserva.estado == 'confirmada')
                    )
                ).scalar_one_or_none()
                if reserva and self._es_reserva_vigente(reserva):
                    return self._reserva_to_dict(reserva)
        except Exception as e:
            logger.error(f"Error al obtener reserva por código: {e}")
        return None

    def obtener_reservas_por_nombre(self, nombre: str) -> List[Dict[str, Any]]:
        if not nombre: return []
        try:
            with get_db_session() as session:
                reservas = session.execute(
                    select(Reserva).where(
                        and_(
                            Reserva.nombre.ilike(f"%{nombre.strip()}%"),
                            Reserva.estado == 'confirmada'
                        )
                    ).order_by(Reserva.inicio.asc())
                ).scalars().all()
                
                return [self._reserva_to_dict(r) for r in reservas if self._es_reserva_vigente(r)]
        except Exception as e:
            logger.error(f"Error al obtener reservas por nombre: {e}")
            return []

    def obtener_reserva_activa_por_telefono(self, telefono: str) -> Optional[Dict[str, Any]]:
        tel_norm = self._normalizar_telefono(telefono)
        if not tel_norm: return None
        
        try:
            with get_db_session() as session:
                reservas = session.execute(
                    select(Reserva).where(
                        and_(
                            Reserva.telefono_normalizado == tel_norm,
                            Reserva.estado == 'confirmada'
                        )
                    ).order_by(Reserva.inicio.desc())
                ).scalars().all()
                
                for r in reservas:
                    if self._es_reserva_vigente(r):
                        return self._reserva_to_dict(r)
        except Exception as e:
            logger.error(f"Error al obtener reserva por teléfono: {e}")
        return None

    def cancelar_reserva(self, reserva_id: int) -> str:
        """Devuelve 'cancelada', 'ya_cancelada', o 'no_encontrada'"""
        try:
            with get_db_session() as session:
                reserva = session.execute(
                    select(Reserva).where(Reserva.id == reserva_id).with_for_update()
                ).scalar_one_or_none()
                
                if not reserva:
                    return 'no_encontrada'
                
                if reserva.estado == 'cancelada':
                    return 'ya_cancelada'
                
                reserva.estado = 'cancelada'
                
                # Eliminar asignaciones de mesas
                session.execute(
                    select(ReservaMesa).where(ReservaMesa.reserva_id == reserva_id)
                ) # This is just SELECT, we need DELETE
                session.query(ReservaMesa).filter(ReservaMesa.reserva_id == reserva_id).delete()
                
                return 'cancelada'
        except Exception as e:
            logger.error(f"Error al cancelar reserva: {e}")
            return 'error'

    def modificar_reserva_confirmada(
        self, reserva_id: int, nueva_fecha_inicio: datetime, 
        nuevas_personas: int, nuevo_codigo: str, nueva_ubicacion: Optional[str] = None
    ) -> bool:
        """Modifica reserva existente reasignando mesas. Mantiene integridad."""
        try:
            with get_db_session() as session:
                # 1. Bloquear reserva
                reserva = session.execute(
                    select(Reserva).where(Reserva.id == reserva_id).with_for_update()
                ).scalar_one_or_none()
                
                if not reserva or reserva.estado != 'confirmada':
                    return False
                
                nuevo_fin = self.calcular_hora_fin(nueva_fecha_inicio)
                
                # 3. Buscar nuevas mesas (excluyendo la reserva actual)
                ubicacion = nueva_ubicacion if nueva_ubicacion else reserva.ubicacion_id
                mesas = self.encontrar_combinacion_mesas_disponibles(
                    session, nueva_fecha_inicio, nuevo_fin, nuevas_personas, 
                    exclude_reserva_id=reserva_id, ubicacion_id=ubicacion
                )
                
                if not mesas:
                    return False
                
                # 4. Actualizar reserva
                reserva.inicio = nueva_fecha_inicio
                reserva.fin = nuevo_fin
                reserva.personas = nuevas_personas
                reserva.ubicacion_id = ubicacion
                reserva.codigo_confirmacion = nuevo_codigo
                
                # 5. Reasignar mesas
                session.query(ReservaMesa).filter(ReservaMesa.reserva_id == reserva_id).delete()
                
                for mesa in mesas:
                    rm = ReservaMesa(
                        reserva_id=reserva.id,
                        mesa_id=mesa.id,
                        inicio=nueva_fecha_inicio,
                        fin=nuevo_fin
                    )
                    session.add(rm)
                    
                # Commit se hace automático
                return True
        except IntegrityError as e:
            logger.error(f"IntegrityError al modificar reserva: {e}")
            return False
        except Exception as e:
            logger.error(f"Error inesperado al modificar reserva: {e}")
            return False
