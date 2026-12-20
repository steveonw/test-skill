> **Skill 2 note:** The commands below retain the original strict numerical screening path. For explicitly authorized artistic delivery when generated art conflicts, follow [artistic delivery](artistic-delivery.md) instead. Its independent mesh-integrity guard is mandatory for scoped local replacements. Neither route establishes physical accuracy.

# H.4 — Optional local fitted-part stage

Use after `lab.py build RUN baseline` and `inspect`, before comparing or
exposing any declared complete level holdout. The baseline carving and
fitted part are separate geometry, not a measured target reconstruction.
Generated references can disagree in pose or yaw; a strong front match
may hide a diagonal failure. Choose one actionable part based on actual
matched silhouettes **and clay geometry**; a healthy region stays untouched.

## Operator and controller roles

Use the bundled H.1–H.4 helpers in `scripts/hybrid/` (same generic code as
research kit): `hybrid_panel.py` for explicit two-skin shell, `hybrid_profile.py`
for a bounded rounded surface chart, `hybrid_digits.py` for lane/section
fitting, `hybrid_stage.py` for signed rounded rectangle/arch or arbitrary
2D silhouette-profile extrusion, scoped guards and negative-space checks.
They do not select a semantic target or construct the entire character.
Fit dimensions from accepted registered image silhouettes and existing mesh
intersections; thickness/curvature/etc. are explicitly inferred. Never use
an invented depth map as a measured witness. Prefer a modest local edit
or a properly attached fitted part over a replacement character. Keep all
trial models and the original unchanged. A local mesh union can create
near-degenerate seam faces, intersections, or disconnected islands. Check
and, if needed, declare a new local cleanup protocol and reevaluate; never
discard protected geometry or silently relax the gate.

The controller uses a narrow static Studio GLB with FLOAT positions,normals,
linear COLOR_0 and UINT32 triangles, single primitive, no transform. Export
that layout. It checks exact protected vertex positions/normal/color bytes
and oriented face triples, regardless of reindexing. Provide a box or union
of boxes enclosing every changed triangle and the attachment halo; do not
inflate the footprint to hide a failed protection check. Use raw linear
color bytes for untouched vertices, not roundtripped sRGB. A source with
ambiguous duplicate protected coordinates fails closed. Exact source depth,
heldout cameras and fit-stage candidates remain distinct. Avoid using
holdout images to guide candidate construction; for a cooperative blind
trial another operator may QC them without revealing visual details.

## Commands

`LAB` is the actual installed skill directory, `H="$LAB/scripts/hybrid/hybrid_lab.py"`.
The regular lab must already contain a sealed baseline and accepted declared
holdouts. Create a proposal JSON from actual source inspections **before**
constructing candidate geometry. This illustrative plan is schema only; do
not copy its dimensions into an unrelated model:

```json
{
  "kind":"fitted_part",
  "method":"describe local part construction and attachment",
  "artistic_assumptions":["state inferred thickness, uncertainty, intended gaps"],
  "bounds":[[-0.4,0.2,-0.1],[-0.2,0.4,0.1]],
  "parameters":{"proposals":"record all parameters, strengths, selection criteria"},
  "fit_views":["R00","R02"]
}
```

Use one or more distinct boxes (`[[lo,hi],[lo,hi]]`) for multiple parts.

```
python "$H" --lab "$LAB" plan RUN fitted plan.json
# Construct one or more local geometry proposals using only frozen FIT refs.
# Save actual construction scripts, controls, trial fit measurements and GLB.
python "$H" --lab "$LAB" register RUN fitted candidate.glb --construction "script and exact fit/assembly parameters"
python "$LAB/scripts/lab.py" inspect RUN fitted --kit /path/to/kit
python "$H" --lab "$LAB" compare RUN fitted
python "$H" --lab "$LAB" preview RUN fitted --frames 48
```

`plan` pins source and thresholds. `register` pins candidate and baseline;
`compare` exposes ONLY pre-frozen accepted complete level holdouts and locks
further builds. Plan/registration/actual export checks are cooperative seals,
not adversarial sandboxing. Score actual GLB, not overlapping trial fields.
Local gates: source/candidate topology nonregression (connected components
unchanged, no new boundary/nonmanifold/winding/duplicate/tiny faces), local
nonadjacent contact-pair nonregression, exact protection, mean whole fit and
holdout IoU drops <=0.005, mean fit ROI drop <=0.005, heldout ROI gain >=0.005,
no increase in covered reference background bracketed by foreground or
inside an enclosed region per fixed-view projected ROI. The latter is not a
proof of a hidden hole or metric depth. Scope contact test excludes triangles
sharing vertex IDs; nonzero contacts and all untested global geometry remain
limitations. Do not call gate pass global collision/print certification.

Inspect ROI comparison, matched color and clay previews, and new-angle
turntables. If screen_pass and explicit visual review both favor candidate,
run `lab.py deliver RUN --model fitted --reason "..."`. Otherwise run
`lab.py deliver RUN --model baseline --reason "..."`. The optional preview
under `hybrid/fitted/preview` is labeled review only; a held candidate remains
separately available, never masquerades as delivered. The standard lab ZIP
includes the plans, candidates, preview, score records and frozen original;
put any operator scripts/extra trial artifacts inside RUN before delivery.
If the original already passes a feature and no practical benefit results,
keep it. Never select from generated holdouts then pretend they remain blind.
For a fresh test after exposure create a new run and new evidence.
