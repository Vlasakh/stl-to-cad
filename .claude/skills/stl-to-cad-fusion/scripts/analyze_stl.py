#!/usr/bin/env python3
"""Measure an STL: size, planes, cylinders, cross-sections, pictures. Never writes to the input.

usage: analyze_stl.py part.stl [--section z=5 --section x=0 ...] [--png DIR] [--min-area MM2]
All numbers are in STL units (normally mm), in the STL's own coordinates.
"""
import argparse, os
import numpy as np, trimesh

ap = argparse.ArgumentParser()
ap.add_argument("stl"); ap.add_argument("--section", action="append", default=[])
ap.add_argument("--png"); ap.add_argument("--min-area", type=float, default=1.0)
a = ap.parse_args()
m = trimesh.load_mesh(a.stl)
np.set_printoptions(precision=3, suppress=True)
f3 = lambda v: "(" + ", ".join(f"{x + 0.0:.3f}" for x in np.round(v, 3)) + ")"

print("== MESH")
print("triangles", len(m.faces), "| closed", m.is_watertight, "| winding ok", m.is_winding_consistent,
      "| bodies", m.body_count, "| holes (genus)", (2 * m.body_count - m.euler_number) // 2)
print("min", f3(m.bounds[0]), "max", f3(m.bounds[1]), "size", f3(m.extents))
print(f"volume {m.volume:.2f} | area {m.area:.2f} | centroid {f3(m.center_mass)}")
for i, n in enumerate("XYZ"):  # mirror symmetry about the bbox middle, by sampled distance
    c = m.bounds.mean(axis=0); p = m.triangles_center.copy(); p[:, i] = 2 * c[i] - p[:, i]
    d = trimesh.proximity.closest_point(m, p[:: max(1, len(p) // 1500)])[1].max()
    print(f"mirror {n}={c[i]:.3f}: max mismatch {d:.3f}", "-> symmetric" if d < 0.05 else "")

def circle(p):
    A = np.c_[2 * p, np.ones(len(p))]; s = np.linalg.lstsq(A, (p ** 2).sum(1), rcond=None)[0]
    r = np.sqrt(s[2] + s[0] ** 2 + s[1] ** 2)
    return s[:2], r, np.abs(np.hypot(*(p - s[:2]).T) - r).max()

# smooth strips narrower than this are treated as pieces of a curved surface
ang = m.face_adjacency_angles
smooth = m.face_adjacency[(ang < np.radians(31)) & (ang > 1e-3)]
flat = m.face_adjacency[ang <= 1e-3]
group = np.arange(len(m.faces))
for k, g in enumerate(trimesh.graph.connected_components(flat, nodes=np.arange(len(m.faces)))): group[g] = k
N = group.max() + 1
area = np.bincount(group, m.area_faces, N)
nrm = np.stack([np.bincount(group, m.face_normals[:, i] * m.area_faces, N) for i in range(3)], 1)
nrm /= np.linalg.norm(nrm, axis=1)[:, None]
links = np.unique(np.sort(group[smooth], axis=1), axis=0)
deg = np.bincount(links.ravel(), minlength=N)

print("\n== PLANES (normal, offset along normal, coplanar pieces, total area, bbox of all pieces)")
verts = lambda gs: m.vertices[np.unique(m.faces[np.isin(group, gs)])]
rows = []
for g in range(N):
    if area[g] >= a.min_area:
        v = verts([g]); rows.append((tuple(np.round(nrm[g], 3) + 0.0), v.mean(0) @ nrm[g], area[g], v.min(0), v.max(0), g))
planes = {r[-1] for r in rows if deg[r[-1]] < 2 or area[r[-1]] > 25}
merged = {}
for r in rows:
    if r[-1] in planes: merged.setdefault((r[0], round(r[1], 2) + 0.0), []).append(r)
for (n, d), rs in sorted(merged.items()):
    lo, hi = np.min([r[3] for r in rs], 0), np.max([r[4] for r in rs], 0)
    print(f"n{f3(n)} d={d:8.2f} pieces={len(rs)} A={sum(r[2] for r in rs):8.2f}  {f3(lo)}..{f3(hi)}")

print("\n== CYLINDERS / FILLETS (axis, point on axis, radius, arc, length, fit error)")
keep = [l for l in links if l[0] not in planes and l[1] not in planes]
rest = 0.0
curved = [g for g in range(N) if g not in planes]
for g in trimesh.graph.connected_components(np.array(keep).reshape(-1, 2), nodes=np.array(curved)):
    w = area[g].sum()
    if len(g) < 2: rest += w; continue
    g = np.asarray(g); ax = np.linalg.svd(nrm[g] * np.sqrt(area[g])[:, None])[2][2]  # area weight: slivers have bad normals
    if np.abs(ax).max() > 0.9998: ax = np.eye(3)[np.abs(ax).argmax()]
    if area[g][np.abs(nrm[g] @ ax) > 0.02].sum() > 0.02 * w: rest += w; continue
    ax = ax * np.sign(ax[np.abs(ax).argmax()]); b = trimesh.geometry.plane_transform([0, 0, 0], ax)[:3, :3]
    p = verts(g) @ b.T
    if len(p) < 5: rest += w; continue
    c, r, e = circle(p[:, :2])
    if e > 0.05: rest += w; print(f"  curved, not one cylinder: axis{f3(ax)} area {w:.2f} bbox {f3(verts(g).min(0))}..{f3(verts(g).max(0))}"); continue
    q = np.sort(np.degrees(np.arctan2(*(p[:, :2] - c).T[::-1]))); gap = np.diff(np.r_[q, q[0] + 360]).max()
    fs = np.isin(group, g); radial = (m.triangles_center[fs] - b.T @ np.r_[c, 0]) @ b[:2].T @ b[:2]
    inner = ((radial * m.face_normals[fs]).sum(1) * m.area_faces[fs]).sum() < 0
    print(f"axis{f3(ax)} at {f3(b.T @ np.r_[c, 0])} R={r:7.3f} arc={360 - gap if gap > 40 else 360:5.0f} "
          f"along={p[:, 2].min():.3f}..{p[:, 2].max():.3f} {'concave' if inner else 'convex '} err={e:.3f}")
print(f"area not explained by planes or cylinders: {rest:.2f} of {m.area:.2f}")

for s in a.section:
    ax, val = s.split("="); i = "xyz".index(ax.lower()); o = np.zeros(3); o[i] = float(val); n = np.eye(3)[i]
    sec = m.section(plane_origin=o, plane_normal=n); keepax = [k for k in range(3) if k != i]
    print(f"\n== SECTION {s}  (columns: {'XYZ'[keepax[0]]}, {'XYZ'[keepax[1]]})")
    if sec is None: print("empty"); continue
    for loop in sec.discrete:
        p = loop[:-1, keepax]  # closed loop: the last point repeats the first
        for _ in range(3):  # drop repeated and collinear points, also across the start
            u, v = p - np.roll(p, 1, 0), np.roll(p, -1, 0) - p
            lu, lv = np.linalg.norm(u, axis=1), np.linalg.norm(v, axis=1)
            keep_p = (lu > 1e-4) & (np.abs(u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0]) > 2e-3 * lu * lv)
            if keep_p.all() or keep_p.sum() < 3: break
            p = p[keep_p]
        sa = 0.5 * np.sum(p[:, 0] * np.roll(p[:, 1], -1) - p[:, 1] * np.roll(p[:, 0], -1))
        print(f"loop: {len(p)} corners, area {abs(sa):.3f}, bbox {np.round(p.min(0), 3)}..{np.round(p.max(0), 3)}")
        c, r, e = circle(p) if len(p) > 7 else (0, 0, 9)
        if e < 0.03: print(f"  circle center {np.round(c, 3)} R {r:.3f}")
        else: print("  " + " ".join(f"({x:.3f},{y:.3f})" for x, y in p[:120]))

if a.png:
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection
    os.makedirs(a.png, exist_ok=True); fig = plt.figure(figsize=(18, 11))
    sh = 0.35 + 0.65 * np.abs(m.face_normals @ np.array([0.4, 0.55, 0.73]))
    for k, (t, el, az) in enumerate([("+X", 0, 0), ("+Y", 0, 90), ("+Z", 90, -90), ("iso", 25, 35), ("iso back", 25, 215), ("iso below", -30, 125)]):
        x = fig.add_subplot(2, 3, k + 1, projection="3d", proj_type="ortho"); x.set_title(t)
        x.add_collection3d(Poly3DCollection(m.triangles, facecolors=np.c_[sh * .6, sh * .75, sh, np.ones_like(sh)]))
        x.set(xlim=m.bounds[:, 0], ylim=m.bounds[:, 1], zlim=m.bounds[:, 2], xlabel="X", ylabel="Y", zlabel="Z")
        x.set_box_aspect(np.array(m.extents)); x.view_init(el, az)
    fig.tight_layout(); out = os.path.join(a.png, "views.png"); fig.savefig(out, dpi=80); print("\npicture:", out)
