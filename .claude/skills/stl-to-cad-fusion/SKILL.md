---
name: stl-to-cad-fusion
description: Rebuild a 3D-printing STL mesh as an editable parametric model in Autodesk Fusion (named parameters, constrained sketches, timeline features) through the official Fusion MCP server. Use when the user gives an STL and wants it turned into CAD, made parametric or editable, or rebuilt in Fusion or Fusion 360. For SolidCraft or FreeCAD use the stl-to-cad skill instead.
---

# STL to a parametric Fusion model

You rebuild a finished STL as a Fusion design made of sketches and features. The user must be able to change named dimensions in **Modify → Change Parameters** and have the rest of the model follow.

Files next to this one:

- `scripts/analyze_stl.py`: measures an STL (planes, cylinders, sections, pictures).
- `scripts/compare_stl.py`: compares the rebuilt STL with the original.
- `references/fusion-scripts.md`: Fusion API code that has been run, and known traps. **Read it before the first build script.**

## Hard rules

1. Talk to the user in the user's language: questions, plan and reports. Do not translate CAD and 3D-modeling terms: whatever the user's language, write them in English (chamfer, fillet, sketch, extrude, cut, hole, pattern, shell, loft, revolve, body, constraint, timeline, feature tree, mesh and the like). The same applies to menu, command and field names in the CAD program.
2. Build nothing until the user has approved the plan.
3. Every dimension is measured from the mesh, given by the user, or marked as an assumption.
4. Never import or convert the mesh into the model. Build real sketches and features.
5. Work only in a new design that you created in this task. Never open, change or close the user's other designs. Every script starts with the guard from Step 1.
6. Do not save the Fusion document unless the user asks. Never change the original STL.
7. A "success" answer proves nothing. Read the result back after every step.
8. If a check failed or was not run, say so plainly.

## Step 1. Set up and check the state

1. **Ask only for what is missing**, in one message: the STL path; what the part is and how it works; which dimensions the user wants to change later; planned additions and limits (screws, clearances, accuracy). Assume millimeters, FDM printing and a tolerance of 0.1 mm, and say so.
2. **Check the Fusion tools.** They are named `mcp__fusion__fusion_mcp_read`, `..._execute` and `..._update`; load them with ToolSearch if they are deferred. If they are missing or do not answer, guide the user one step at a time:
   - Fusion is running, and Preferences → General → API → Fusion MCP Server is ticked.
   - The server is added for the folder where Claude Code was started: `claude mcp add --transport http fusion http://127.0.0.1:27182/mcp`. This setting belongs to that one folder. Check it with `claude mcp list`.
   - Claude Code was restarted afterwards. The desktop app must be quit completely; then the user returns to the same session.
3. **Look at the state**: list the open documents (`queryType: "document"`, `operation: "open"`) and read `activeCommand`. If a command dialog is open, ask the user to finish or cancel it.
4. **Prepare Python** for the measuring scripts. They need `numpy scipy trimesh networkx shapely rtree matplotlib`. If they are missing, make a virtual environment outside the project, for example `~/.cache/stl-to-cad-venv`, and tell the user.

## Step 2. Measure the STL

```
python analyze_stl.py part.stl --png OUT_DIR
python analyze_stl.py part.stl --section z=5 --section x=0
```

1. Look at the picture, then read the planes and cylinders. The last line of the cylinder list shows how much surface is still unexplained. If it is more than a few percent, take sections there: it is a cone, a sphere, a free-form surface, or text.
2. Take a section through every level where the shape changes.
3. Recover the design intent: which profile was extruded, what is a cut, hole, pattern, fillet or chamfer, what is symmetric, which sizes are equal on purpose.
4. Suggest a round value only where it stays within the tolerance. Do not round standard profiles (rails, threads, bearings, nuts): name the standard and keep the measured value.
5. If an STL is not closed or has several bodies, tell the user before planning.
6. Stop and say so if the part is mainly organic (sculpted) shapes. This method does not suit them.

## Step 3. Plan and approval

Show the user:

- **Parameters**: name, value, what it changes. The user's own dimensions come first. Mark the few that are meant to be changed and those that should stay as they are.
- **Dependencies**: what follows from what, and what stays fixed.
- **Build order**: each timeline step in one line.
- **Differences, assumptions and risks**, or "none".

End with a question whether the user approves, then stop and wait.

## Step 4. Build in Fusion

1. Create a new empty design, mark it with an attribute, and check that mark at the start of every script (guard in the reference file). If the guard fails, the user has switched to another document: ask them to switch back.
2. Keep the **coordinates of the STL**: same origin, same axes. Then the comparison needs no alignment.
3. Create all user parameters first, with units and a comment. Pass every dimension as an expression (`"rail_w / 2"`), never as a bare number.
4. One script per timeline step or two. Name each sketch, feature and body in the script that creates it. Do not catch exceptions: the server returns their text.
5. Sketches: draw close to the final size, add geometric constraints, then dimensions linked to parameters. Go on only when `isFullyConstrained` is true.
6. Order: main shape, cuts, holes, patterns, then chamfers and fillets last.
7. Find faces and edges by geometry (position, direction, length), not by index, and check how many were found before using them.
8. After each step print the bounding box, the volume and the timeline health, and compare them with the expected value. Take a screenshot after the main steps.
9. If a step fails, undo it (`fusion_mcp_update`, `undo`) or delete the broken feature. Leave no failed or suppressed items in the timeline.

## Step 5. Verify

Do all of these and fix what you find:

1. **State**: one solid body per part, every sketch fully constrained, every timeline item healthy.
2. **Against the STL**: export an STL with high refinement and run

   ```
   python compare_stl.py original.stl rebuilt.stl --tol 0.1
   ```

   It compares size, position, volume, area, body count and closedness, and measures distances in both directions. Explain every place above the tolerance or fix it.
3. **Parameters**: set each parameter meant to be changed to a smaller and a larger value. Each time check the health, the body count and that the size or volume changed as calculated. Restore the values, then check that the volume is exactly the first one again.
4. **Picture**: compare a screenshot with the picture of the original.

If you may start a separate agent, let it repeat check 2 with its own script and without your numbers.

## Step 6. Export

Export next to the original under a new name, never over it: `NAME-fusion.stl` for printing, `NAME-fusion.step` for other CAD programs, `NAME-fusion.f3d` with the full timeline. Check that every file exists and is not empty. Say that the Fusion document itself is **not saved**; the user can save it with Cmd/Ctrl+S.

## Step 7. Hand over

Show the user:

1. A table: dimension, original, rebuilt, difference; also volume and the largest deviation.
2. Which parameters were tested and over which range, including values that break the model.
3. How to change a dimension: **Modify → Change Parameters**, edit the *Expression* column, Enter. Warn that typing a number straight into a feature or sketch dimension cuts its link to the parameter.
4. Where the files are, and what was not checked.

Ask the user to change one parameter by hand and tell you what they see. Read the model back afterwards: health, size and volume. Then offer to restore the original value.

## Step 8. Revisions

1. A new wish is a change; a wrong result is a defect. For a defect, reproduce it first and ask for the parameter value or a screenshot if needed.
2. Fix the cause in the timeline, not only the visible result, and repeat Step 5.
3. After two failed attempts at the same feature, stop and offer a simpler way to build it.

## What has been tested

Run once on a real part on 2026-12-26 (Fusion 2707.1.38, macOS): a prismatic rail riser with slots, counterbored holes and nut pockets. Steps 1 to 6 worked; the largest deviation from the STL was 0.018 mm.

**Not tested:** the setup guidance for a missing Fusion connection, Windows, parts with several bodies, revolved, shelled, lofted or free-form shapes, threads, a repeat of the comparison by a separate agent, and Step 8. Tell the user when their part needs one of these.
