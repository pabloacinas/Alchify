from alchify.reservations.normalization import (
    nombre_coincide,
    normalizar_nombre_busqueda,
)


def test_normaliza_tildes_caja_y_separadores():
    assert normalizar_nombre_busqueda("  JOSÉ-Luis  ") == "jose luis"
    assert nombre_coincide("Reserva de José.Luis", "jose luis")


def test_no_aplica_coincidencia_difusa_a_nombres_distintos():
    assert not nombre_coincide("José Manuel", "José Luis")
