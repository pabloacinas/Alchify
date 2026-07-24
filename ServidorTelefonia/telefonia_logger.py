import os
import time
import logging

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOGS_DIR = os.path.join(PROJECT_ROOT, "Logs")

def get_call_logger(telefono, call_suffix=None):
    """
    Crea y configura un logger específico para una llamada telefónica.
    Escribe tanto en consola como en un archivo de log específico.
    """
    os.makedirs(LOGS_DIR, exist_ok=True)

    safe_telefono = "".join(c for c in telefono if c.isalnum() or c in "+")
    if not safe_telefono:
        safe_telefono = "desconocido"

    if not call_suffix:
        call_suffix = time.strftime('%Y-%m-%d_%H-%M-%S')

    log_path = os.path.join(LOGS_DIR, f"{safe_telefono}_{call_suffix}.log")
    logger_name = f"Call_{safe_telefono}_{call_suffix}"
    
    logger = logging.getLogger(logger_name)
    logger.setLevel(logging.INFO)
    
    # Prevenir handlers duplicados si se llama múltiples veces
    if logger.hasHandlers():
        logger.handlers.clear()
        
    formatter = logging.Formatter('[%(asctime)s] %(message)s', datefmt='%H:%M:%S')
    
    # Escribir en archivo
    fh = logging.FileHandler(log_path, encoding='utf-8')
    fh.setFormatter(formatter)
    logger.addHandler(fh)
    
    # Escribir en consola
    ch = logging.StreamHandler()
    ch.setFormatter(formatter)
    logger.addHandler(ch)
    
    # Evitar propagación al root logger para no duplicar en terminal
    logger.propagate = False
    
    return logger


def close_call_logger(logger):
    """Vacía y cierra los handlers del logger al terminar una llamada."""
    for handler in list(logger.handlers):
        try:
            handler.flush()
            handler.close()
        finally:
            logger.removeHandler(handler)
