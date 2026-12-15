# 2. AI Coding — Code Written by AI, Bug Found & Fix

## Code Written by AI
While building the **Meeting Notes Action Item Extractor** ([`app.py`](../4-ai-mini-project/app.py)), AI-assisted Python code was used to parse JSON responses from the Groq LLM (`openai/gpt-oss-20b`) and extract structured tasks (`owner`, `due_date`, `priority`, `status`).

## Bugs / Failures Found & Fixed

### Bug 1: LLM Returning Markdown Fences & Vague Deadlines / Non-Attendee Owners
- **How I Found It:** When testing real rows from `data/meeting_notes.csv` (`MTG001`, `MTG002`, `MTG005`, `MTG010`), two issues appeared:
  1. LLMs occasionally wrapped JSON responses in markdown code fences (```` ```json ... ``` ````), causing `json.loads()` to raise `JSONDecodeError`.
  2. Even with prompt instructions, relative deadlines like `"by tomorrow"` or `"by next Friday"` and external names mentioned in notes (like `"Vikram Sood"`) risked slipping into the action tracker if relied on solely via prompting.
- **Fix Applied (Deterministic Python Validation in `app.py`):**
  1. Added `parse_llm_json()` to strip optional ```` ```json ```` fences and extract the JSON object safely before `json.loads()`.
  2. Added `validate_owner()` to verify every owner against the row's semicolon-separated `attendees` list (falling back to `"Unassigned"`).
  3. Added `validate_due_date()` to reject relative phrases (`RELATIVE_DATE_TERMS` such as `"next"`, `"tomorrow"`, `"within"`, `"before"`, `"tbd"`) and enforce `datetime.strptime()` against explicit calendar formats (`YYYY-MM-DD`), falling back to `"Not stated"`.

```python
def validate_due_date(raw_date: object) -> str:
    """Validate that due_date is a real explicit calendar date; otherwise 'Not stated'."""
    if raw_date is None:
        return "Not stated"
    text = str(raw_date).strip()
    if not text or any(term in text.lower() for term in RELATIVE_DATE_TERMS):
        return "Not stated"
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return "Not stated"
```

- **Verification Result:** After applying these Python guardrails, all **5 deterministic unit checks** and **10/10 meeting test cases** passed JSON parsing, attendee grounding, and real-date validation.
