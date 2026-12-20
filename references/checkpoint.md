# Project checkpoint: through H.10 (temporary Skill 2)

## What exists

- CPU3D engine research repo and a separate text/reference-to-3D research kit. Existing Reference-to-3D Studio and Lab workflow: immutable original prompt and anchor, adaptive per-view request ledger, approximate multiview reconstruction, explicit evidence roles, export/inspection; strict gates for reference consistency and physically authorized metric edits remain separate.
- NS inspection/negative-space tools: matched render and source-depth diagnostics; appearance-only and independently measured physical-edit lanes have different prerequisites. Read evidence-routing.md; not every packed-color or measured target method applies to Studio float-color meshes.
- H-series local construction helpers and strict controller: profile, panel, section/digit and bounded fitted-part geometry. H.10 added source-derived cuff sections, rounded spline/ellipsoid sweep respecting a gap, tapered local transition, exact local mesh join and targeted seam cleanup. One actual static model was edited and exported. Public H.10 summary links in setup.md and h10-method.md.
- H.10 local reconstruction passed the reported exact protected region and topology/contact audit, but historical generated-image consistency screen still failed; no new independent holdout, no full replay and no claim of physical accuracy. The artistically preferred form was chosen separately. One claw improved; wrist ridge and other parts remained imperfect. The rig was not created. This motivates the separate artistic decision path, not any relaxation of the measured-repair gates.

## Goals, not accomplished functionality

Two complementary payoffs: (1) reliable visually good prompt/reference-to-3D workflow yielding useful assets, and (2) eventual unified CPU3D environment where agents can place models into scenes, work with camera, lights, transforms, animation and editor operations. Do not confuse static GLB support with automatically successful rigging, skinning, animation retargeting, scene-level interoperability or a completed agent editor. Those are subjects for later user-directed work.

## Next evaluation (optional, not initiated here)

Ask what asset should be made or what workflow phase to evaluate. A single fresh original design, short reference budget, immutable baseline, one planned refinement if needed, honest matched visual review and real asset delivery would test usability without getting stuck refining gates. If user chooses engine direction instead, identify the actual scene/editor/animation interfaces first. Pause for user direction where requested; don't move to the next research phase on your own.

This version is a portable experimental checkpoint. The general helpers and limited smoke test do not reproduce the private H.10 case. No private art, saved models or exact case controls accompany it.

## Package validation

Skill structure validated with the skill creator validator. Lab and hybrid controller command help and new review command help executed. The included synthetic smoke test passed source section extraction, rounded sweep, field blend, local edge-collapse link check, actual static GLB scope audit, independent artistic selection despite a failed fixture score, rejection of out-of-scope candidate, and refusal without artistic authorization. At v0.2, a complete new image-generation-to-model run, Studio integration test, private H.10 replay and Blender Boolean test had not been performed.

## v0.3 portability update

Bundled the Reference-to-3D Studio skill, including its reconstruction driver, view and mesh code, native C++ rasterizer, comparison and Blender export/verification helpers. The Lab now prefers this included Studio automatically. This is a private shareable working copy, not a license grant or public repository publication. Runtime packages, C++ compiler, FFmpeg, and optional Blender remain external. The public CPU3D engine and research kit are linked at pinned revisions.

The v0.3 synthetic two-view integration test successfully used the bundled Studio without any installed-skill lookup. The CPU reconstruction produced a real GLB with 8,536 vertices, 17,068 triangles, one component, and zero reported boundary edges, nonmanifold edges, and zero-area faces. Inspection, FFmpeg matched turntables, and evidence ZIP validation completed. The included studio_smoke_test.py repeats this portability check. This is a simple fixture, not a character-quality evaluation or H.10 replay. No new user art, full rigging, Blender Boolean verification, or engine scene test was conducted.
