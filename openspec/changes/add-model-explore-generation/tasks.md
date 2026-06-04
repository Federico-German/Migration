## 1. Model rendering function

- [ ] 1.1 Write tests for a `render_model_content(view_names, relationships, connection_name)` function that produces valid model LookML with connection, includes, and explores
- [ ] 1.2 Implement `render_model_content` in `agent/phases.py` (or a shared helper) — deterministic, no LLM
- [ ] 1.3 Write tests for explore blocks with join blocks when relationships are provided
- [ ] 1.4 Implement join rendering in `render_model_content`: map relationship dicts to `join:` blocks with `relationship:` and `sql_on:`

## 2. Wire model generation into generate phase

- [ ] 2.1 Write tests that `run_generate_phase` produces a model file entry in `generated_artifacts` after view files
- [ ] 2.2 Update `run_generate_phase` in `agent/phases.py` to call `render_model_content` after the per-view loop and add the result to `artifacts`
- [ ] 2.3 Write test that the model file path follows the convention `{output_dir}/migrated.model.lkml`

## 3. Validate model file

- [ ] 3.1 Write tests that `run_validate_phase` validates the model file for brace balance and double-semicolons
- [ ] 3.2 Verify the existing validation loop in `run_validate_phase` already covers all entries in `generated_artifacts` (model file included automatically)

## 4. Integration verification

- [ ] 4.1 Write an integration test that runs the full graph (ingest → analyze → generate → validate) and asserts `generated_artifacts` contains both view files and a model file
- [ ] 4.2 Assert the model file includes `connection:`, `include:` for each view, and `explore:` for each view
