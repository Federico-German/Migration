"""Tests for agent system prompts (Task 10)."""
from tableau_migrate.agent.prompts import (
    INGEST_SYSTEM_PROMPT,
    ANALYZE_SYSTEM_PROMPT,
    GENERATE_SYSTEM_PROMPT,
    VALIDATE_SYSTEM_PROMPT,
    get_system_prompt,
    _LOOKML_REFERENCE,
)

ALL_PHASES = ["ingest", "analyze", "generate", "validate"]
ALL_PROMPTS = {
    "ingest": INGEST_SYSTEM_PROMPT,
    "analyze": ANALYZE_SYSTEM_PROMPT,
    "generate": GENERATE_SYSTEM_PROMPT,
    "validate": VALIDATE_SYSTEM_PROMPT,
}


class TestSystemPromptExistence:
    """Each phase must have a non-empty prompt."""

    def test_all_prompts_non_empty(self):
        for phase, prompt in ALL_PROMPTS.items():
            assert isinstance(prompt, str), f"{phase} prompt is not a string"
            assert len(prompt.strip()) > 100, f"{phase} prompt is too short"

    def test_get_system_prompt_returns_correct_prompt(self):
        for phase in ALL_PHASES:
            result = get_system_prompt(phase)
            assert result == ALL_PROMPTS[phase]

    def test_get_system_prompt_unknown_phase_raises(self):
        import pytest
        with pytest.raises(ValueError):
            get_system_prompt("unknown_phase")


class TestIngestPrompt:
    """Ingest prompt covers Tableau workbook loading."""

    def test_ingest_prompt_mentions_tableau(self):
        assert "Tableau" in INGEST_SYSTEM_PROMPT

    def test_ingest_prompt_mentions_inventory(self):
        lower = INGEST_SYSTEM_PROMPT.lower()
        assert "inventory" in lower or "workbook" in lower

    def test_ingest_prompt_no_secrets(self):
        lower = INGEST_SYSTEM_PROMPT.lower()
        assert "api_key" not in lower
        assert "password" not in lower
        assert "sk-" not in lower


class TestAnalyzePrompt:
    """Analyze prompt has semantic layer architect role and key concepts."""

    def test_analyze_prompt_mentions_semantic(self):
        lower = ANALYZE_SYSTEM_PROMPT.lower()
        assert "semantic" in lower

    def test_analyze_prompt_mentions_classification(self):
        lower = ANALYZE_SYSTEM_PROMPT.lower()
        assert "classif" in lower or "dimension" in lower or "measure" in lower

    def test_analyze_prompt_mentions_reasoning(self):
        lower = ANALYZE_SYSTEM_PROMPT.lower()
        assert "reason" in lower or "confidence" in lower

    def test_analyze_prompt_mentions_risk(self):
        lower = ANALYZE_SYSTEM_PROMPT.lower()
        assert "risk" in lower or "unsupported" in lower or "review" in lower

    def test_analyze_prompt_no_secrets(self):
        assert "sk-" not in ANALYZE_SYSTEM_PROMPT
        assert "hunter2" not in ANALYZE_SYSTEM_PROMPT


class TestAnalyzePromptEnrichmentRole:
    """Task 3.1: Prompt instructs LLM to ENRICH, not classify from scratch."""

    def test_prompt_contains_enrich(self):
        lower = ANALYZE_SYSTEM_PROMPT.lower()
        assert "enrich" in lower

    def test_prompt_does_not_say_classify_every_field(self):
        lower = ANALYZE_SYSTEM_PROMPT.lower()
        assert "classify every field" not in lower
        assert "classify all fields" not in lower

    def test_prompt_mentions_baseline(self):
        lower = ANALYZE_SYSTEM_PROMPT.lower()
        assert "baseline" in lower

    def test_prompt_mentions_read_semantic_model(self):
        assert "read_semantic_model" in ANALYZE_SYSTEM_PROMPT

    def test_prompt_instructs_not_reclassify_high_confidence(self):
        lower = ANALYZE_SYSTEM_PROMPT.lower()
        assert (
            "confidence" in lower
            or "high-confidence" in lower
            or "reclassif" in lower
        )

    def test_prompt_mentions_update_semantic_model(self):
        assert "update_semantic_model" in ANALYZE_SYSTEM_PROMPT


class TestGeneratePrompt:
    """Generate prompt covers LookML generation role."""

    def test_generate_prompt_mentions_lookml(self):
        assert "LookML" in GENERATE_SYSTEM_PROMPT

    def test_generate_prompt_mentions_dimensions_or_measures(self):
        lower = GENERATE_SYSTEM_PROMPT.lower()
        assert "dimension" in lower or "measure" in lower

    def test_generate_prompt_mentions_descriptions(self):
        lower = GENERATE_SYSTEM_PROMPT.lower()
        assert "description" in lower or "label" in lower

    def test_generate_prompt_no_secrets(self):
        lower = GENERATE_SYSTEM_PROMPT.lower()
        assert "password" not in lower
        assert "sk-" not in lower


class TestValidatePrompt:
    """Validate prompt covers migration reviewer role."""

    def test_validate_prompt_mentions_validation(self):
        lower = VALIDATE_SYSTEM_PROMPT.lower()
        assert "valid" in lower or "review" in lower or "check" in lower

    def test_validate_prompt_mentions_syntax(self):
        lower = VALIDATE_SYSTEM_PROMPT.lower()
        assert "syntax" in lower or "error" in lower or "lookml" in lower.lower()

    def test_validate_prompt_mentions_feedback(self):
        lower = VALIDATE_SYSTEM_PROMPT.lower()
        assert "feedback" in lower or "refin" in lower or "fix" in lower

    def test_validate_prompt_no_secrets(self):
        lower = VALIDATE_SYSTEM_PROMPT.lower()
        assert "password" not in lower
        assert "sk-" not in lower


class TestDescribePrompt:
    """Describe prompt drives one-line business-intent description generation."""

    def test_get_system_prompt_describe_returns_non_empty(self):
        prompt = get_system_prompt("describe")
        assert isinstance(prompt, str)
        assert len(prompt.strip()) > 50

    def test_describe_prompt_contains_business_intent(self):
        prompt = get_system_prompt("describe")
        assert "business" in prompt.lower() or "business-intent" in prompt.lower()

    def test_describe_prompt_contains_one_line(self):
        prompt = get_system_prompt("describe")
        assert "one-line" in prompt.lower() or "one line" in prompt.lower()

    def test_describe_prompt_no_secrets(self):
        prompt = get_system_prompt("describe")
        assert "sk-" not in prompt
        assert "password" not in prompt.lower()


class TestAnalyzePromptLodInstructions:
    """Task 5.1: analyze prompt contains LOD handling instructions."""

    def test_analyze_prompt_mentions_lod(self):
        assert "LOD" in ANALYZE_SYSTEM_PROMPT

    def test_analyze_prompt_mentions_derived_table(self):
        assert "derived_table" in ANALYZE_SYSTEM_PROMPT

    def test_analyze_prompt_mentions_lod_views_and_relationships(self):
        lower = ANALYZE_SYSTEM_PROMPT.lower()
        assert "view" in lower
        assert "relationship" in lower or "join" in lower

    def test_analyze_prompt_mentions_lod_type(self):
        assert "FIXED" in ANALYZE_SYSTEM_PROMPT or "INCLUDE" in ANALYZE_SYSTEM_PROMPT


class TestGeneratePromptDerivedTableInstructions:
    """Task 6.1: generate prompt contains derived table instructions."""

    def test_generate_prompt_mentions_derived_table_keyword(self):
        assert "derived_table" in GENERATE_SYSTEM_PROMPT

    def test_generate_prompt_mentions_derived_table_phrase(self):
        lower = GENERATE_SYSTEM_PROMPT.lower()
        assert "derived table" in lower

    def test_generate_prompt_mentions_sql_table_name_null(self):
        lower = GENERATE_SYSTEM_PROMPT.lower()
        assert "sql_table_name" in lower or "null" in lower


class TestLookmlReferenceLoaded:
    """Task 2.1: _LOOKML_REFERENCE constant is loaded from lookml-reference.txt."""

    def test_lookml_reference_is_string(self):
        assert isinstance(_LOOKML_REFERENCE, str)

    def test_lookml_reference_is_non_empty(self):
        assert len(_LOOKML_REFERENCE.strip()) > 0, (
            "Expected _LOOKML_REFERENCE to be non-empty; "
            "check that lookml-reference.txt exists in knowledge/lookml/"
        )

    def test_lookml_reference_contains_lookml_content(self):
        assert "LookML" in _LOOKML_REFERENCE or "lookml" in _LOOKML_REFERENCE.lower()


class TestGeneratePromptContainsReference:
    """Task 2.2: get_system_prompt('generate') includes the full LookML reference."""

    def test_generate_prompt_has_reference_section_header(self):
        prompt = get_system_prompt("generate")
        assert "## LookML Complete Reference" in prompt

    def test_generate_prompt_contains_reference_content(self):
        prompt = get_system_prompt("generate")
        assert _LOOKML_REFERENCE in prompt

    def test_generate_prompt_still_has_original_instructions(self):
        prompt = get_system_prompt("generate")
        assert "write_lookml_file" in prompt
        assert "dimension" in prompt.lower()


class TestDashboardEnrichPromptContainsReference:
    """Task 2.3: get_system_prompt('generate_dashboard') includes the full LookML reference."""

    def test_dashboard_enrich_prompt_has_reference_section_header(self):
        prompt = get_system_prompt("generate_dashboard")
        assert "## LookML Complete Reference" in prompt

    def test_dashboard_enrich_prompt_contains_reference_content(self):
        prompt = get_system_prompt("generate_dashboard")
        assert _LOOKML_REFERENCE in prompt

    def test_dashboard_enrich_prompt_still_has_original_instructions(self):
        prompt = get_system_prompt("generate_dashboard")
        assert "write_lookml_file" in prompt
        assert "dashboard" in prompt.lower()


class TestNonGenerationPromptsNoReference:
    """Task 2.4: analyze, validate, ingest, describe prompts do NOT contain the reference."""

    def test_analyze_prompt_no_reference_header(self):
        assert "## LookML Complete Reference" not in get_system_prompt(
            "analyze")

    def test_validate_prompt_no_reference_header(self):
        assert "## LookML Complete Reference" not in get_system_prompt(
            "validate")

    def test_ingest_prompt_no_reference_header(self):
        assert "## LookML Complete Reference" not in get_system_prompt(
            "ingest")

    def test_describe_prompt_no_reference_header(self):
        assert "## LookML Complete Reference" not in get_system_prompt(
            "describe")
