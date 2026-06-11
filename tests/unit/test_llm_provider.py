"""RED tests for OpenAI provider integration (tasks 11.1-11.11)."""

import pytest


# ---------------------------------------------------------------------------
# 11.1  LLMProvider protocol + OpenAIProvider is the only impl for openai config
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_openai_provider_is_returned_for_openai_config():
    """11.1 get_llm_provider('openai') returns an OpenAIProvider instance."""
    from tableau_migrate.llm.provider import get_llm_provider, OpenAIProvider

    provider = get_llm_provider("openai", api_key="sk-test")
    assert isinstance(provider, OpenAIProvider)


@pytest.mark.unit
def test_unknown_provider_raises():
    """11.1 Requesting an unknown provider raises ValueError."""
    from tableau_migrate.llm.provider import get_llm_provider

    with pytest.raises(ValueError, match="unknown"):
        get_llm_provider("unknown_llm", api_key="x")


@pytest.mark.unit
def test_anthropic_provider_raises_not_implemented():
    """11.1b get_llm_provider('anthropic') raises NotImplementedError (forward compat)."""
    from tableau_migrate.llm.provider import get_llm_provider

    with pytest.raises(NotImplementedError):
        get_llm_provider("anthropic", api_key="sk-ant-test")


# ---------------------------------------------------------------------------
# 11.2  LLM call uses temperature=0 by default
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_openai_call_uses_temperature_zero(monkeypatch):
    """11.2 OpenAIProvider passes temperature=0 to the SDK by default."""
    from tableau_migrate.llm.provider import OpenAIProvider

    calls = []

    class FakeCompletions:
        def create(self, **kwargs):
            calls.append(kwargs)

            class FakeChoice:
                class message:
                    content = '{"category": "measure", "confidence": 0.9, "reason": "test"}'

            class FakeResponse:
                choices = [FakeChoice()]
            return FakeResponse()

    class FakeClient:
        class chat:
            completions = FakeCompletions()

    provider = OpenAIProvider(api_key="sk-test", _client=FakeClient())
    provider.classify_field(
        {"name": "sales", "datatype": "real", "role": "measure"})

    assert len(calls) == 1
    assert calls[0].get("temperature") == 0


# ---------------------------------------------------------------------------
# 11.3  API key read from env; never appears in output
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_api_key_never_in_prompt(monkeypatch):
    """11.3 The API key is never included in the prompt sent to OpenAI."""
    monkeypatch.setenv("OPENAI_API_KEY", "sk-supersecret-key")

    from tableau_migrate.llm.provider import OpenAIProvider

    prompts = []

    class FakeCompletions:
        def create(self, **kwargs):
            prompts.append(kwargs)

            class FakeChoice:
                class message:
                    content = '{"category": "measure", "confidence": 0.9, "reason": "ok"}'

            class FakeResponse:
                choices = [FakeChoice()]
            return FakeResponse()

    class FakeClient:
        class chat:
            completions = FakeCompletions()

    provider = OpenAIProvider(
        api_key="sk-supersecret-key", _client=FakeClient())
    provider.classify_field({"name": "sales", "datatype": "real"})

    for call in prompts:
        for msg in call.get("messages", []):
            assert "sk-supersecret-key" not in str(msg.get("content", ""))


# ---------------------------------------------------------------------------
# 11.4  Sensitive fields stripped before LLM call
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_sensitive_fields_stripped_before_llm_call():
    """11.4 Passwords, hostnames, server fields are redacted from prompts."""
    from tableau_migrate.llm.redactor import redact_sensitive

    context = {
        "name": "sales",
        "formula": "SUM([Sales])",
        "server": "db.internal.corp.com",
        "password": "hunter2",
        "connection_string": "postgresql://user:pass@host/db",
        "user": "admin",
    }
    redacted = redact_sensitive(context)

    assert redacted["name"] == "sales"
    assert redacted["formula"] == "SUM([Sales])"
    assert "[REDACTED]" in str(redacted.get("server", ""))
    assert "[REDACTED]" in str(redacted.get("password", ""))
    assert "[REDACTED]" in str(redacted.get("connection_string", ""))
    assert "[REDACTED]" in str(redacted.get("user", ""))


# ---------------------------------------------------------------------------
# 11.5  Allowlist: unknown fields dropped from prompts
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_allowlist_drops_unknown_fields():
    """11.5 Only allowlisted fields appear in prompts; extras are dropped."""
    from tableau_migrate.llm.redactor import apply_field_allowlist

    allowed = {"name", "formula", "datatype", "role"}
    context = {
        "name": "profit_ratio",
        "formula": "SUM([Profit])/SUM([Sales])",
        "datatype": "real",
        "role": "measure",
        "server": "db.internal",  # not allowed
        "extra_field": "should_be_gone",
    }
    filtered = apply_field_allowlist(context, allowed)

    assert set(filtered.keys()) == {"name", "formula", "datatype", "role"}
    assert "server" not in filtered
    assert "extra_field" not in filtered


# ---------------------------------------------------------------------------
# 11.6  Every LLM call appends an LLMAuditRecord with required fields
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_llm_call_appends_audit_record(monkeypatch):
    """11.6 Each LLM call produces an LLMAuditRecord with all required fields."""
    from tableau_migrate.llm.provider import OpenAIProvider
    from tableau_migrate.llm.audit import LLMAuditRecord

    audit_log = []

    class FakeCompletions:
        def create(self, **kwargs):
            class FakeChoice:
                class message:
                    content = (
                        '{"category": "measure", "confidence": 0.9, '
                        '"reason": "numeric measure"}'
                    )

            class FakeResponse:
                choices = [FakeChoice()]
            return FakeResponse()

    class FakeClient:
        class chat:
            completions = FakeCompletions()

    provider = OpenAIProvider(
        api_key="sk-test",
        _client=FakeClient(),
        _audit_log=audit_log,
    )
    provider.classify_field(
        {"name": "sales", "datatype": "real", "role": "measure"})

    assert len(audit_log) == 1
    record = audit_log[0]
    assert isinstance(record, LLMAuditRecord)
    assert record.provider == "openai"
    assert record.model
    assert record.input_summary
    assert record.output_summary
    assert record.decision
    assert 0.0 <= record.confidence <= 1.0
    assert record.reason


# ---------------------------------------------------------------------------
# 11.7  Audit records contain no secrets
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_audit_records_contain_no_secrets(monkeypatch):
    """11.7 LLMAuditRecords never contain secrets like API keys or passwords."""
    from tableau_migrate.llm.provider import OpenAIProvider

    audit_log = []

    class FakeCompletions:
        def create(self, **kwargs):
            class FakeChoice:
                class message:
                    content = (
                        '{"category": "dimension", "confidence": 0.85, '
                        '"reason": "string dimension"}'
                    )

            class FakeResponse:
                choices = [FakeChoice()]
            return FakeResponse()

    class FakeClient:
        class chat:
            completions = FakeCompletions()

    provider = OpenAIProvider(
        api_key="sk-should-not-appear",
        _client=FakeClient(),
        _audit_log=audit_log,
    )
    provider.classify_field({
        "name": "category",
        "datatype": "string",
        "server": "db.corp.internal",
    })

    assert len(audit_log) == 1
    record = audit_log[0]
    record_str = str(record.model_dump())
    assert "sk-should-not-appear" not in record_str
    assert "db.corp.internal" not in record_str


# ---------------------------------------------------------------------------
# 11.8  Unparseable LLM output → needs_human_review + warning
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_unparseable_llm_output_falls_back_to_needs_human_review():
    """11.8 Unparseable LLM JSON → needs_human_review with warning."""
    from tableau_migrate.llm.provider import OpenAIProvider

    class FakeCompletions:
        def create(self, **kwargs):
            class FakeChoice:
                class message:
                    content = "this is not json at all <<<>>>"

            class FakeResponse:
                choices = [FakeChoice()]
            return FakeResponse()

    class FakeClient:
        class chat:
            completions = FakeCompletions()

    provider = OpenAIProvider(api_key="sk-test", _client=FakeClient())
    result = provider.classify_field({"name": "calc", "formula": "ATTR([X])"})

    assert result["category"] == "needs_human_review"
    assert result.get("warning") is not None


# ---------------------------------------------------------------------------
# 11.9  Timeouts trigger up to max_retries retries
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_timeout_triggers_retries():
    """11.9 Transient errors trigger up to max_retries retries."""
    from tableau_migrate.llm.provider import OpenAIProvider

    call_count = [0]

    class FakeCompletions:
        def create(self, **kwargs):
            call_count[0] += 1
            raise TimeoutError("simulated timeout")

    class FakeClient:
        class chat:
            completions = FakeCompletions()

    provider = OpenAIProvider(
        api_key="sk-test",
        _client=FakeClient(),
        max_retries=3,
        _sleep_fn=lambda _: None,
    )
    result = provider.classify_field({"name": "x"})

    assert call_count[0] == 3
    assert result["category"] == "needs_human_review"


# ---------------------------------------------------------------------------
# 11.10  Retry exhaustion records warning and marks needs_human_review
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_retry_exhaustion_records_warning():
    """11.10 After exhausting retries, result is needs_human_review with warning."""
    from tableau_migrate.llm.provider import OpenAIProvider

    class FakeCompletions:
        def create(self, **kwargs):
            raise TimeoutError("always times out")

    class FakeClient:
        class chat:
            completions = FakeCompletions()

    provider = OpenAIProvider(
        api_key="sk-test",
        _client=FakeClient(),
        max_retries=2,
        _sleep_fn=lambda _: None,
    )
    result = provider.classify_field({"name": "x"})

    assert result["category"] == "needs_human_review"
    assert result.get("warning") is not None
    assert "retry" in result["warning"].lower(
    ) or "timeout" in result["warning"].lower()


# ---------------------------------------------------------------------------
# 11.11  LLM-suggested SQL must pass validator before LookML emission
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_llm_suggested_sql_must_pass_validator(monkeypatch):
    """11.11 LLM SQL candidate that fails validation is not emitted as LookML."""
    import tableau_migrate.calculations.translator as translator_module

    class BadSQLProvider:
        def suggest_translation(self, formula):
            return {"sql": "SELECT * INVALID <<<>>>", "confidence": 0.9}

    monkeypatch.setattr(translator_module, "_llm_provider", BadSQLProvider())

    from tableau_migrate.calculations.translator import translate_formula

    result = translate_formula("[Sales] * [Quantity]", llm_enabled=True)
    # The LLM will only be tried as fallback; since the formula is row arithmetic
    # it succeeds deterministically, so we explicitly test with ambiguous formula
    ambiguous = "ATTR([Sales])"
    result = translate_formula(ambiguous, llm_enabled=True)

    assert result.status == "needs_human_review"
    assert result.sql_candidate is None
