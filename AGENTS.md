# STL to CAD

This project turns finished 3D-printing models (STL meshes) into editable, parametric CAD models: named parameters, constrained sketches and a feature timeline, never a converted mesh. The user can then change dimensions in the CAD program and extend the part.

The work is done by skills in `.claude/skills/`:

| Program | Skill folder | Status |
|---|---|---|
| Autodesk Fusion, through its MCP server | `stl-to-cad-fusion` | Tested on one real part |
| SolidCraft, with FreeCAD as a fallback | `stl-to-cad-solidcraft` | Not tested on a real part |

Use the program the user names. If they name none, use Fusion.

## Rules

- Follow the `SKILL.md` of the chosen skill. It holds the full workflow: measure, plan, build, verify, export.
- Talk to the user in their language. Skills and code are written in English.
- Build nothing until the user approves the plan.
- Never change the original STL or the user's other CAD documents.
- Report what was not checked.
- When a new type of part has been built, update the skill: tested code, new traps, and the list of what is tested.
