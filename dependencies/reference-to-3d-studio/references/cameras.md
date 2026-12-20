# Preparing and calibrating views

## Images and masks

Supply one PNG, JPEG, WebP or TIFF per view as a folder or ZIP with unique file stems. Inspect the natural name order. If filenames such as R2-01 to R2-08 or P1-01 to P1-08 exist, those eight are automatically selected for a plain run. Otherwise pass explicit `--views` whenever the folder has extras. The default ring starts at 0°, then 45° through 315°. For all other counts, supply `--angles` in matching order or a manifest. A negative list can use `--angles=0,-90,-180,-270`.

Use clean alpha over transparent margins, matching white-on-black masks via `--masks`, or a solid background. The flat-color detector uses a median border sample and a maximum RGB channel difference above 10. Set `--background 230 230 230` or `--threshold 7` when appropriate. It preserves openings whose pixels are mostly true background. Check that hair, fingers, handles and white shoes survive. Do not fill every enclosed gap. Use separate masks for color spill, shadows and complex backgrounds.

Keep a common pixel scale and center when known. Otherwise the driver fits each level silhouette to height one and leaves the horizontal axis at the frame center. Choose `--align legs` only for coherent upright characters drifting sideways. It estimates the horizontal center from the bottom portion of the body. Choose `--align bbox` only for roughly centered, symmetric objects. Independent recentering can make an asymmetric shape wobble. For an off-center turntable specify the actual projected axis in each entry.

## Coordinate system

Use world X toward screen right in the front image, Y up, and Z toward the front camera. One world unit is the object height, with the ground at Y=0. The object turns to its own left. At 90° its front points screen right and the viewer sees its right side. Orthographic projected horizontal coordinate is X cos(yaw) + Z sin(yaw). Use one scale at all elevations. Preserve natural foreshortening. Camera samples fall at column and row plus 0.5. Normalize any physical dimensions to these units, then use `--height` to scale the exported mesh.

A minimal manifest for 1280-square images is

```json
{
  "projection": "orthographic",
  "views": [
    {"id":"front","azimuth_deg":0,"pixels_per_unit":1000},
    {"id":"right","azimuth_deg":90,"pixels_per_unit":1000},
    {"id":"above","azimuth_deg":0,"elevation_deg":30,"pixels_per_unit":1000},
    {"id":"detail","kind":"crop","azimuth_deg":0,"pixels_per_unit":5000,"origin":[0,0.9,0],"centre_px":[640,560]}
  ]
}
```

The default world origin for a camera is [0,0.5,0] projected to the image center. An explicit orthonormal set of `right`, `down`, and `toward_camera` vectors overrides the angles. Keep the angle labels accurate. Full level cameras must be upright and cover the subject. Mark a partial camera as `kind: crop` or `kind: head`. A point outside a crop remains unknown. Crop interiors still vote, so only use registered crops of the same intact subject. Keep at least two independent level directions.

## Depth

Provide a separate folder or ZIP of uint16 single-channel PNGs with the same stems as the chosen RGB images. Use 0 for background. For q > 0, depth is (float(q) − offset) / scale in normalized height units, positive toward the camera relative to its origin. Defaults are `--depth-offset 32768 --depth-scale 54500`. A point in front of the recorded depth occupies free space and can be removed. An occluded point behind the surface remains possible. Never use a colorized or uncalibrated relative map directly. If encoding differs, convert from its documented camera convention or use silhouettes alone. Set `--cameras` for all depth runs.

## Illustrative calibrated example

Run the standalone image-only baseline before the optional calibrated control.

```bash
python3 "$S/scripts/reconstruct.py" example-views.zip --scale 1000 --resolution 220 --out rgb
python3 "$S/scripts/reconstruct.py" example-views.zip --cameras tools/cameras.json --depth tools/depth --resolution 320 --out calibrated --frames 72
```

The first command uses only 01–08. The second uses the available calibrated views, including the enlarged head, four elevated views and overhead, while excluding clay duplicates marked `kind: clay`. Use `--views` to restrict a controlled comparison to identical cameras. Use the bundled `scripts/compare.py` for cross-checks. Measure all selected meshes at the same resolution and on the same evaluation masks for a direct comparison.

## Comparing two results

Include `--formats glb,obj` for both builds. Evaluate the unscaled OBJ files in the camera world. The separate comparison script does not alter either model. For example, to check both against only the same eight registered depth maps, run

```bash
python3 "$S/scripts/compare.py" example-views.zip rgb/model.obj calibrated/model.obj \
  --cameras tools/cameras.json --depth tools/depth \
  --views R2-01,R2-02,R2-03,R2-04,R2-05,R2-06,R2-07,R2-08 --out comparison.json
```

The output follows command-line order. Camera means have equal weights. A depth error of 0.01 corresponds to 1% of normalized height. Check how many cameras have depth overlap. No overlap leaves a null error. To evaluate withheld photos, use their separate folder and camera manifest. A model exported with an explicit physical height must be divided by its recorded output scale before this evaluation.
