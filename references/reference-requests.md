# Reference acquisition

Adapt image-request-pack's identity anchoring and per-shot prompts to rotating the SAME design. Keep fixed pose, clothes, proportions, expression, accessories, asymmetry, background and lighting. One full-resolution view; no collage, blur, border, text, crop or cast ground shadow. Attach raw locked anchor every time instead of chaining only previous output. Track invented hidden features and ancestry.

## Plan and budget

- R00 front, R02 right (+90 deg), R04 rear (180), R06 left (270). World X is screen right at front, Y up, Z toward front camera; at 90 deg front points screen right. Aim near-orthographic, level, common scale/axis, generous margins, uniform gray background. Use actual image reference mode.
- R01/R03/R05/R07 at 45/135/225/315 complete 8-view ring. 4–8 simple, 12–16 character. Complex: 8 level, up to 4 upper, up to 4 lower/top/underside, reserve 4 for targeted views. Nominate at least one distinct full level holdout before fitting if numeric check desired. Elevated holdouts can be qualitative. Do not demand all 20. Imports and failed/rejected requests and retries all consume one slot; one output per reservation. Distinct angle only for fit; opposite cameras share one axis.
- Nominal yaw/elevation is not measured calibration. Inspect actual orientation, body marks, relative proportions, clipping and negative spaces. White/gray shoe shading can mimic background; dark oval can be paint, shadow, recess or actual through-hole. Avoid over-carving. Alpha or approved masks preferred when flat background segmentation fails; do not force a poor input through default route.
- Use generated prompt file with exact anchor path and hash and attach it as image input. Ingest requires declared anchor attachment for derived generated refs. Declaration is not tool proof. No source replacement after lock. For angled hero use anchor role and kind hero, extra front fit image. Rejected attempts preserved, only retry same view ID after rejected/failed attempt.

## Example flow

    python "$LAB/scripts/lab.py" init RUN --prompt "Original survey robot..." --budget 16
    python "$LAB/scripts/lab.py" request RUN R00 --role anchor --source generated --yaw 0 --purpose "front design"
    # Read RUN/requests/A01/prompt.txt. Generate one raw image.
    python "$LAB/scripts/lab.py" ingest RUN A01 front.png
    python "$LAB/scripts/lab.py" review RUN A01 accept --note "checked front, full, neutral, original design"
    # Inspect real anchor; write RUN/design_ledger.md with identity, proportions, asymmetry, unknowns.
    python "$LAB/scripts/lab.py" request RUN R02 --role fit --source generated --yaw 90 --purpose "right profile"
    # Attach exact frozen anchor; obtain hash from status/manifest.
    python "$LAB/scripts/lab.py" ingest RUN A02 right.png --attached-anchor-sha HASH
    python "$LAB/scripts/lab.py" review RUN A02 accept --note "checked pose, orientation, background and proportions"
    # Repeat cardinal, diagonal, separate level holdout(s).
    python "$LAB/scripts/lab.py" status RUN
    python "$LAB/scripts/lab.py" build RUN baseline --resolution 192
    python "$LAB/scripts/lab.py" inspect RUN baseline --kit /path/to/pinned/kit
    # Add useful full level fit image; build new candidate if justified.
    python "$LAB/scripts/lab.py" build RUN candidate1 --resolution 192
    python "$LAB/scripts/lab.py" inspect RUN candidate1 --kit /path/to/pinned/kit
    python "$LAB/scripts/lab.py" compare RUN baseline candidate1
    python "$LAB/scripts/lab.py" deliver RUN --model baseline --reason "no supported physical edit; retain approximation" --frames 72

Source choices: generated, user, fixture (development only), measured (declared but not certified range). Anchor at yaw 0, pitch 0, kind full is a fit view; use kind hero for angled anchor. Review notes are required, cooperative visual QC not automatic semantic detection. Accepted level full fit images only for automatic build. Non-level/crop plans review only unless separately registered by qualified workflow. Once compare reveals holdouts, controller blocks new build; if further fitting warranted create fresh run, declare those views already exposed. Raw generated image randomness not reproducible; replay starts with frozen bytes.
