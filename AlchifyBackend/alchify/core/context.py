"""Acceso al contexto externo ya validado durante el arranque."""


def cargar_contexto_restaurante():
    from alchify.restaurant.runtime import get_restaurant_config
    from alchify.restaurant.schedule import schedule_context

    config = get_restaurant_config()
    return config.documents_context, schedule_context()
