from heapq import heappop, heappush
from itertools import count
from math import asin, cos, radians, sin, sqrt

from .geo import RADIUS, metres_between

DEPTH = 13
MARGIN = 0.01


def on_sphere(lat, lon):
    lat, lon = radians(lat), radians(lon)
    return cos(lat) * cos(lon), cos(lat) * sin(lon), sin(lat)


class Tree:
    def __init__(self):
        self.root = {}
        self.places = {}

    @staticmethod
    def cell(lat, lon):
        most = (1 << DEPTH) - 1
        return tuple(min(int((value + 1) / 2 * (most + 1)), most) for value in on_sphere(lat, lon))

    def put(self, key, lat, lon):
        self.drop(key)
        cell = self.cell(lat, lon)
        node = self.root
        for level in range(1, DEPTH + 1):
            node = node.setdefault(tuple(value >> (DEPTH - level) for value in cell), {})
        node[key] = lat, lon
        self.places[key] = cell

    def drop(self, key):
        cell = self.places.pop(key, None)
        if cell is None:
            return
        steps, node = [], self.root
        for level in range(1, DEPTH + 1):
            step = tuple(value >> (DEPTH - level) for value in cell)
            steps.append((node, step))
            node = node[step]
        del node[key]
        for parent, step in reversed(steps):
            if parent[step]:
                break
            del parent[step]

    def from_point(self, lat, lon):
        point, order = on_sphere(lat, lon), count()
        waiting = [(0, next(order), 0, None, self.root)]
        while waiting:
            metres, _, level, key, node = heappop(waiting)
            if key is not None:
                yield metres, key
            elif level == DEPTH:
                for key, (stop_lat, stop_lon) in node.items():
                    heappush(waiting, (metres_between(lat, lon, stop_lat, stop_lon), next(order), 0, key, None))
            else:
                size = 2 / (1 << (level + 1))
                for cell, child in node.items():
                    heappush(waiting, (self.at_least(point, cell, size), next(order), level + 1, None, child))

    @staticmethod
    def at_least(point, cell, size):
        square = 0
        for value, step in zip(point, cell):
            low = step * size - 1
            gap = low - value if value < low else value - low - size
            if gap > 0:
                square += gap * gap
        return 2 * RADIUS * asin(min(sqrt(square) / 2, 1)) - MARGIN
