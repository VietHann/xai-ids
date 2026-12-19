# Full packet suite after E5 five-seed orchestration fix

- Result: **461 passed, 0 skipped, 19 warnings in 67.12s**.
- Source commit: `706c8361b8163a9731392bc3fe4fc8de38baec73` (`fix: schedule native E5 census for all seeds`).
- Runtime: Docker image `xai-ids:packet`; Python 3.12; 2 vCPU; 7 GiB RAM.
- Command: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider`.
- Scope: full repository packet suite. The added regression requires native E5 planning to schedule NSL-KDD and CICIDS-2017 for seeds 42–46, bind each job to the matching Core bundle, and reject a plan that would silently omit seeds.
- The current whole-study planner produces **59 commands**: E1 1, E2 1, E3 31, E4 10, E5 11, E6 5. The plan-only run does not train, score, or create research outputs.
- Warnings are dependency deprecations and expected TabNet CPU/best-weight notices.

This verifies code and plan construction. It does not establish that the 59-command chain was executed as one invocation or prove model quality, independent-capture generalization, explanation faithfulness, SOC utility, or production SLA.
