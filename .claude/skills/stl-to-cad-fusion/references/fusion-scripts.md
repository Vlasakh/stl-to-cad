# Fusion API scripts and traps

Everything here ran on Fusion 2707.1.38 (macOS) on 2026-12-26 while rebuilding a rail riser (30 × 21 × 55 mm, 12 timeline items), unless it is marked *not tested*. For other classes, first query `fusion_mcp_read` with `queryType: "apiDocumentation"`, `apiCategory: "class"`, `searchPattern: "^HoleFeatureInput$"`.

## Traps

| Trap | What to do |
|---|---|
| API numbers are cm, cm², cm³ | Pass expressions with units; multiply by 10 / 100 / 1000 when printing mm |
| A new unsaved document is also called "Untitled" | Recognize your design by its attribute, not by its name |
| Scripted sketch lines have no constraints | Add them yourself; check `isFullyConstrained` |
| A symmetric pair already makes its joining line horizontal | Constrain and dimension one half only, or the sketch is over-constrained |
| Sketch axes differ from model axes (on the YZ plane, sketch X = −model Z) | Convert with `sketch.modelToSketchSpace(point)`; choose horizontal or vertical dimensions from the result |
| `addScribedPolygon` makes its own center point, not tied to yours | Add a coincident constraint between the two points |
| `quantityTwo` of a rectangular pattern can default to 3 | Set it to `1`; check `patternElements.count` |
| A failed script is rolled back completely | Fix it and run the whole script again; read the state first if unsure |
| Typing a number into a feature cuts its link to the parameter | Tell the user to edit Change Parameters only |
| Chamfering all edges of an end face may include edges the original leaves sharp | Compare with the plane list of the STL and skip those edges |
| A too large chamfer turns the feature unhealthy but the body stays | Always read the timeline health, not only the body |

## Start: new design, mark, parameters

```python
import adsk.core, adsk.fusion

def run(_context: str):
    app = adsk.core.Application.get()
    app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType)
    design = adsk.fusion.Design.cast(app.activeProduct); root = design.rootComponent
    assert root.bRepBodies.count == 0 and root.sketches.count == 0 and design.userParameters.count == 0
    design.designType = adsk.fusion.DesignTypes.ParametricDesignType
    design.attributes.add('stl_to_cad', 'model', 'MODEL_NAME')
    for name, expr, unit, note in [
        ('slot_n', '5', '', 'Number of slots'),
        ('slot_pitch', '10 mm', 'mm', 'Slot pitch'),
        ('length', 'slot_n * slot_pitch + 5 mm', 'mm', 'Calculated: overall length')]:
        p = design.userParameters.add(name, adsk.core.ValueInput.createByString(expr), unit, note)
        print(p.name, p.expression, p.value)   # cm for lengths
```

## Guard and report: put into every later script

```python
def get_design():
    d = adsk.fusion.Design.cast(adsk.core.Application.get().activeProduct)
    tag = d.attributes.itemByName('stl_to_cad', 'model') if d else None
    assert tag and tag.value == 'MODEL_NAME', 'WRONG DOCUMENT'
    return d

def report(design, label):
    b = design.rootComponent.bRepBodies; x = b.item(0).boundingBox
    print(label, 'bodies', b.count, [round(k * 10, 3) for k in x.minPoint.asArray()],
          [round(k * 10, 3) for k in x.maxPoint.asArray()], 'mm3', round(b.item(0).volume * 1000, 3))
    for i in range(design.timeline.count):
        t = design.timeline.item(i)
        if t.healthState != adsk.fusion.FeatureHealthStates.HealthyFeatureHealthState:
            print('  NOT HEALTHY', t.name, t.errorOrWarningMessage)
```

Shortcuts used below: `S = adsk.core.ValueInput.createByString`, `P = adsk.core.Point3D.create`, `v = lambda e: design.unitsManager.evaluateExpression(e, 'cm')`, `f = root.features`.

## Symmetric profile

Write one half as expressions, mirror the points, then constrain one half.

```python
sk = root.sketches.add(root.xYConstructionPlane); sk.name = 'Profile'
half = {'G': ('0 mm', 'base_ch'), 'H': ('0 mm', 'base_h - base_ch'), 'I': ('base_ch', 'base_h')}   # ...
xy = [(v(a), v(b)) for a, b in half.values()]
pts = xy + [(v('base_w') - x, y) for x, y in reversed(xy)]
add = sk.sketchCurves.sketchLines.addByTwoPoints
lines = [add(P(*pts[0], 0), P(*pts[1], 0))]
for p in pts[2:]: lines.append(add(lines[-1].endSketchPoint, P(*p, 0)))     # reuse end points: they stay joined
lines.append(add(lines[-1].endSketchPoint, lines[0].startSketchPoint))
sp = [l.startSketchPoint for l in lines]
left = {k: sp[i] for i, k in enumerate(half)}; right = {k: sp[-1 - i] for i, k in enumerate(half)}

c = sk.geometricConstraints; o = sk.originPoint
mid = add(P(v('base_w') / 2, 0, 0), P(v('base_w') / 2, v('base_h'), 0)); mid.isConstruction = True
c.addVertical(mid); c.addHorizontalPoints(o, mid.startSketchPoint); c.addCoincident(mid.endSketchPoint, lines[len(half) - 1])
for k in half: c.addSymmetry(left[k], right[k], mid)

H = adsk.fusion.DimensionOrientations.HorizontalDimensionOrientation
V = adsk.fusion.DimensionOrientations.VerticalDimensionOrientation
def dim(a, b, ori, expr):
    p, q = a.geometry, b.geometry
    sk.sketchDimensions.addDistanceDimension(a, b, ori, P((p.x + q.x) / 2 - .3, (p.y + q.y) / 2 - .3, 0)).parameter.expression = expr
dim(o, mid.startSketchPoint, H, 'base_w / 2'); dim(left['G'], right['G'], H, 'base_w')
```

Compare `sk.profiles.item(0).areaProperties().area * 100` with the area of the STL section: it catches a wrong profile before any 3D step.

## Features

```python
# extrude a new body
ex = f.extrudeFeatures.addSimple(sk.profiles.item(0), S('length'), adsk.fusion.FeatureOperations.NewBodyFeatureOperation)
ex.name = 'Main body'; body = ex.bodies.item(0); body.name = 'Part'

# chamfer: collect edges by geometry from ex.startFaces / ex.endFaces, check the count, then
ci = f.chamferFeatures.createInput2()
ci.chamferEdgeSets.addEqualDistanceChamferEdgeSet(edges, S('end_ch'), False)
f.chamferFeatures.add(ci).name = 'End chamfers'

# cut: through all, or DistanceExtentDefinition.create(S('nut_t'))
ei = f.extrudeFeatures.createInput(sk.profiles.item(0), adsk.fusion.FeatureOperations.CutFeatureOperation)
ei.setOneSideExtent(adsk.fusion.ThroughAllExtentDefinition.create(), adsk.fusion.ExtentDirections.PositiveExtentDirection)
ei.participantBodies = [body]
cut = f.extrudeFeatures.add(ei); cut.name = 'Slot cut'

# pattern along an axis
col = adsk.core.ObjectCollection.create(); col.add(cut)
pi = f.rectangularPatternFeatures.createInput(col, root.zConstructionAxis, S('slot_n'), S('slot_pitch'), adsk.fusion.PatternDistanceType.SpacingPatternDistanceType)
pi.quantityTwo = S('1')
f.rectangularPatternFeatures.add(pi).name = 'Slot pattern'

# counterbored hole, drilled from an offset plane back into the body (against the plane normal)
pli = root.constructionPlanes.createInput(); pli.setByOffset(root.yZConstructionPlane, S('base_w'))
pl = root.constructionPlanes.add(pli); pl.name = 'Bolt head side'
# ... sketch 'Bolt position' on pl with one fully dimensioned point c1 ...
hi = f.holeFeatures.createCounterboreInput(S('bolt_d'), S('head_d'), S('head_t'))
hi.setPositionBySketchPoint(c1); hi.setAllExtent(adsk.fusion.ExtentDirections.PositiveExtentDirection)
f.holeFeatures.add(hi).name = 'Bolt hole'

# hexagonal nut pocket; c2 is a dimensioned sketch point
hexa = sk.sketchCurves.sketchLines.addScribedPolygon(c2, 6, 0, v('nut_af') / 2 / math.cos(math.pi / 6), True)
sk.geometricConstraints.addCoincident(sk.sketchPoints.item(sk.sketchPoints.count - 1), c2)
sk.geometricConstraints.addHorizontal(flat_a)          # flat_a, flat_b: two opposite parallel sides
sk.sketchDimensions.addOffsetDimension(flat_a, flat_b, P(x, y, 0)).parameter.expression = 'nut_af'
```

*Not tested here*: revolve, sweep, loft, shell, mirror, circular pattern, threads, parts with several bodies. A simple hole and a fillet worked in an earlier check on a cube.

## Parameter test

Change `userParameters.itemByName(n).expression` in a loop, record volume, size, body count and unhealthy items, restore the old expression, and compare the last state with the first. For a parameter that only stretches or repeats the part, the volume must grow linearly: three values are enough to prove it.

## Export

```python
em = design.exportManager
o = em.createSTLExportOptions(body, base + '.stl'); o.meshRefinement = adsk.fusion.MeshRefinementSettings.MeshRefinementHigh
o.isBinaryFormat = True; o.unitType = adsk.fusion.DistanceUnits.MillimeterDistanceUnits
em.execute(o); em.execute(em.createSTEPExportOptions(base + '.step')); em.execute(em.createFusionArchiveExportOptions(base + '.f3d'))
```

Before that, check that none of the files exists. Hide the sketches (`sketch.isLightBulbOn = False`) and call `app.activeViewport.fit()` before a screenshot. Reopening the exported STEP and F3D in Fusion was *not tested*.
