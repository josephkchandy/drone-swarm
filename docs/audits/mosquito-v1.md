# Actual version 1 export audit — 9 December 2026

The 33,980,426-byte YOLO export was downloaded and audited. It contains 455
training, 36 validation and 20 test images. The original ZIP has been retained.
[Machine-readable findings](mosquito-v1-raw-summary.json) include the archive
checksum, dataset fingerprint, class order, counts and every blocking error.

## Result: prepare a revised dataset before training

| Finding | Count | Consequence |
| --- | ---: | --- |
| Duplicate pixel groups across splits | 31 | Training/evaluation overlap must be resolved |
| Duplicate groups with conflicting annotations | 21 | Labels require review; these can overlap the groups above |
| Training label files containing polygons | 6 | Convert valid polygons to enclosing detection boxes explicitly |
| All exact duplicate groups, including within-split duplicates | 132 | Export size overstates the number of unique examples |
| Near-duplicate cross-split candidates | 15 | Inspect scenes; a perceptual hash is only a warning |

The six problematic label files contain rows with more than five coordinates,
consistent with polygon labels. They should not simply be discarded as corrupt
or silently interpreted as detection boxes. Raw images and labels have not been
modified. A separate revision can record conversion and review decisions.

## Actual version-specific label order and counts

| ID | Class | Train objects | Validation objects | Test objects |
| ---: | --- | ---: | ---: | ---: |
| 0 | Clogged Gutters | 1 | 0 | 0 |
| 1 | Cluttered Areas with Stagnant Water | 13 | 1 | 0 |
| 2 | Containers with Stagnant Water | 180 | 11 | 6 |
| 3 | Natural Water Collectors | 715 | 37 | 48 |
| 4 | Poorly Maintained Drainage | 1 | 0 | 0 |
| 5 | Trash Can - Waste Disposal | 18 | 0 | 0 |
| 6 | Trash Dump | 500 | 54 | 12 |

Counts above include fully parseable detection-label files only; objects in the
six polygon-containing files are not included yet. These are raw counts and can
include repeated images. They must be recomputed after conversion and cleanup.

The classes in the downloaded v1 `data.yaml` differ from the current Roboflow
overview's seven broad categories. The version-specific YAML is authoritative;
never import class IDs or names from the overview into this export.

## Next development step

Prepare a non-destructive revised copy: convert polygon annotations, isolate
conflicting labels for review, deduplicate and keep related scenes together.
Then re-audit coverage. Containers with Stagnant Water, Natural Water Collectors
and Trash Dump have substantially more examples than the other four classes;
a limited pilot may focus on those three, with an explicit remapping and revised
annotation review. That pilot has not been created or trained yet.

No breeding-site model has been trained on this export in this session. The
existing synthetic smoke checks establish execution only. Ground-level ESP32
capture and independent camera-domain evaluation remain separate milestones.
