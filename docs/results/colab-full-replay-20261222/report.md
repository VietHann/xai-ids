# Study report

Generated from verified study outputs. Values are mean ± sample SD over seeds 42-46.

Datasets covered: E1 cicids-2017, nsl-kdd, simargl2021; E2 cicids-2017, nsl-kdd; E3 cicids-2017, nsl-kdd; E4 cicids-2017, nsl-kdd; E5 cicids-2017, nsl-kdd, simargl2021; E6-STAGE1 cicids-2017, nsl-kdd, simargl2021; E6-STAGE2 cicids-2017, nsl-kdd.

## E1: Stage 1 detectors

Threshold selected on validation (FPR at most 1%), then applied to test.

| dataset | model | validation_fpr | test_fpr | test_fnr | test_f1 | test_roc_auc |
| --- | --- | --- | --- | --- | --- | --- |
| cicids-2017 | ada | 0.009981 ± 0 | 0.009855 ± 0 | 0.0005606 ± 0 | 0.9484 ± 0 | 0.9999 ± 1.8e-07 |
| cicids-2017 | dnn | 0.009993 ± 0 | 0.009863 ± 0.00041 | 0.0139 ± 0.0074 | 0.9417 ± 0.0027 | 0.999 ± 0.0011 |
| cicids-2017 | knn | 0.004702 ± 0 | 0.00456 ± 0 | 0.009918 ± 0 | 0.9706 ± 0 | 0.9946 ± 0 |
| cicids-2017 | lgbm | 0.009986 ± 1.1e-05 | 0.01028 ± 0.00019 | 7.762e-05 ± 3.6e-05 | 0.9465 ± 0.00093 | 1 ± 5.9e-07 |
| cicids-2017 | mlp | 0.009993 ± 0 | 0.01004 ± 0.00041 | 0.01433 ± 0.0018 | 0.9406 ± 0.0023 | 0.9989 ± 0.00016 |
| cicids-2017 | rf | 0.009971 ± 2.9e-05 | 0.009856 ± 7.9e-05 | 0.0001552 ± 3.9e-05 | 0.9486 ± 0.00039 | 1 ± 1e-06 |
| cicids-2017 | svm | 0.009993 ± 0 | 0.01043 ± 0 | 0.06417 ± 0 | 0.9128 ± 0 | 0.973 ± 0 |
| nsl-kdd | ada | 0.009948 ± 0 | 0.04286 ± 0.0011 | 0.1882 ± 0.01 | 0.8803 ± 0.0062 | 0.9522 ± 0.0019 |
| nsl-kdd | dnn | 0.009948 ± 0 | 0.06831 ± 0.017 | 0.2879 ± 0.011 | 0.8075 ± 0.012 | 0.9039 ± 0.014 |
| nsl-kdd | knn | 0.008018 ± 0 | 0.03203 ± 0 | 0.3176 ± 0 | 0.7997 ± 0 | 0.8263 ± 0 |
| nsl-kdd | lgbm | 0.009948 ± 0 | 0.08444 ± 0 | 0.1762 ± 0 | 0.8728 ± 0 | 0.9609 ± 0 |
| nsl-kdd | mlp | 0.009948 ± 0 | 0.07416 ± 0.0069 | 0.2938 ± 0.013 | 0.8014 ± 0.011 | 0.9024 ± 0.0061 |
| nsl-kdd | rf | 0.009948 ± 0 | 0.07703 ± 0.018 | 0.1857 ± 0.0038 | 0.8698 ± 0.0058 | 0.9659 ± 0.0014 |
| nsl-kdd | svm | 0.009948 ± 0 | 0.07002 ± 0 | 0.3981 ± 0 | 0.7274 ± 0 | 0.7903 ± 0 |
| simargl2021 | ada | 0.009939 ± 9.7e-05 | 0.009863 ± 0.00016 | 0.0006135 ± 0 | 0.9544 ± 0.00069 | 0.9998 ± 6.8e-06 |
| simargl2021 | dnn | 0.009991 ± 0 | 0.01011 ± 9.1e-05 | 0.05389 ± 0.048 | 0.9255 ± 0.025 | 0.9976 ± 0.00082 |
| simargl2021 | knn | 0.0047 ± 0 | 0.004587 ± 0 | 0.001952 ± 0 | 0.9774 ± 0 | 0.9981 ± 0 |
| simargl2021 | lgbm | 0.00987 ± 0.00018 | 0.009821 ± 0.00017 | 0.0001394 ± 5.9e-05 | 0.9548 ± 0.00075 | 0.9998 ± 9.1e-06 |
| simargl2021 | mlp | 0.009991 ± 0 | 0.009843 ± 0.00025 | 0.006855 ± 0.0016 | 0.9513 ± 0.0015 | 0.9988 ± 0.00021 |
| simargl2021 | rf | 0.009703 ± 0.00041 | 0.009752 ± 0.00024 | 0.0002231 ± 0 | 0.9551 ± 0.0011 | 0.9998 ± 6e-06 |
| simargl2021 | svm | 0.009991 ± 0 | 0.009942 ± 0 | 0.6863 ± 0 | 0.4452 ± 0 | 0.9519 ± 0 |

![E1: Stage 1 detectors](e1.png)

## E2: attack-type models under one budget

Attack rows only; macro-F1 over attack classes.

| dataset | model | sampler | test_macro_f1 | test_mcc |
| --- | --- | --- | --- | --- |
| cicids-2017 | lgbm | none | 0.9815 ± 0 | 0.9943 ± 0 |
| cicids-2017 | tabnet | kmeans_smote | 0.7124 ± 0.067 | 0.8345 ± 0.064 |
| cicids-2017 | tabnet | none | 0.7345 ± 0.1 | 0.9119 ± 0.048 |
| cicids-2017 | tabnet | smote | 0.7532 ± 0.12 | 0.8471 ± 0.11 |
| nsl-kdd | lgbm | none | 0.7 ± 0 | 0.7216 ± 0 |
| nsl-kdd | tabnet | kmeans_smote | 0.5845 ± 0.094 | 0.6044 ± 0.053 |
| nsl-kdd | tabnet | none | 0.6115 ± 0.024 | 0.6858 ± 0.065 |
| nsl-kdd | tabnet | smote | 0.5732 ± 0.052 | 0.6424 ± 0.057 |

![E2: attack-type models under one budget](e2.png)

## E3: one-stage and two-stage systems

Every system uses a validation-selected 1% FPR operating point.

| dataset | system | test_fpr | test_fnr | test_macro_f1 | test_mcc | wrong_attack_type |
| --- | --- | --- | --- | --- | --- | --- |
| cicids-2017 | single_tabnet | 0.009543 ± 0.00014 | 0.04551 ± 0.0079 | 0.324 ± 0.038 | 0.9179 ± 0.004 | 141 ± 81 |
| cicids-2017 | single_lgbm | 0.009896 ± 0.00013 | 7.762e-05 ± 1.9e-05 | 0.6447 ± 0.0093 | 0.9451 ± 0.00069 | 11.6 ± 1.1 |
| cicids-2017 | two_lgbm | 0.01028 ± 0.00019 | 7.762e-05 ± 3.6e-05 | 0.6 ± 0.003 | 0.9431 ± 0.00097 | 13 ± 0 |
| cicids-2017 | two_tabnet | 0.01028 ± 0.00019 | 7.762e-05 ± 3.6e-05 | 0.5406 ± 0.036 | 0.934 ± 0.004 | 434.8 ± 1.8e+02 |
| nsl-kdd | single_tabnet | 0.04451 ± 0.018 | 0.3511 ± 0.024 | 0.5086 ± 0.023 | 0.6487 ± 0.03 | 471.6 ± 84 |
| nsl-kdd | single_lgbm | 0.04129 ± 0 | 0.1767 ± 0 | 0.7106 ± 0 | 0.7629 ± 0 | 1,013.0 ± 0 |
| nsl-kdd | two_lgbm | 0.08444 ± 0 | 0.1762 ± 0 | 0.6753 ± 0 | 0.7145 ± 0 | 1,317.0 ± 0 |
| nsl-kdd | two_tabnet | 0.08444 ± 0 | 0.1762 ± 0 | 0.6167 ± 0.054 | 0.6978 ± 0.02 | 1,540.8 ± 3.3e+02 |

![E3: one-stage and two-stage systems](e3.png)

## E4: review flag for uncertain alerts

Cutoffs are fitted on validation; the reviewed share on test can differ from the target.

| dataset | review_target | fraction_reviewed | flag_precision | false_alarm_recall | baseline_false_alarm_rate |
| --- | --- | --- | --- | --- | --- |
| cicids-2017 | 0.1 | 0.1031 ± 0.003 | 0.567 ± 0.086 | 0.5755 ± 0.081 | 0.1014 ± 0.0017 |
| cicids-2017 | 0.25 | 0.2549 ± 0.0034 | 0.3584 ± 0.034 | 0.9003 ± 0.077 | 0.1014 ± 0.0017 |
| cicids-2017 | 0.5 | 0.5045 ± 0.004 | 0.1908 ± 0.014 | 0.9486 ± 0.066 | 0.1014 ± 0.0017 |
| nsl-kdd | 0.1 | 0.2962 ± 0.063 | 0.13 ± 0.055 | 0.5149 ± 0.18 | 0.07198 ± 0 |
| nsl-kdd | 0.25 | 0.4498 ± 0.051 | 0.1042 ± 0.037 | 0.6341 ± 0.19 | 0.07198 ± 0 |
| nsl-kdd | 0.5 | 0.6852 ± 0.079 | 0.07973 ± 0.018 | 0.7556 ± 0.17 | 0.07198 ± 0 |

![E4: review flag for uncertain alerts](e4.png)

## E5: explanation of every routed alert

LIME R2 is the fit on synthetic neighbours, not evidence of faithfulness on real traffic.

| dataset | explained_stage | routed | explained | lime_r2 | lime_ms_per_alert | max_treeshap_additivity_error |
| --- | --- | --- | --- | --- | --- | --- |
| cicids-2017 | Stage 1 + Stage 2 | 25,804.6 | 25,804.6 | 0.2009 ± 0.042 | 19.58 ± 0.16 | 9.059e-14 |
| nsl-kdd | Stage 1 + Stage 2 | 11,392.0 | 11,392.0 | 0.2301 ± 0.16 | 53.02 ± 0.96 | 4.174e-14 |
| simargl2021-public-LABEL | Stage 1 | n/a | 39,241.4 | 0.1854 ± 0.094 | 14.46 ± 1.3 | 1.208e-13 |

![E5: explanation of every routed alert](e5.png)

## E6: LIME error on real neighbours

Positive advantage means LIME beats a constant prediction at the anchor; negative means it is worse.

| dataset | stage | lime | lime_mae | constant_mae | advantage |
| --- | --- | --- | --- | --- | --- |
| cicids-2017 | Stage 1 | grouped | 0.6304 ± 0.005 | 0.2123 ± 0.0027 | -0.4181 ± 0.0067 |
| nsl-kdd | Stage 1 | grouped | 0.2436 ± 0 | 0.4002 ± 0 | 0.1566 ± 0 |
| simargl2021-public-LABEL | Stage 1 | grouped | 0.6402 ± 0.026 | 0.07523 ± 0.0032 | -0.5649 ± 0.025 |
| cicids-2017 | Stage 2 | standard | 0.4522 ± 0.036 | 0.132 ± 0.027 | -0.3202 ± 0.038 |
| nsl-kdd | Stage 2 | grouped | 0.3521 ± 0.038 | 0.3361 ± 0.019 | -0.01598 ± 0.04 |
| nsl-kdd | Stage 2 | standard | 0.3763 ± 0.051 | 0.3361 ± 0.019 | -0.04017 ± 0.055 |

![E6: LIME error on real neighbours](e6.png)
