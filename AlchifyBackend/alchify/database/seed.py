import logging
from sqlalchemy import select
from alchify.database.engine import get_db_session
from alchify.database.models import Ubicacion, Mesa
from restaurant.config import LOCATIONS, TABLES

logger = logging.getLogger(__name__)

def seed_database():
    """
    Carga idempotente de ubicaciones y mesas desde la configuración estática.
    Las mesas y ubicaciones existentes no se tocan. Las nuevas se insertan.
    Las eliminadas de la config se ignoran (para mantener historial de reservas).
    """
    logger.info("Sincronizando ubicaciones y mesas con la base de datos...")
    try:
        with get_db_session() as session:
            # 1. Sincronizar ubicaciones
            for loc in LOCATIONS:
                ubicacion = session.execute(
                    select(Ubicacion).where(Ubicacion.id == loc["id"])
                ).scalar_one_or_none()
                
                if ubicacion:
                    ubicacion.nombre = loc["nombre"]
                else:
                    session.add(Ubicacion(id=loc["id"], nombre=loc["nombre"]))
            
            session.flush()

            # 2. Sincronizar mesas
            for t in TABLES:
                mesa = session.execute(
                    select(Mesa).where(Mesa.id == t["id"])
                ).scalar_one_or_none()
                
                if mesa:
                    mesa.ubicacion_id = t["ubicacion_id"]
                    mesa.capacidad = t["capacidad"]
                else:
                    session.add(Mesa(
                        id=t["id"],
                        ubicacion_id=t["ubicacion_id"],
                        capacidad=t["capacidad"],
                        activa=True
                    ))
                    
        logger.info("Sincronización de base de datos completada con éxito.")
    except Exception as e:
        logger.error(f"Error al sincronizar base de datos: {e}")
        raise
