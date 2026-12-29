"""Just enough of Earth Engine, on numpy arrays, to run key_image on known pixels."""
import numpy as np


def _raw(x):
    return x.a if isinstance(x, Image) else x


class Image:
    assets = {}

    def __init__(self, x):
        found = self.assets[x] if isinstance(x, str) else x
        self.bands = found if isinstance(found, dict) else None
        self.a = None if self.bands else (found.a if isinstance(found, Image) else np.asarray(found))

    def _new(self, a):
        return Image(np.asarray(a))

    def select(self, name):
        if self.bands is None:
            return self
        return self._new(self.bands[name])      # a missing band raises KeyError

    def unmask(self, v): return self._new(np.where(np.isnan(self.a.astype(float)), v, self.a))
    def add(self, o): return self._new(self.a + _raw(o))
    def subtract(self, o): return self._new(self.a - _raw(o))
    def multiply(self, o): return self._new(self.a * _raw(o))
    def divide(self, o): return self._new(self.a / _raw(o))
    def floor(self): return self._new(np.floor(self.a))
    def eq(self, o): return self._new(self.a == _raw(o))
    def gt(self, o): return self._new(self.a > _raw(o))
    def gte(self, o): return self._new(self.a >= _raw(o))
    def lte(self, o): return self._new(self.a <= _raw(o))
    def And(self, o): return self._new((self.a != 0) & (_raw(o) != 0))
    def where(self, test, v): return self._new(np.where(_raw(test) != 0, _raw(v), self.a))
    def toInt(self): return self._new(np.asarray(self.a).astype(int))
    def rename(self, _): return self
    def projection(self): return "grid"

    def remap(self, old, new, default):
        out = np.full(np.shape(self.a), default)
        for o, n in zip(old, new):
            out = np.where(self.a == o, n, out)
        return self._new(out)

    def updateMask(self, m):
        return self._new(np.where(_raw(m) != 0, self.a, 0))   # key 0 = masked
