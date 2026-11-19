# Validator self-test (fault injection)

Scenes: 3 · physics backend: pybullet

| Injected fault | Injected | Detected | Detection rate | Caught by |
|---|---:|---:|---:|---|
| wrong_reference | 357 | 357 | 100.0% | independent_answer_disagrees (357) |
| floating_object | 18 | 18 | 100.0% | analytic:unsupported (18), pybullet:unstable (18), pybullet:penetration (9) |
| interpenetration | 18 | 18 | 100.0% | analytic:penetration (18), pybullet:unstable (18), pybullet:penetration (18) |
| tampered_mask | 163 | 163 | 100.0% | image_geometry_mismatch (163), mask_annotation_mismatch (163), contact_interface_not_visible (39), not_verifiable_from_evidence (13) |
| stale_image | 6 | 6 | 100.0% | image_geometry_mismatch (6), gap_floor_not_visible (2) |

Control: 369 untouched tasks re-validated, 0 rejected (false rejection rate 0.0).
