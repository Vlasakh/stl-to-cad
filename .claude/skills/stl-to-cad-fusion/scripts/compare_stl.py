#!/usr/bin/env python3
"""Compare a rebuilt STL with the original. Both must use the same units and coordinates.

usage: compare_stl.py original.stl rebuilt.stl [--tol 0.1] [--samples 20000]
Exit code 0: closed, same number of bodies, and every measured deviation is within --tol.
"""
import argparse, sys
import numpy as np, trimesh

ap = argparse.ArgumentParser()
ap.add_argument("original"); ap.add_argument("rebuilt")
ap.add_argument("--tol", type=float, default=0.1); ap.add_argument("--samples", type=int, default=20000)
a = ap.parse_args()
A, B = trimesh.load_mesh(a.original), trimesh.load_mesh(a.rebuilt)
row = lambda n, x, y: print(f"{n:<14}{x:>14.3f}{y:>14.3f}{y - x + 0.0:>+12.3f}" + (f"{(y - x) / x * 100:>+10.3f}%" if n[:3] != "min" else ""))
print(f"{'':<14}{'original':>14}{'rebuilt':>14}{'diff':>12}{'diff %':>11}")
for i, n in enumerate("XYZ"): row("size " + n, A.extents[i], B.extents[i])
for i, n in enumerate("XYZ"): row("min " + n, A.bounds[0][i], B.bounds[0][i])
row("volume", A.volume, B.volume); row("area", A.area, B.area)
row("bodies", A.body_count, B.body_count)
print("closed: original", A.is_watertight, "| rebuilt", B.is_watertight)

ok = B.is_watertight and A.body_count == B.body_count
for name, src, dst in (("original -> rebuilt", A, B), ("rebuilt -> original", B, A)):
    pts = np.vstack([trimesh.sample.sample_surface(src, a.samples, seed=1)[0], src.vertices])
    q, d, _ = trimesh.proximity.closest_point(dst, pts)
    print(f"\n{name}: max {d.max():.4f} | 99% {np.percentile(d, 99):.4f} | mean {d.mean():.4f} | over {a.tol}: {(d > a.tol).mean():.2%}")
    ok &= d.max() <= a.tol
    left = np.argsort(-d); shown = 0   # worst places, at least 3 mm apart
    while len(left) and shown < 5 and d[left[0]] > a.tol / 2:
        k = left[0]; print(f"   {d[k]:.4f} at {np.round(pts[k], 2)} nearest {np.round(q[k], 2)}")
        left = left[np.linalg.norm(pts[left] - pts[k], axis=1) > 3]; shown += 1
print("\nRESULT:", "PASS" if ok else "FAIL", f"(tolerance {a.tol})")
sys.exit(0 if ok else 1)
