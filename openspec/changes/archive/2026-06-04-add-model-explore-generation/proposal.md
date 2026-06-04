## Why

The agent pipeline's generate phase (`run_generate_phase`) only produces view `.lkml` files — one per view in the semantic model. It does not generate a model file (`migrated.model.lkml`) or explore blocks. A Looker project with only view files is non-functional: there is no `connection:`, no `include:` directives, and no `explore:` blocks. Users cannot query the data.

The deterministic path in `writer.py` already has `_render_model()` which generates both the model file and explores, but the agent pipeline bypasses this entirely and writes only view files via the ReAct loop.

## What Changes

- **Add model file generation** to the agent generate phase after all view files are produced.
- **Generate explore blocks** for each view, with labels derived from the view name.
- **Include relationship-based joins** in explores when the semantic model contains relationship data (from the analyze phase).
- **Validate model file** alongside view files in the validate phase.

## Capabilities

### New Capabilities
- `agent-model-generation`: Generation of `.model.lkml` file with connection, includes, and explore blocks within the agent pipeline's generate phase.

### Modified Capabilities
- `llm-lookml-generation`: The generate phase now also produces a model file with explore definitions, not just view files.

## Impact

- **Agent phases**: `agent/phases.py` `run_generate_phase` must generate a model file after the per-view loop.
- **Agent tools**: May need a prompt or tool call for model generation, or it can be done deterministically post-loop.
- **Validation**: `run_validate_phase` should also validate the model file content.
- **Prompts**: The generate system prompt may need to be updated if model generation is LLM-driven.
- **Tests**: New tests for model file presence and content in the agent pipeline output.
