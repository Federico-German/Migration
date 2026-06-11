"""Tests for provider/model threading through phases.py LLM fallback."""
import pytest


@pytest.mark.unit
def test_analyze_phase_passes_provider_from_state_config(monkeypatch, tmp_path):
    """5.1a analyze phase builds chat model with provider from state['config']."""
    import tableau_migrate.agent.phases as phases_module

    captured = {}

    def fake_build_chat_model(model_name="gpt-4.1", temperature=0, provider="openai", **kwargs):
        captured["model_name"] = model_name
        captured["provider"] = provider

        class FakeModel:
            def bind_tools(self, tools):
                return self

        return FakeModel()

    monkeypatch.setattr(phases_module, "build_chat_model",
                        fake_build_chat_model)

    state = {
        "config": {
            "llm_provider": "anthropic",
            "llm_model": "claude-sonnet-4-20250514",
        },
        "input_path": str(tmp_path),
        "output_dir": str(tmp_path),
        "mode": "auto",
        "raw_inventory": {},
        "normalized_model": "",
        "semantic_model": {},
        "reasoning_log": [],
        "generated_artifacts": {},
        "migration_plan": {},
        "validation_results": [],
        "needs_refinement": False,
        "refinement_feedback": "",
        "refinement_count": 0,
        "decision_log": [],
        "unsupported_features": [],
        "pending_human_decisions": [],
        "human_responses": [],
        "messages": [],
    }

    from tableau_migrate.agent.phases import run_analyze_phase
    try:
        run_analyze_phase(state)
    except Exception:
        pass

    assert captured.get("provider") == "anthropic"
    assert captured.get("model_name") == "claude-sonnet-4-20250514"


@pytest.mark.unit
def test_generate_phase_passes_provider_from_state_config(monkeypatch, tmp_path):
    """5.1b generate phase builds chat model with provider from state['config']."""
    import tableau_migrate.agent.phases as phases_module

    captured = {}

    def fake_build_chat_model(model_name="gpt-4.1", temperature=0, provider="openai", **kwargs):
        captured["model_name"] = model_name
        captured["provider"] = provider

        class FakeModel:
            def bind_tools(self, tools):
                return self

        return FakeModel()

    monkeypatch.setattr(phases_module, "build_chat_model",
                        fake_build_chat_model)

    state = {
        "config": {
            "llm_provider": "anthropic",
            "llm_model": "claude-sonnet-4-20250514",
        },
        "input_path": str(tmp_path),
        "output_dir": str(tmp_path),
        "mode": "auto",
        "raw_inventory": {},
        "normalized_model": "",
        "semantic_model": {"views": []},
        "reasoning_log": [],
        "generated_artifacts": {},
        "migration_plan": {},
        "validation_results": [],
        "needs_refinement": False,
        "refinement_feedback": "",
        "refinement_count": 0,
        "decision_log": [],
        "unsupported_features": [],
        "pending_human_decisions": [],
        "human_responses": [],
        "messages": [],
    }

    from tableau_migrate.agent.phases import run_generate_phase
    try:
        run_generate_phase(state)
    except Exception:
        pass

    assert captured.get("provider") == "anthropic"
    assert captured.get("model_name") == "claude-sonnet-4-20250514"
