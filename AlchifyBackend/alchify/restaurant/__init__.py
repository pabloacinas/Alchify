"""Configuración externa y tipada del restaurante activo."""

from .runtime import (
    RestaurantRuntimeConfig,
    RestaurantRuntimeError,
    get_restaurant_config,
    initialize_restaurant_config,
    load_restaurant_config,
    reset_restaurant_config,
)

__all__ = [
    "RestaurantRuntimeConfig",
    "RestaurantRuntimeError",
    "get_restaurant_config",
    "initialize_restaurant_config",
    "load_restaurant_config",
    "reset_restaurant_config",
]
