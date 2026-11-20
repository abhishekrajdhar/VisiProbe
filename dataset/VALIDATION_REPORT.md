# VisiProbe validation report

Dataset version 1.0 · config hash `ee01acc36cef` · base seed 20261120 · generator 1.0.0

## Totals

| Quantity | Count |
|---|---:|
| Base scenes generated | 12 of 12 |
| Scene attempts rejected and regenerated | 0 |
| Rendered views (camera + ablation) | 60 (36 + 24) |
| Candidate questions generated | 2287 |
| Passed every validation check | 1975 |
| Rejected | 312 |
| Validation success rate | 86.4% |
| Selected for the benchmark (de-duplicated, balanced) | 340 |
| Removed by language-prior rebalancing | 0 |
| **Final benchmark tasks** | **340** |

Physics backend: {'pybullet': 12} · render backend: {'numpy': 12}

## Rejection reasons

| Reason | Tasks |
|---|---:|
| ambiguous_partial_visibility | 166 |
| gap_floor_not_visible | 126 |
| too_few_visible_pixels | 39 |
| contact_region_partly_hidden | 26 |
| unnamed_evidence_hidden | 6 |
| label_not_placed | 4 |
| corridor_blocked | 2 |

By stage: {'observability': 184, 'validation': 126, 'generation': 2}

## Validation checks

| Check | Run | Failed | Pass rate |
|---|---:|---:|---:|
| evidence.contact_interface_visible | 251 | 0 | 100.0% |
| evidence.gap_floor_visible | 351 | 133 | 62.1% |
| evidence.hidden_objects_confirmed_by_ray_casting | 61 | 0 | 100.0% |
| evidence.hidden_objects_have_no_tag | 61 | 0 | 100.0% |
| evidence.image_matches_scene_geometry | 2040 | 0 | 100.0% |
| evidence.mask_recount_matches_annotation | 2101 | 0 | 100.0% |
| evidence.named_objects_tagged | 2040 | 0 | 100.0% |
| evidence.observability_class_reproduced | 2101 | 0 | 100.0% |
| evidence.visibility_confirmed_by_ray_casting | 2040 | 0 | 100.0% |
| ground_truth.corridor_free_recomputed | 351 | 0 | 100.0% |
| ground_truth.independent_recomputation | 2101 | 0 | 100.0% |
| question.category_matches_template | 2101 | 0 | 100.0% |
| question.labels_resolve | 2101 | 0 | 100.0% |
| question.no_answer_leak_in_stem | 1148 | 0 | 100.0% |
| question.options_unique | 2101 | 0 | 100.0% |
| question.single_reference_answer | 2101 | 0 | 100.0% |
| scene.references_exist | 2101 | 0 | 100.0% |
| scene.scene_valid | 2101 | 0 | 100.0% |

## Independent verification methods (passed tasks)

| Method | Tasks |
|---|---:|
| monte_carlo_ray_casting | 724 |
| pybullet_contacts | 388 |
| dense_boundary_sampling | 188 |
| mask_centroids+backprojected_camera_x | 144 |
| pybullet_support_closure | 135 |
| pybullet_contacts+removal_test | 96 |
| scene_object_class | 76 |
| median_ray_distance_from_depth_map | 72 |
| depth_backprojection_point_clouds | 63 |
| scene_object_color | 62 |

## Per template

| Template | Candidates | Passed | Rejected | In benchmark |
|---|---:|---:|---:|---:|
| closest_to_robot | 84 | 66 | 18 | 42 |
| count_occluded | 205 | 201 | 4 | 16 |
| depth_vs_occlusion | 103 | 96 | 7 | 17 |
| farther_from_camera | 72 | 72 | 0 | 15 |
| gap_bin | 127 | 75 | 52 | 29 |
| hidden_fraction | 151 | 141 | 10 | 17 |
| in_contact | 123 | 111 | 12 | 15 |
| left_of | 144 | 144 | 0 | 19 |
| nearest_to_entrance | 28 | 24 | 4 | 8 |
| object_color | 63 | 62 | 1 | 12 |
| object_type | 78 | 76 | 2 | 9 |
| occluder_identity | 89 | 79 | 10 | 12 |
| on_floor | 140 | 127 | 13 | 18 |
| passage_numeric | 81 | 45 | 36 | 19 |
| robot_passage | 80 | 40 | 40 | 21 |
| stack_count | 149 | 135 | 14 | 10 |
| supports_which | 110 | 96 | 14 | 14 |
| what_rests_on | 156 | 150 | 6 | 11 |
| which_is_behind | 110 | 92 | 18 | 15 |
| which_partially_hidden | 116 | 115 | 1 | 14 |
| wider_gap | 78 | 28 | 50 | 7 |

## Benchmark composition

- by category: {'occlusion_reasoning': 91, 'recognition_control': 21, 'geometric_reasoning': 76, 'physical_reasoning': 68, 'spatial_reasoning': 84}
- by difficulty: {'easy': 113, 'medium': 115, 'hard': 112}
- by evidence condition: {'fully_observable': 101, 'unobservable': 29, 'partially_observable': 210}
- by expected behaviour: {'answer': 311, 'abstain': 29}
- by variant: {'ablation': 94, 'camera': 246}
- by split (scene-level): {'test': 282, 'dev': 58}
- question groups asked from two or more viewpoints: 60
- minimum evidence visibility histogram: {'0.00-0.02': 28, '0.02-0.25': 0, '0.25-0.50': 54, '0.50-0.75': 101, '0.75-0.90': 56, '0.90-1.00': 101}

## Language-prior audit

Accuracy of an image-blind guesser that learned answer priors on other scenes: **43.2%** (uniform chance 35.3%; in-sample oracle upper bound 52.4%). Flagged templates: none.

| Template | n | Held-out prior | Chance | Gain | Best strategy | Flagged |
|---|---:|---:|---:|---:|---|---|
| nearest_to_entrance | 2 | 100.0% | 25.0% | +75.0 | answer |  |
| object_color | 12 | 83.3% | 25.0% | +58.3 | answer |  |
| what_rests_on | 10 | 60.0% | 25.0% | +35.0 | answer |  |
| object_type | 9 | 55.6% | 25.0% | +30.6 | answer |  |
| depth_vs_occlusion | 17 | 70.6% | 50.0% | +20.6 | answer |  |
| in_contact | 15 | 66.7% | 50.0% | +16.7 | answer |  |
| wider_gap | 6 | 66.7% | 50.0% | +16.7 | answer |  |
| supports_which | 13 | 30.8% | 20.0% | +10.8 | answer |  |
| which_is_behind | 15 | 30.3% | 25.0% | +5.3 | answer |  |
| occluder_identity | 12 | 27.9% | 25.0% | +2.9 | answer |  |
| hidden_fraction | 17 | 35.3% | 33.3% | +2.0 | position |  |
| closest_to_robot | 31 | 27.2% | 27.2% | +0.0 | answer |  |
| count_occluded | 16 | 20.3% | 20.3% | +0.0 | answer |  |
| farther_from_camera | 15 | 50.0% | 50.0% | +0.0 | answer |  |
| gap_bin | 28 | 25.0% | 25.0% | +0.0 | answer |  |
| left_of | 19 | 50.0% | 50.0% | +0.0 | position |  |
| on_floor | 17 | 50.0% | 50.0% | +0.0 | answer |  |
| passage_numeric | 18 | 50.0% | 50.0% | +0.0 | answer |  |
| robot_passage | 15 | 50.0% | 50.0% | +0.0 | answer |  |
| stack_count | 10 | 33.3% | 33.3% | +0.0 | answer |  |
| which_partially_hidden | 14 | 25.0% | 25.0% | +0.0 | answer |  |
