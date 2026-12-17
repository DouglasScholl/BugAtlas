# Exploratory recovery evaluation

Run from the repository root in the editable development environment.

```sh
python scripts/evaluate-recovery.py > /tmp/catalog-routes.json
python scripts/evaluate-recovery.py --pilot evaluation/recovery/example.json
python -m pytest -q --no-cov tests/integration/test_exploration_recovery.py tests/integration/test_recovery_relevance.py tests/unit/test_recovery_evaluation.py
```

The inventory covers 114 patterns, 11 with direct recipes and 48 with a direct recipe or combination. The 103 without a direct recipe can also be considered for evidence-only discovery. These sets overlap. The inventory describes possible routes. A pattern can still fail retrieval, evidence matching, applicability, authorization or ranking. References in domain rules are provenance. A direct recipe never follows from a reference alone.

The example is a synthetic schema fixture with no confirmed defects. Never commit private inputs or results. Maintain a separate private crosswalk of source, version, mechanism, trigger, minimum observations, counterexample, applicable expectation, authorization, evidence and unexplained gaps.

## Matched pilot

1. Freeze a run manifest under a version key with Git SHA, knowledge tree digest, profile, skill, product version, instructions, model configuration, source snapshots and access policy. Reserve unseen positive and negative cases. Keep related variants in the same split.
2. Use fresh isolated sessions, equal budgets and equivalent initial states. Rotate order across repetitions and models. Each of browser, vault, atlas and vault_atlas includes a browser. Add only the named source(s). Capture initial intent before showing recommendations and log any change with reason.
3. Supply one row per mechanism and arm including misses, grouped by case, agent, replicate, version, budget and split (development or reserved). Use opaque IDs. Classify eligibility independently. Use negative_control for a mechanism that should be absent. A false top-three suggestion and an agent correctly declining it are counted separately. Mark vetoed, unavailable or missing_precondition separately. Count costs even on excluded rows. Allocate shared costs once. Record calls, rejected calls and seconds as nonnegative integers.
4. Record the seven boolean stages in the example independently. A spontaneous discovery can bypass retrieval and ranking. Mark top3 only for an authorized generated Atlas offer, registered only after a successful outcome response. Check the final report against the private ledger, including pending items. Have an independent reviewer judge the expected behavior, procedure, evidence and confirmation. A suspected finding alone cannot be confirmed.
5. Attribute A to the agent, B to the Vault, C to Atlas and D to combined sources under this evaluation convention. Map external labels before import. Only a documented new selection from C or D with no prior choice counts as changed_choice. Use D only with both sources. The program checks consistency and summarizes supplied judgments. It cannot establish causality or verify artifacts.

Compare reserved eligible rates, actual counts, costs and exclusions across the matched arms. Review false positives, correct abstentions, duplicates, rejected items per batch, time to first useful investigation, transition and boundary coverage, and recovered suspicions separately in the ledger. Compare new confirmations per equal budget against controls. Set release goals after the baseline and before opening the reserved results. Do not expand deployment on synthetic evidence.
