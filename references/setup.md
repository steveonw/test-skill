# Setup and interoperability

Extract the ZIP; point an AI at SKILL.md. The bundled scripts include the CPU reconstruction Studio and Lab controller. They are not an image generator, 3D foundation model, or fully offline engine distribution. No account keys or personal art are bundled.

## Tools and dependencies

- Python 3.10+; NumPy, SciPy, Pillow, VTK. C++17 compiler and FFmpeg (with libx264) are needed by the existing Studio raster/turntable route. Optional scikit-image for marching-cubes extraction and Blender with exact mesh Boolean for local joins. See scripts/requirements.txt.
- Image tool capable of referencing the same frozen anchor (or user-provided images), actual local file access, and visual inspection.
- **Reference-to-3D Studio is included** at `dependencies/reference-to-3d-studio/` (its SKILL.md, camera/modeling guides, Python drivers, C++ rasterizer, and skill metadata). Lab automatically uses this bundled copy unless `--studio /path/to/studio/scripts` is supplied. To run Studio directly: `python dependencies/reference-to-3d-studio/scripts/reconstruct.py --help`. The receiving AI does not need a separately installed Studio skill. This is a private collaboration snapshot of the existing user skill; no new public redistribution license is implied.
- Public research kit (H.10 docs): https://github.com/steveonw/text-and-jpeg-reffence-to-3d-model/tree/b69c2c7c38c7881c64c4618246955b5ab0f6cad7
- Public CPU3D engine H.10 docs: https://github.com/steveonw/cpu3d-phyon/tree/1fccab89ea6d69cec70899c66819230f53e9e6d4
- Historical NR/NS.32 kit pin: https://github.com/steveonw/text-and-jpeg-reffence-to-3d-model/tree/24ef340b0a9f21714832df7a97dc29a301f3d03c
- Historical engine runtime pin: https://github.com/steveonw/cpu3d-phyon/tree/8f327ecf19c47a3672a51563b19d1a5c681c5651
- Fetch only when authorized; review dependency source and licenses before execution or redistribution. Do not assume latest HEAD reproduces historical results. Public docs do not contain private test inputs.

## Quick test

From extracted skill root:

    python scripts/lab.py --help
    python scripts/hybrid/hybrid_lab.py --help
    python scripts/artist_review.py --help
    python scripts/smoke_test.py
    python scripts/studio_smoke_test.py

The first smoke test creates transient synthetic closed mesh fixtures, checks scope protection, an authorized artistic selection after a failed synthetic score, and a refused out-of-scope candidate; tests basic cuff field and collapse. It is not a prompt-to-3D quality benchmark or a replay of H.10. No fixture is delivered as user artwork. The Studio smoke test makes two synthetic image views, ingests them through Lab, auto-detects the bundled Studio, runs reconstruction at modest resolution, inspects and exports the mesh and matched turntables, and checks the evidence ZIP. All fixtures are temporary. Runtime installation, actual reference image generation and model-quality evaluation, optional Blender joining/verification, and any desired engine integration must be tested separately in the receiving environment.

## Privacy and sharing

The ZIP is a draft skill to share with another AI; it has no private reference art, GLBs, personal prompts, or H.10 case-specific construction scripts. Existing Lab and Studio code are carried forward; the new utilities are generic. The Studio camera guide uses illustrative rather than private case-specific filenames/calibration. It is not installed or published. Edit a copy, not an active production skill. Inspect all artifact content before sharing a future run.
