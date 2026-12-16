"""Local east/north metres. No simulator or autopilot dependencies."""

from math import hypot


def plan(count=3, columns=12, rows=4, spacing=10):
    if not 1 <= count <= columns or rows < 1 or spacing <= 0:
        raise ValueError("Invalid survey dimensions")
    routes = []
    for i in range(count):
        sector = range(i * columns // count, (i + 1) * columns // count)
        routes.append(
            [
                (x * spacing, y * spacing)
                for y in range(rows)
                for x in (sector if y % 2 == 0 else sector[::-1])
            ]
        )
    return routes


def arrived(position, target, radius=2):
    return hypot(position[0] - target[0], position[1] - target[1]) <= radius
