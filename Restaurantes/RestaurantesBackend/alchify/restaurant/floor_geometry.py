"""Logical floor geometry; kept in parity with the universal client's helpers."""
from math import cos, sin, radians

TABLE_HEIGHT = 92
CHAIR_RADIUS = 6
CHAIR_OFFSET = 20


def table_width(capacity):
    return 104 if capacity <= 2 else 126 if capacity <= 4 else 158 if capacity <= 6 else 186


def default_chairs(capacity):
    width = table_width(capacity)
    pairs = capacity // 2
    chairs = []
    for side, y in enumerate((-CHAIR_OFFSET, TABLE_HEIGHT + CHAIR_OFFSET)):
        for index in range(pairs):
            chairs.append({"id": side * pairs + index + 1,
                           "x": width * (index + 1) / (pairs + 1), "y": y})
    if capacity % 2:
        chairs.append({"id": capacity, "x": width + CHAIR_OFFSET, "y": TABLE_HEIGHT / 2})
    return chairs


def transform_point(x, y, capacity, rotation):
    cx, cy = table_width(capacity) / 2, TABLE_HEIGHT / 2
    angle = radians(rotation)
    dx, dy = x - cx, y - cy
    return cx + dx * cos(angle) - dy * sin(angle), cy + dx * sin(angle) + dy * cos(angle)


def geometry_bounds(capacity, rotation, chairs):
    width = table_width(capacity)
    corners = [transform_point(x, y, capacity, rotation)
               for x, y in ((0, 0), (width, 0), (width, TABLE_HEIGHT), (0, TABLE_HEIGHT))]
    xs, ys = [p[0] for p in corners], [p[1] for p in corners]
    for chair in chairs:
        x, y = transform_point(chair["x"], chair["y"], capacity, rotation)
        xs.extend((x - CHAIR_RADIUS, x + CHAIR_RADIUS))
        ys.extend((y - CHAIR_RADIUS, y + CHAIR_RADIUS))
    return min(xs), min(ys), max(xs), max(ys)


def valid_chairs(capacity, chairs):
    if len(chairs) != capacity or {chair["id"] for chair in chairs} != set(range(1, capacity + 1)):
        return False
    width = table_width(capacity)
    # A chair's entire visible circle must be outside the tabletop.
    return all((chair["x"] - min(width, max(0, chair["x"]))) ** 2
               + (chair["y"] - min(TABLE_HEIGHT, max(0, chair["y"]))) ** 2
               >= CHAIR_RADIUS ** 2 for chair in chairs)


def occupied_seats(people, tables):
    """Stable visual allocation, without changing whole-table availability."""
    remaining = people
    result = {}
    for table in sorted(tables, key=lambda item: (item.id, item.pk)):
        count = min(table.capacidad, max(0, remaining))
        result[table.pk] = count
        remaining -= count
    return result
