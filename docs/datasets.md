# Dataset decisions — 9 December 2026

## Reproducible starting point

Initial source: `thesis-kjmym/mosquito-breeding-grounds`, version 1, exported in YOLO
detection format (`yolov8`, also usable by the pinned YOLOv9 implementation).

- [Version-specific source](https://universe.roboflow.com/thesis-kjmym/mosquito-breeding-grounds/dataset/1)
- [Dataset overview / class categories](https://universe.roboflow.com/thesis-kjmym/mosquito-breeding-grounds)
- Publisher-listed license: CC BY 4.0.
- Published v1 counts: train 455, validation 36, test 20; 640 × 640 stretch.
- The overview's 3965-image collection and version 2's 1581 images describe
  different scopes; do not report those as version 1's training count.

The saved `YOLOv9_DCCSP_Colab.ipynb` run inspected during setup records 322 train,
36 validation and 20 test images. Its training object counts were
`{3: 550, 2: 133, 6: 286, 5: 18, 1: 13, 4: 1, 0: 1}`. That is evidence about
the saved run, not a fresh audit of a newly downloaded export. Never infer class
names from those IDs without reading the corresponding `data.yaml`.

## Fresh export findings

The export was retrieved on 9 December 2026. Its actual label names differ from
the current overview. The [version-specific audit](audits/mosquito-v1.md) records
the authoritative names, counts and issues. Training is blocked until conversion,
duplicate overlap and annotation conflicts have been addressed.

## Before real training

1. Obtain an authorized dataset export; keep the publisher's attribution.
2. Run `swarm audit`; retain the JSON and its fingerprint with the experiment.
3. Resolve malformed/missing labels, identical images with conflicting labels
   and any cross-split exact overlap in a **new dataset revision**.
4. Inspect the similar-image candidates. Use source video, scene or capture
   session as the split unit. A perceptual hash is a warning tool, not proof that
   the remaining splits are independent.
5. Review coverage in images **and** object counts. Decide whether to collect more
   examples, merge defensible categories or narrow the target classes. Record
   any remapping explicitly in a new dataset version; do not silently drop classes.
6. Keep the revised split fixed for baseline and DCCSP experiments. Augment training
   only, after splitting. Neither resampling nor augmentation creates independent
   examples of a class represented by one source object.

## Camera-domain pilot

Start with approximately 100–200 varied real captures as a pilot, including
background scenes, different physical objects, distances, lighting and camera
angles. Split by object/scene/session before augmentation. Use a held-out camera
test set to measure transfer from the public dataset. This number is a collection
target, not a guarantee of sufficient training data or useful accuracy.

If the broad Roboflow categories are unsuitable for the physical demo, assess the
object-level [MBG derivative](https://github.com/luisaugustos/YOLOv7-MBG), whose
documented targets include bottles, buckets, pools, puddles, tires and water tanks.
This is a candidate for a later dataset decision, not a source silently mixed into
version 1. Check annotations, source-video overlap and original usage terms first.

## Sources and scope

- [Roboflow export documentation](https://docs.roboflow.com/developer/export-data)
- [YOLOv9 paper](https://arxiv.org/abs/2402.13616)
- [Ultralytics YOLOv9 documentation](https://docs.ultralytics.com/models/yolov9/)

Neither public dataset performance nor object detection establishes the presence
of larvae or an epidemiologically calibrated risk score. Outputs identify
potential sites for the project pipeline.
