# Artistic delivery policy (H.10 update)

There are two independent decisions. A strict consistency/metric screen is an evidence report, not an all-purpose measure of artistic usefulness. Preserve its thresholds, rows, scope, provenance and failures. Never invent a fresh holdout, overwrite the screen, or promote generated reference depth to a metric witness. User-authorized artistic preference may choose a coherent, more usable local model despite conflicting generated views. This does not loosen essential mesh safety/integrity or certify physically recovered shape.

## Decision table

| Situation | Recommendation |
|---|---|
| Baseline looks good | Deliver baseline; avoid gratuitous repair. |
| Candidate passes strict screen and actual visual review | Standard lab delivery, labeled approximation. |
| Generated references conflict or screen fails/is unavailable, candidate looks materially better | If artistic policy explicitly authorized, audit actual scoped export; if guards pass, select via separate controller. Show original and candidate, report failed/missing screen and residuals. |
| Failed protection, topology or scoped contact nonregression, unsupported format, unfinished audit, or no artistic authorization | Keep baseline recommended; preserve candidate for review, do not select it. |
| Calibrated metric repair sought | Follow original independent evidence requirements without exception. |

## Execution

1. Before construction declare local bounds including seam halo, source hash, goals, unknowns, fit and holdout lineage. Store bounds in JSON, e.g. `[[x0,y0,z0],[x1,y1,z1]]` with actual numbers from the mesh, or an array of multiple boxes. Freeze candidate before revealing any genuinely withheld views. If prior views exposed, say so. 
2. Make and export actual candidate using fitted geometry; keep source untouched. Use old strict hybrid controller when feasible for seal, comparison and preview. Do not repeat fitting to make a gate pass at any cost. Preserve its actual diagnostic JSON or explicitly state it wasn't evaluated.
3. Use identical center/scale/cameras/light and fixed reference registration; render actual source and alternative (color, clay, wire, full turntable, local zoom, exposed gaps). Use authorized existing Studio or equivalent renderer. The controller below does not render; the operator must inspect and attach an actual comparison board or review record with render hashes. Check seam and opposite/oblique angles; note visible defects, texture/color and rigging status. Do not use a fixture or pretend a text report is visual evidence.
4. Use the separate utility:

    python scripts/artist_review.py plan --source baseline.glb --bounds scope.json --intent "Repair one diagnosed part" --assumptions "Inferred thickness, exposed generated views" --out plan.json
    # Construct candidate AFTER plan; freeze it before holdout access.
    python scripts/artist_review.py audit --plan plan.json --source baseline.glb --candidate candidate.glb --scores comparison.json --out audit.json
    # Read audit and actually examine matching source/candidate render evidence.
    python scripts/artist_review.py select --plan plan.json --source baseline.glb --candidate candidate.glb --scores comparison.json --audit audit.json --choose candidate --authorized-artistic --attest-reviewed --visual-review actual-comparison.png --reason "Observed improvement and why it matters" --limitations "Failed consistency rows, unknown true depth, residual seam, untested regions" --out artistic-delivery

Omit `--scores` in both commands only when no numerical screen was performed; missing is not passing. If `--choose source` omit artistic approval flag. Never casually attest either visual review or authorization; these are cooperative, human/agent-recorded decisions. It is acceptable to choose source without running this utility when build/format/evidence is blocked.

The tool reads a narrow Studio-like static GLB layout, hashes the actual files, compares exact protected position/normal/linear-color bytes and oriented protected faces, counts topology defects/components and VTK scoped nonincident triangle contacts. It refuses candidate selection if a geometry guard fails or the audit recomputation differs. It doesn't detect every self-intersection, vertex-manifold failure, color or seam issue, verify operator's visual judgment, validate camera calibration, predict printability or certify a rig. Existing defects may remain under nonregression. The scope is local; geometry outside it is protected, crossing faces require careful halo review.

Its private selection packet includes original/candidate/selected GLBs, plan, audit, unchanged numerical report if supplied, attached review, decisions, checksums. Finish the actual delivery by including matched turntables, complete input/archive lineage, exact construction and preview code/parameters and other provenance in the full private evidence ZIP. The old `lab.py deliver` remains strict, not the artistic exception route. Do not modify an old screen to force it to accept the alternative.
