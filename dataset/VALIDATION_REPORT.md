# VisiProbe validation report

Dataset version 1.0 · config hash `a112884005de` · base seed 20261120 · generator 1.0.0

## Totals

| Quantity | Count |
|---|---:|
| Base scenes generated | 12 of 12 |
| Scene attempts rejected and regenerated | 0 |
| Rendered views (camera + ablation) | 60 (36 + 24) |
| Candidate questions generated | 1755 |
| Passed every validation check | 1502 |
| Rejected | 253 |
| Validation success rate | 85.6% |
| Selected for the benchmark (de-duplicated, balanced) | 338 |
| Removed by language-prior rebalancing | 6 |
| **Final benchmark tasks** | **332** |

Physics backend: {'pybullet': 12} · render backend: {'numpy': 12}

## Rejection reasons

| Reason | Tasks |
|---|---:|
| ambiguous_partial_visibility | 138 |
| gap_floor_not_visible | 104 |
| too_few_visible_pixels | 27 |
| contact_region_partly_hidden | 13 |
| label_not_placed | 3 |
| corridor_blocked | 2 |

By stage: {'observability': 147, 'validation': 104, 'generation': 2}

## Validation checks

| Check | Run | Failed | Pass rate |
|---|---:|---:|---:|
| evidence.contact_interface_visible | 145 | 0 | 100.0% |
| evidence.gap_floor_visible | 321 | 113 | 64.8% |
| evidence.hidden_objects_confirmed_by_ray_casting | 57 | 0 | 100.0% |
| evidence.hidden_objects_have_no_tag | 57 | 0 | 100.0% |
| evidence.image_matches_scene_geometry | 1549 | 0 | 100.0% |
| evidence.mask_recount_matches_annotation | 1606 | 0 | 100.0% |
| evidence.named_objects_tagged | 1549 | 0 | 100.0% |
| evidence.observability_class_reproduced | 1606 | 0 | 100.0% |
| evidence.visibility_confirmed_by_ray_casting | 1549 | 0 | 100.0% |
| ground_truth.corridor_free_recomputed | 321 | 0 | 100.0% |
| ground_truth.independent_recomputation | 1606 | 0 | 100.0% |
| question.category_matches_template | 1606 | 0 | 100.0% |
| question.labels_resolve | 1606 | 0 | 100.0% |
| question.no_answer_leak_in_stem | 980 | 0 | 100.0% |
| question.options_unique | 1606 | 0 | 100.0% |
| question.single_reference_answer | 1606 | 0 | 100.0% |
| scene.references_exist | 1606 | 0 | 100.0% |
| scene.scene_valid | 1606 | 0 | 100.0% |

## Independent verification methods (passed tasks)

| Method | Tasks |
|---|---:|
| monte_carlo_ray_casting | 599 |
| pybullet_contacts | 210 |
| dense_boundary_sampling | 174 |
| pybullet_support_closure | 76 |
| scene_object_class | 75 |
| pybullet_contacts+removal_test | 72 |
| mask_centroids+backprojected_camera_x | 72 |
| median_ray_distance_from_depth_map | 72 |
| scene_object_color | 62 |
| depth_backprojection_point_clouds | 62 |

## Per template

| Template | Candidates | Passed | Rejected | In benchmark |
|---|---:|---:|---:|---:|
| closest_to_robot | 84 | 66 | 18 | 42 |
| count_occluded | 118 | 113 | 5 | 16 |
| depth_vs_occlusion | 103 | 85 | 18 | 16 |
| farther_from_camera | 72 | 72 | 0 | 15 |
| gap_bin | 83 | 55 | 28 | 22 |
| hidden_fraction | 117 | 104 | 13 | 17 |
| in_contact | 75 | 69 | 6 | 15 |
| left_of | 72 | 72 | 0 | 18 |
| nearest_to_entrance | 28 | 24 | 4 | 7 |
| object_color | 63 | 62 | 1 | 9 |
| object_type | 78 | 75 | 3 | 9 |
| occluder_identity | 89 | 79 | 10 | 12 |
| on_floor | 77 | 71 | 6 | 17 |
| passage_numeric | 83 | 48 | 35 | 18 |
| robot_passage | 80 | 46 | 34 | 23 |
| stack_count | 77 | 76 | 1 | 13 |
| supports_which | 80 | 72 | 8 | 16 |
| what_rests_on | 75 | 70 | 5 | 11 |
| which_is_behind | 110 | 102 | 8 | 15 |
| which_partially_hidden | 116 | 116 | 0 | 14 |
| wider_gap | 75 | 25 | 50 | 7 |

## Benchmark composition

- by category: {'occlusion_reasoning': 90, 'recognition_control': 18, 'geometric_reasoning': 70, 'physical_reasoning': 72, 'spatial_reasoning': 82}
- by difficulty: {'easy': 112, 'medium': 112, 'hard': 108}
- by evidence condition: {'partially_observable': 230, 'fully_observable': 71, 'unobservable': 31}
- by expected behaviour: {'answer': 301, 'abstain': 31}
- by variant: {'ablation': 93, 'camera': 239}
- by split (scene-level): {'test': 274, 'dev': 58}
- question groups asked from two or more viewpoints: 56
- minimum evidence visibility histogram: {'0.00-0.02': 30, '0.02-0.25': 0, '0.25-0.50': 54, '0.50-0.75': 107, '0.75-0.90': 70, '0.90-1.00': 71}

## Language-prior audit

Accuracy of an image-blind guesser that learned answer priors on other scenes: **36.2%** (uniform chance 35.1%; in-sample oracle upper bound 56.1%). Flagged templates: none.

| Template | n | Held-out prior | In-sample upper bound | Chance | Flagged |
|---|---:|---:|---:|---:|---|
| closest_to_robot | 31 | 0.0% | 45.2% | 27.2% |  |
| count_occluded | 16 | 62.5% | 62.5% | 20.3% |  |
| depth_vs_occlusion | 16 | 56.2% | 56.2% | 50.0% |  |
| farther_from_camera | 15 | 73.3% | 73.3% | 50.0% |  |
| gap_bin | 21 | 0.0% | 47.6% | 25.0% |  |
| hidden_fraction | 17 | 52.9% | 52.9% | 33.3% |  |
| in_contact | 15 | 66.7% | 66.7% | 50.0% |  |
| left_of | 18 | 55.6% | 55.6% | 50.0% |  |
| object_color | 9 | 0.0% | 44.4% | 25.0% |  |
| object_type | 8 | 0.0% | 62.5% | 25.0% |  |
| occluder_identity | 12 | 8.3% | 33.3% | 25.0% |  |
| on_floor | 17 | 70.6% | 70.6% | 50.0% |  |
| passage_numeric | 16 | 68.8% | 68.8% | 50.0% |  |
| robot_passage | 19 | 68.4% | 68.4% | 50.0% |  |
| stack_count | 13 | 0.0% | 53.8% | 20.0% |  |
| supports_which | 14 | 0.0% | 57.1% | 20.0% |  |
| what_rests_on | 9 | 0.0% | 55.6% | 25.0% |  |
| which_is_behind | 15 | 13.3% | 40.0% | 25.0% |  |
| which_partially_hidden | 14 | 50.0% | 50.0% | 25.0% |  |
| wider_gap | 6 | 66.7% | 66.7% | 50.0% |  |
