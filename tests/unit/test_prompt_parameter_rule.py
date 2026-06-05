"""Tests for BUG-005: GENERATE_SYSTEM_PROMPT must contain parameter-only view rule.

Task 1.5 — must FAIL before implementation (RED phase).
"""
from tableau_migrate.agent.prompts import GENERATE_SYSTEM_PROMPT


class TestGeneratePromptParameterRule:
    def test_generate_prompt_contains_parameter_only_rule(self):
        """Prompt must explicitly instruct the LLM about parameter-only views."""
        assert "is_parameter" in GENERATE_SYSTEM_PROMPT, (
            "GENERATE_SYSTEM_PROMPT must mention 'is_parameter' in a rule "
            "about parameter-only views"
        )
        assert "parameter:" in GENERATE_SYSTEM_PROMPT, (
            "GENERATE_SYSTEM_PROMPT must show the 'parameter:' LookML block type"
        )
        assert "sql_table_name" in GENERATE_SYSTEM_PROMPT, (
            "GENERATE_SYSTEM_PROMPT must reference 'sql_table_name' in the "
            "parameter-only view rule"
        )
