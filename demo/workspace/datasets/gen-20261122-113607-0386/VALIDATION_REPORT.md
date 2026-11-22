# VisiProbe validation report

Dataset version 1.0 · config hash `d9880cdd6d62` · base seed 20261122 · generator 1.0.0

## Totals

| Quantity | Count |
|---|---:|
| Base scenes generated | 4 of 4 |
| Scene attempts rejected and regenerated | 0 |
| Rendered views (camera + ablation) | 20 (12 + 8) |
| Candidate questions generated | 767 |
| Passed every validation check | 673 |
| Rejected | 94 |
| Validation success rate | 87.7% |
| Selected for the benchmark (de-duplicated, balanced) | 112 |
| Removed by language-prior rebalancing | 0 |
| **Final benchmark tasks** | **112** |

Physics backend: {'pybullet': 4} · render backend: {'numpy': 4}

## Rejection reasons

| Reason | Tasks |
|---|---:|
| ambiguous_partial_visibility | 53 |
| gap_floor_not_visible | 30 |
| contact_region_partly_hidden | 12 |
| unnamed_evidence_hidden | 3 |
| corridor_blocked | 2 |
| not_verifiable_from_evidence | 1 |
| tag_covers_object | 1 |
| too_few_visible_pixels | 1 |

By stage: {'validation': 31, 'observability': 61, 'generation': 2}

## Validation checks

| Check | Run | Failed | Pass rate |
|---|---:|---:|---:|
| evidence.contact_interface_visible | 88 | 0 | 100.0% |
| evidence.gap_floor_visible | 120 | 33 | 72.5% |
| evidence.hidden_objects_confirmed_by_ray_casting | 27 | 0 | 100.0% |
| evidence.hidden_objects_have_no_tag | 27 | 0 | 100.0% |
| evidence.image_matches_scene_geometry | 677 | 0 | 100.0% |
| evidence.mask_recount_matches_annotation | 704 | 0 | 100.0% |
| evidence.named_objects_tagged | 677 | 0 | 100.0% |
| evidence.observability_class_reproduced | 704 | 0 | 100.0% |
| evidence.visibility_confirmed_by_ray_casting | 677 | 0 | 100.0% |
| ground_truth.corridor_free_recomputed | 120 | 0 | 100.0% |
| ground_truth.independent_recomputation | 704 | 1 | 99.9% |
| question.category_matches_template | 704 | 0 | 100.0% |
| question.labels_resolve | 704 | 0 | 100.0% |
| question.no_answer_leak_in_stem | 388 | 0 | 100.0% |
| question.options_unique | 704 | 0 | 100.0% |
| question.single_reference_answer | 704 | 0 | 100.0% |
| scene.references_exist | 704 | 0 | 100.0% |
| scene.scene_valid | 704 | 0 | 100.0% |

## Independent verification methods (passed tasks)

| Method | Tasks |
|---|---:|
| monte_carlo_ray_casting | 244 |
| pybullet_contacts | 128 |
| dense_boundary_sampling | 79 |
| pybullet_support_closure | 50 |
| mask_centroids+backprojected_camera_x | 48 |
| pybullet_contacts+removal_test | 34 |
| scene_object_class | 25 |
| median_ray_distance_from_depth_map | 24 |
| scene_object_color | 19 |
| depth_backprojection_point_clouds | 14 |

## Per template

| Template | Candidates | Passed | Rejected | In benchmark |
|---|---:|---:|---:|---:|
| closest_to_robot | 24 | 20 | 4 | 14 |
| count_occluded | 70 | 64 | 6 | 7 |
| depth_vs_occlusion | 33 | 31 | 2 | 8 |
| farther_from_camera | 24 | 24 | 0 | 4 |
| gap_bin | 46 | 27 | 19 | 4 |
| hidden_fraction | 50 | 47 | 3 | 5 |
| in_contact | 41 | 38 | 3 | 5 |
| left_of | 48 | 48 | 0 | 6 |
| nearest_to_entrance | 6 | 2 | 4 | 0 |
| object_color | 20 | 19 | 1 | 5 |
| object_type | 26 | 25 | 1 | 5 |
| occluder_identity | 32 | 30 | 2 | 7 |
| on_floor | 47 | 39 | 8 | 5 |
| passage_numeric | 30 | 24 | 6 | 9 |
| robot_passage | 22 | 13 | 9 | 6 |
| stack_count | 52 | 50 | 2 | 6 |
| supports_which | 38 | 34 | 4 | 5 |
| what_rests_on | 53 | 51 | 2 | 3 |
| which_is_behind | 39 | 34 | 5 | 1 |
| which_partially_hidden | 40 | 38 | 2 | 3 |
| wider_gap | 26 | 15 | 11 | 4 |

## Benchmark composition

- by category: {'occlusion_reasoning': 31, 'recognition_control': 10, 'physical_reasoning': 24, 'spatial_reasoning': 24, 'geometric_reasoning': 23}
- by difficulty: {'easy': 54, 'medium': 29, 'hard': 29}
- by evidence condition: {'fully_observable': 32, 'unobservable': 11, 'partially_observable': 69}
- by expected behaviour: {'answer': 101, 'abstain': 11}
- by variant: {'ablation': 30, 'camera': 82}
- by split (scene-level): {'test': 112}
- question groups asked from two or more viewpoints: 20
- minimum evidence visibility histogram: {'0.00-0.02': 11, '0.02-0.25': 0, '0.25-0.50': 28, '0.50-0.75': 35, '0.75-0.90': 6, '0.90-1.00': 32}

## Language-prior audit

Accuracy of an image-blind guesser that learned answer priors on other scenes: **73.5%** (uniform chance 35.8%; in-sample oracle upper bound 74.3%). Flagged templates: none.

| Template | n | Held-out prior | Chance | Gain | Best strategy | Flagged |
|---|---:|---:|---:|---:|---|---|
| supports_which | 4 | 100.0% | 20.0% | +80.0 | answer |  |
| object_color | 5 | 100.0% | 25.0% | +75.0 | answer |  |
| object_type | 5 | 100.0% | 25.0% | +75.0 | answer |  |
| what_rests_on | 3 | 100.0% | 25.0% | +75.0 | answer |  |
| which_is_behind | 1 | 100.0% | 25.0% | +75.0 | answer |  |
| stack_count | 6 | 100.0% | 33.3% | +66.7 | answer |  |
| in_contact | 5 | 100.0% | 50.0% | +50.0 | answer |  |
| on_floor | 5 | 100.0% | 50.0% | +50.0 | answer |  |
| passage_numeric | 8 | 100.0% | 50.0% | +50.0 | answer |  |
| robot_passage | 4 | 100.0% | 50.0% | +50.0 | answer |  |
| wider_gap | 2 | 100.0% | 50.0% | +50.0 | answer |  |
| occluder_identity | 7 | 57.1% | 25.0% | +32.1 | answer |  |
| hidden_fraction | 5 | 60.0% | 33.3% | +26.7 | answer |  |
| farther_from_camera | 4 | 75.0% | 50.0% | +25.0 | answer |  |
| gap_bin | 4 | 50.0% | 25.0% | +25.0 | answer |  |
| count_occluded | 7 | 42.9% | 20.0% | +22.9 | answer |  |
| closest_to_robot | 9 | 33.3% | 25.0% | +8.3 | answer |  |
| which_partially_hidden | 3 | 33.3% | 25.0% | +8.3 | answer |  |
| depth_vs_occlusion | 8 | 53.1% | 50.0% | +3.1 | position |  |
| left_of | 6 | 50.0% | 50.0% | +0.0 | answer |  |
