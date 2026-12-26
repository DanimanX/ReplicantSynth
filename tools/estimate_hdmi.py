"""Quasi-static odd-mode estimate for isolated straight HDMI pairs (NumPy/SciPy).

Dimensions in um. Half-section symmetry plane and In1 are grounded. Outer
boundaries use zero normal flux. The solder mask covers the etched copper.
No etch taper, other pairs, vias, discontinuities, dispersion or losses.
"""
import math
import numpy as np
from scipy.sparse import coo_matrix, diags
from scipy.sparse.linalg import spsolve


def mesh(points, step):
    return np.concatenate([np.linspace(a, b, math.ceil((b-a)/step), endpoint=False)
                           for a, b in zip(points, points[1:])] + [[points[-1]]])


def impedance(width, pitch, inner=False, step=4):
    left = (pitch - width) / 2
    right = left + width
    h, t = (100, 15.2) if inner else (99.4, 35)
    x = np.r_[mesh([0, left, right, 400], step), np.geomspace(410, 2000, 45)]
    y = np.r_[mesh([0, h, h+t, h+t+10, 350], step), np.geomspace(360, 2000, 45)]
    X, Y = np.meshgrid(x, y)
    trace = (X >= left) & (X <= right) & (Y >= h) & (Y <= h+t)
    free = ((X > 0) & (Y > 0) & ~trace).ravel()
    # Each rectangular cell contributes two half edges in each direction.
    dx, dy = np.meshgrid(np.diff(x), np.diff(y))
    xm, ym = X[:-1, :-1]+dx/2, Y[:-1, :-1]+dy/2
    if inner:
        er = np.where(ym < h, 4.6, 4.05)
    else:
        er = np.where(ym < h, 4.05, np.where(ym < h+t+10, 3.8, 1.0))
    nodes = np.arange(X.size).reshape(X.shape)[:-1, :-1].ravel()
    a = np.concatenate([nodes, nodes+x.size, nodes, nodes+1])
    b = a + np.repeat([1, x.size], 2*nodes.size)

    def capacitance(material):
        u = (material*dy/(2*dx)).ravel()
        v = (material*dx/(2*dy)).ravel()
        w = np.concatenate([u, u, v, v])
        adj = coo_matrix((w, (a, b)), shape=(X.size, X.size)).tocsr()
        adj = adj + adj.T
        lap = diags(np.asarray(adj.sum(axis=1)).ravel()) - adj
        voltage = trace.astype(float).ravel()
        voltage[free] = spsolve(lap[free][:, free], -(lap @ voltage)[free])
        return 8.8541878128e-12 * np.sum(w * (voltage[a]-voltage[b])**2)

    return 2 / (299792458 * math.sqrt(capacitance(er)*capacitance(1)))


if __name__ == '__main__':
    for pitch in (400/math.sqrt(2), 300, 320, 400):
        print(f'F.Cu pitch {pitch:.1f} um, Zdiff {impedance(105, pitch):.2f} ohm')
    print(f'In2.Cu example at 400 um pitch, Zdiff {impedance(105, 400, True):.2f} ohm')
