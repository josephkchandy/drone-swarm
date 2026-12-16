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


def survey(layout="parallel"):
    """Three equal 4x4 blocks, indexed west to east in a common local frame."""
    routes = plan()
    if layout == "aligned":
        return routes
    if layout != "parallel":
        raise ValueError("Unknown layout")
    # Rotate the centre sector sweep so its first leg points north.
    routes[1] = [(40 + y, x) for x, y in routes[0]]
    # Enter the east sector from its NE corner and wind inward.
    east = []
    for lo, hi in [(0, 3), (1, 2)]:
        east.extend((x, hi) for x in range(hi, lo, -1))
        east.extend((lo, y) for y in range(hi, lo, -1))
        east.extend((x, lo) for x in range(lo, hi))
        east.extend((hi, y) for y in range(lo, hi))
    routes[2] = [(80 + 10 * x, 10 * y) for x, y in east]
    return routes
