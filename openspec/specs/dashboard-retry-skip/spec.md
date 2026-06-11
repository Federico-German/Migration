## ADDED Requirements

### Requirement: Skip dashboard re-enrichment on refinement passes

The generate phase SHALL skip dashboard baseline generation and LLM enrichment on refinement passes (`refinement_count > 0`) when dashboard artifacts already exist in `generated_artifacts`. Existing dashboard artifacts from the first pass SHALL be preserved unchanged.

#### Scenario: First pass generates dashboards normally
- **WHEN** `refinement_count` is 0 and the normalized model contains dashboards
- **THEN** the generate phase SHALL run `render_dashboard()` and the LLM enrichment ReAct loop for each dashboard

#### Scenario: Retry pass skips dashboard re-enrichment
- **WHEN** `refinement_count` is greater than 0 and dashboard `.dashboard.lkml` artifacts already exist in `generated_artifacts`
- **THEN** the generate phase SHALL NOT call `render_dashboard()` or invoke the LLM enrichment loop for dashboards
- **AND** the existing dashboard artifacts SHALL remain in `generated_artifacts` unchanged

#### Scenario: Retry pass still regenerates view artifacts
- **WHEN** `refinement_count` is greater than 0
- **THEN** the generate phase SHALL still run view LookML generation with `refinement_feedback` injected (existing behavior unchanged)

#### Scenario: No dashboard artifacts on retry triggers normal generation
- **WHEN** `refinement_count` is greater than 0 but no `.dashboard.lkml` artifacts exist in `generated_artifacts`
- **THEN** the generate phase SHALL run dashboard generation normally (baseline + enrichment)
