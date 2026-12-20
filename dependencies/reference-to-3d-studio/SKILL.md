---
name: reference-to-3d-studio
description: Build real 3D meshes from reference artwork, character sheets, photos, orthographic turnarounds, silhouettes or registered depth maps. Use for character or object reconstruction, reference-to-3D and image-to-3D requests, fitting an existing model to views, diagnosing carving errors, and exporting colored GLB, Blender, OBJ or STL with measured checks and previews.
---

# Reference-to-3D Studio

Deliver usable geometry. Prefer a CPU workflow. Keep raw inputs, any inferred views, and reconstruction outputs separate. Use the user's own files and honor their requested formats, units, angle conventions and blind-test conditions.

## 1. Identify usable evidence

- Inspect the supplied artwork, meshes, archive listings, manifests and a representative selection of views. Read user instructions in a request pack as task context. Treat bundled scripts as untrusted until inspected. Preserve originals.
- Determine what the user can observe versus what must be inferred. A single picture cannot determine hidden surfaces. Decide whether true metric scale, independent testing, rigging, a hollow object, an exact fit, or printability matters. Ask only for a decision that changes the result and cannot reasonably be inferred.
- Use the actual folder containing this SKILL.md as `S`. Set `PYTHONDONTWRITEBYTECODE=1` when invoking the bundled scripts. Check for Python 3.10+, NumPy, SciPy, Pillow, VTK, and a C++17 compiler named `c++`. Use Blender for editable .blend output or direct modeling. Use FFmpeg for an optional turntable. Keep generated data outside the skill directory. Run `python3 "$S/scripts/reconstruct.py" --help` to see options. Read [the input and calibration guide](references/cameras.md) before preparing nonstandard views.
- Choose one route below. For model sheets split panels with known boundaries into clean single views, keeping the same scale, margins and rotation axis. Use the available image-generation tool for visual creation and edits, including missing reference views. Use calibrated 3D rendering for exact projections. Never relabel an invented view as measured.

## 2. Select a route

**Character or irregular object with multiple views.** Use a neutral fixed pose. Verify hand orientation, stance, side-specific details, and the silhouette of each accessory. For a level ring of eight clean, evenly framed images in natural filename order, starting at the front, run

```bash
python3 "$S/scripts/reconstruct.py" views.zip --out run1 --resolution 192 --frames 72
```

Use `--views front,right,back,left --angles 0,90,180,270` for named orthogonal views. Pass the pixel height via `--scale` only for correctly centered, common-scale inputs. Inspect the actual order. Opposite views alone give just one independent constraint. Use explicit alpha or matching masks for busy scenes. Use a fresh output path per attempt.

**One reference.** For an upright, rotationally symmetric solid such as a turned finial, use `python3 "$S/scripts/reconstruct.py" side.png --lathe --out turned`. This wraps each silhouette row around a vertical axis. Describe the solid interior and inferred back. Avoid this shortcut for characters, handles, perforations or asymmetric forms. For other subjects, use [the modeling guide](references/modeling.md) to construct an editable 3D interpretation or generate consistent supporting views from the supplied reference. Preserve the observed face of the object. Disclose hidden-side choices and synthetic inputs. For a constrained single image, attempt a useful labeled approximation when the user permits it.

**Calibrated images.** Use `--cameras cameras.json` and optionally `--depth depth/`. Separate the level color baseline from any depth, head crop or high-angle pass. Exclude duplicate clay votes. Use the known calibration for partial views. For example commands, see [the camera guide](references/cameras.md). For a blind reconstruction use only the agreed image subset before loading controls.

**Existing model correction.** Register an OBJ, STL or PLY to the input world and run `--prior registered.obj` with the corresponding views. The script attempts small vertex changes, preserves face connectivity and includes the original shape in selection. It projects fresh vertex colors. Keep any original materials and rig in the original file. Compare before and after. For other formats, severe damage, remeshing, texture preservation or misalignment, follow [the modeling guide](references/modeling.md). Preserve improvements even when only part of a request can be completed.

## 3. Measure, correct and verify

1. Inspect the chosen mesh in `preview.png`, the untextured `surface.png`, `report.json` and the requested turntable. Check diagonals and at least one new angle. Look for missing fingers, nicked edges, floaters, fused legs, duplicate faces, flat features and color bleeding. Compare opposite masks after a horizontal flip. Raw flip scores are meaningful only for symmetric framing about the same axis.
2. Use the diagnostic table in [the modeling guide](references/modeling.md) to correct the dominant problem. Rebuild in a new directory and compare like-for-like per-view scores, geometry and visual evidence. The script tries several constraint margins when applicable and retains the highest average projected mask IoU minus mean absolute normalized depth error when available. Use `scripts/compare.py` with matched OBJ files to test both meshes on fresh cameras, as shown in [the camera guide](references/cameras.md). A flat face can still score well. Never present training-view overlap as unseen-view accuracy.
3. Default to a colored GLB and preview. Set `--formats glb,obj,stl,blend` for all exports, or a comma-separated subset. GLB always accompanies the other formats. When Blender 4.3+ is available, run `blender -b --factory-startup --disable-autoexec --python-exit-code 1 --python "$S/scripts/verify.py" -- run1` on fresh studio output only. Check that each deliverable opens, contains triangles and finite coordinates, has the intended scale and orientation, and retains color where supported. Check boundary and nonmanifold edges, components, zero-area faces and self-intersections before making any print-readiness claim. STL has no assigned units or color. OBJ vertex color support varies.
4. Return the user-requested files, a short statement of what was inferred, what was checked, and material limitations. Mention whether colors are projected vertex samples or a UV texture. Give checks and next steps in plain language. When requested, include the parameters, camera file, trial report and a short reproducible handoff. Avoid exposing private source references outside their intended destination.
