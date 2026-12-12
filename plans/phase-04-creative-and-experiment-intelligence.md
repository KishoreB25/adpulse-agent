# Phase 4 — Creative Intelligence and Experiment Analysis

## Objective

Use creative assets and experiment evidence only when they materially improve a decision. Visual observations must be separated from measured performance, and A/B comparisons must be methodologically valid.

## Dependencies

Phases 0–3 must pass. Use the verified media inventory and creative-to-campaign mapping from Phase 0.

## Workflow

1. Implement a media loader that resolves assets by verified IDs/paths and handles missing, corrupt or unsupported files gracefully.
2. Add image/video inspection behind a narrow interface. Use a vision-capable model only when the asset is relevant to the request and the inspection can answer a concrete question.
3. For video, use verified segment timestamps and segment metrics where available. Do not claim a scene or message appears at a timestamp unless the asset or segment record supports it.
4. Cache inspection results by content hash/model version/prompt version. Do not repeatedly inspect identical assets.
5. Store visual observations as qualitative evidence with asset ID, inspected region/segment, model and timestamp. Do not treat visual descriptions as measured conversion or causal evidence.
6. Retrieve A/B tests and determine whether variants differ on one interpretable factor, whether the audience/time/placement/offer are comparable, and whether sample size and statistical evidence support a conclusion.
7. Distinguish:
   - observed performance difference;
   - statistically supported difference;
   - causal conclusion;
   - hypothesis requiring a new test.
8. Recommend a creative change only when visual evidence or valid performance evidence supports it. Otherwise propose a controlled test with hypothesis, single primary variable, primary metric, protected secondary metric and success/stop criteria.
9. Keep creative recommendations separate from numeric budget allocation unless the evidence directly supports a spend decision.
10. Ensure all visual and experiment evidence is included in the final evidence references.

## Tests

- `tests/creative/test_asset_resolution.py`: valid, missing and malformed asset references.
- `tests/creative/test_visual_evidence_provenance.py`: every visual observation references the exact asset and inspection metadata.
- `tests/creative/test_cache_keys.py`: cache invalidates when content/model/prompt version changes.
- `tests/experiments/test_ab_comparability.py`: confounded tests are not treated as clean comparisons.
- `tests/experiments/test_statistical_claims.py`: insufficient sample or missing uncertainty cannot produce a significance claim.
- `tests/experiments/test_hypothesis_generation.py`: proposed tests specify one primary variable, metric, guardrail and decision rule.
- Regression test: creative observations cannot be serialized as numeric performance facts.

## Expected outcomes

- Selective visual inspection workflow.
- Cacheable, traceable creative observations.
- Experiment comparability and evidence-strength assessment.
- Grounded creative recommendations or clearly labelled test proposals.

## Exit criteria

- Missing assets do not crash the agent.
- Every visual claim has an asset-level provenance record.
- No causal or statistical claim is made without adequate supporting evidence.
- Confounded A/B tests are labelled inconclusive or exploratory.
- Creative suggestions do not silently alter budget allocations.

**Stop condition:** Do not use image-model confidence as a substitute for campaign performance evidence.
