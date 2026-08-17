"""Carga de documentos de contexto del restaurante."""

from pathlib import Path


def get_marker_converter():
    """Crea el convertidor PDF bajo demanda."""
    try:
        from marker.converters.pdf import PdfConverter
        from marker.models import create_model_dict

        print("Inicializando modelos de Marker...")
        return PdfConverter(artifact_dict=create_model_dict())
    except Exception as error:
        print(f"Error al inicializar Marker: {error}")
        return None


def procesar_pdf(ruta_pdf, ruta_cache, converter=None, nombre="archivo"):
    """Lee una caché Markdown vigente o genera una a partir del PDF."""
    pdf_path = Path(ruta_pdf)
    cache_path = Path(ruta_cache)
    try:
        if not pdf_path.exists():
            print(f"ADVERTENCIA: No se encontró {nombre}")
            return ""

        # `git archive` y algunas capas Docker pueden conservar la misma marca
        # temporal para el PDF y su caché versionada. La igualdad sigue siendo
        # una caché válida; así el runtime no intenta cargar Marker ni escribir
        # sobre un filesystem de solo lectura durante el arranque.
        if cache_path.exists() and cache_path.stat().st_mtime >= pdf_path.stat().st_mtime:
            print(f"Cargando {nombre} desde caché...")
            return cache_path.read_text(encoding="utf-8")

        if converter is None:
            converter = get_marker_converter()
        if converter is None:
            return ""

        print(f"Procesando {nombre} con Marker...")
        rendered = converter(str(pdf_path))
        cache_path.write_text(rendered.markdown, encoding="utf-8")
        return rendered.markdown
    except Exception as error:
        print(f"Error procesando {nombre}: {error}")
        return ""


def cargar_contexto_restaurante():
    """Carga carta y horario, procesando PDFs solo si la caché no es válida."""
    from restaurant.config import (
        MENU_CACHE_PATH,
        MENU_PDF_PATH,
        SCHEDULE_CACHE_PATH,
        SCHEDULE_PDF_PATH,
    )

    converter = None
    if not MENU_CACHE_PATH.exists() or not SCHEDULE_CACHE_PATH.exists():
        converter = get_marker_converter()

    carta_md = procesar_pdf(MENU_PDF_PATH, MENU_CACHE_PATH, converter, "carta")
    horario_md = procesar_pdf(SCHEDULE_PDF_PATH, SCHEDULE_CACHE_PATH, converter, "horario")
    return carta_md, horario_md
