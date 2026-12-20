# Modeling, repair and evaluation

## Choosing the construction method

For an irregular object seen once, first identify which surfaces have direct evidence. Record observable height ratios, centerlines, openings, contact points, repeated parts and overlap order. Establish a foreground mask or trace landmarks. A camera with perspective, a bent pose or an arrangement of parts on a sheet cannot be fed directly into the orthographic solver. Use the following approaches as appropriate.

- **Editable object.** Build in Blender from measured cross sections, bevels, swept curves, mirrored parts and real holes. For example, fit chair legs and rails to the front view, place front and back legs along the inferred depth, then add the seat and leave clearance under it. When views clearly show sharp rectilinear boundaries, compare fitted planes or boxes against a smoothed voxel mesh. Evaluate the corners, color boundaries and negative space. Keep important parts separate and name them. For a bottle or bowl that must be hollow, revolve the full wall profile including lip, inside and bottom. The bundled solid lathe cannot recover a cavity.
- **Character.** Block out distinct volumes around a common skeleton. Match shoulders, elbows, wrists, pelvis, knees and ankles, then fit hair, facial profile, fingers, shoes and accessories. Maintain the actual asymmetry and pose of the source. Test in orthographic front, side, back, three-quarter and overhead projections. Keep the source landmarks in place when shaping the inferred sides. Avoid relying on painted details to supply required shape. Preserve an editable version before joining surfaces.
- **Supplementary art.** When allowed, use the original design as the reference for each generated view. Give the generator the same identity, outfit, colors, expression, arm angle, stance, scale, centered turn axis, full framing and plain shadowless background every time. Specify the visible side and turn angle. Inspect feature placement and replace mismatched views. Keep inferred angles in their own folder. Disclose them. If the user is evaluating reconstruction from a prescribed input, exclude all added evidence from the baseline.
- **Single photo.** For pronounced perspective, recover a plausible camera in Blender using vanishing lines and recognizable dimensions. Fit volume against that camera and render alternative views for inspection. For multiple overlapping photographic views, use calibrated photogrammetry when available and appropriate. The included solver expects orthographic projections. Avoid pretending an arbitrary set of snapshots forms a level orbit.

If numerical dependencies are missing, check other available Python environments. Use an isolated environment where installation is allowed. Otherwise use direct Blender modeling or an available equivalent, and report any checks that could not run.

## Fitting a supplied mesh

Keep a backup. Convert to a geometry-only OBJ in a scratch directory. For a conventional Blender scene looking along local +Y from the front, map Blender (x,y,z) to solver (x,z,−y). Apply object transforms first. Orient the front and right sides against image evidence. Match the true rotation axis, put the bottom at Y=0 and normalize the height to 1. Keep the inverse transform for export. Avoid per-axis stretching unless justified by dimensions.

Run the driver with the same views and calibration and add `--prior registered.obj --formats glb,obj`. A fit uses projected contour distances and optional depth residuals. The solver smooths displacements between adjacent vertices and caps displacement at 0.035 of a normalized height. The original is a candidate. Face connectivity of the triangulated input is retained, subject to importer welding, triangulation and winding correction. No skin weights, UVs or animation are transferred by the solver. To retain a rig, apply verified position deltas back to a copy of the matching source mesh using a known vertex map. Check normals and skin deformation again. Use manual local sculpting or rebuild parts when a contour fit cannot add required geometry.

## Diagnose the result

| Observation | First check | Useful correction |
|---|---|---|
| Diagonal angles alone score poorly | Rotation direction, local pose and left/right swaps | Compare opposite silhouettes, joint heights and known landmarks. Correct registration or regenerate the faulty angle. |
| Every side looks too thick or flat | Camera scale, pitch and actual number of independent angles | Supply a real side and diagonal. Do not stretch elevated views to body height. |
| Webbing under arms, flat face or filled handle | Inspect the raw mask and a shaded, uncolored view | Preserve enclosed true background. Add registered elevated views or depth, or model the recess. |
| Clipped fingers, thin straps or ears | Pixel size, background tolerance, contradictory silhouettes | Supply explicit masks, increase resolution, compare strict and relaxed candidates. Inspect the unintended added material too. |
| Lost separate pieces or sealed inner shell | Default retention of the largest connected surface | Run with `--keep-parts` and inspect each component. Remove floaters selectively. |
| Duplicated eyes, color bleeding or shadows | Registration, surface visibility, inconsistent source lighting | Prefer matched front crops. For fine detail, project or paint a separate UV texture on a checked mesh. |
| Stair steps, spurs or ripples | Resolution, depth quantization, thin geometry | Increase resolution within memory limits. Smooth locally and compare against the original contours. |
| Stretched or collapsed geometry | Depth sign, scale, units and rotation axis | Test a known landmark. Verify the camera projects it to the expected pixel before retrying. |

A mask IoU is the area shared by two masks divided by their combined area. Measure depth only where both masks have foreground and also report missing or excess silhouette area. Use extra real views withheld from fitting when possible. For a controlled comparison, apply the same evaluation cameras, masks, units and pixel resolution to both meshes. Record whether the evaluation images participated in fitting. A generated view rendered from the model can reveal a defect but cannot independently verify the source.

## Delivery checks

Re-import the exported mesh in a fresh scene, verify vertex and face counts, extents, orientation, material and visibility through a full turn. In the report, mesh bounds use reconstruction coordinates. Multiply by `output_scale` to get file-space bounds. When using `--height`, supply meters for GLB. State how to interpret STL coordinates and export a separately scaled file for millimeters when required. For printing, also test watertightness, consistent winding, internal surfaces, crossings, minimum thickness and the intended physical scale. A closed outline or zero boundary edge count alone does not guarantee a printable solid.
