# Validator self-test (fault injection)

Scenes: 3 · physics backend: pybullet

| Injected fault | Injected | Detected | Detection rate | Caught by |
|---|---:|---:|---:|---|
| wrong_reference | 438 | 438 | 100.0% | independent_answer_disagrees (438) |
| floating_object | 18 | 18 | 100.0% | analytic:unsupported (18), pybullet:unstable (18), pybullet:penetration (9) |
| interpenetration | 18 | 18 | 100.0% | analytic:penetration (18), pybullet:unstable (18), pybullet:penetration (18) |
| tampered_mask | 165 | 165 | 100.0% | image_geometry_mismatch (165), mask_annotation_mismatch (165), contact_interface_not_visible (42), not_verifiable_from_evidence (12) |
| stale_image | 7 | 7 | 100.0% | image_geometry_mismatch (7), gap_floor_not_visible (3) |

Control: 449 untouched tasks re-validated, 0 rejected (false rejection rate 0.0).
