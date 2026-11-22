# Validator self-test (fault injection)

Scenes: 2 · physics backend: pybullet

| Injected fault | Injected | Detected | Detection rate | Caught by |
|---|---:|---:|---:|---|
| wrong_reference | 294 | 294 | 100.0% | independent_answer_disagrees (294) |
| floating_object | 12 | 12 | 100.0% | analytic:unsupported (12), pybullet:unstable (12), pybullet:penetration (3) |
| interpenetration | 12 | 12 | 100.0% | analytic:penetration (12), pybullet:unstable (12), pybullet:penetration (12) |
| tampered_mask | 111 | 111 | 100.0% | image_geometry_mismatch (111), mask_annotation_mismatch (111), contact_interface_not_visible (32), not_verifiable_from_evidence (5) |
| stale_image | 12 | 12 | 100.0% | image_geometry_mismatch (12), visibility_not_reproducible (7), gap_floor_not_visible (2) |

Control: 299 untouched tasks re-validated, 0 rejected (false rejection rate 0.0).
