# Meeting Notes Action Item Extractor (AI-34)

A full-stack Streamlit + Pandas + Groq AI web application that converts raw meeting notes from multiple teams into a validated, filterable action-item tracker with 3-line meeting summaries and ownerless open-question detection.

## Problem and Dataset Source

Project teams often record messy meeting notes containing confirmed commitments, cancelled tasks, exploratory ideas, non-attendee mentions, and vague deadlines (such as *"next Friday"* or *"by tomorrow"*). Manually reading across teams to track owners, deadlines, and unresolved questions is error-prone.

- **Dataset File:** `data/meeting_notes.csv` (100 synthetic meeting records, `MTG001`–`MTG100`)
- **Required Columns:** `meeting_id`, `meeting_date`, `team`, `attendees` (semicolon-separated), `notes`
- **Source:** Synthetic placement training dataset (`meeting_notes.csv`, containing no real personal or confidential data)

## AI Workflow and Prompts

1. **CSV Upload & Validation (Pandas):** `st.file_uploader` (with an optional toggle for `data/meeting_notes.csv`) loads the CSV, verifies all 5 required columns and non-empty rows, and previews the dataset via `st.dataframe`.
2. **Analytics & Pre-Filtering (Pandas):** Meetings per team, total counts, team filters, and date-range filters are computed deterministically with Pandas before any AI call.
3. **Row-Scoped Extraction (Groq API):** Each selected meeting row is sent **individually** (only its own `meeting_id`, `meeting_date`, `team`, `attendees`, `notes`—never the whole CSV) to Groq to return strict JSON with:
   - `summary_lines`: 3 concise summary lines
   - `action_items`: list of `{ task, owner, due_date, priority }`
   - `open_questions`: unanswered questions with no owner
4. **Python Rule Validation (Anti-Hallucination):**
   - `validate_owner()`: Verifies `owner` matches a listed attendee in the `attendees` column (case-insensitive exact match); otherwise marks `'Unassigned'`.
   - `validate_due_date()`: Verifies `due_date` is an explicit real calendar date (`YYYY-MM-DD`, etc.) and rejects relative/vague deadlines (`next Friday`, `by tomorrow`, `within two weeks`); otherwise marks `'Not stated'`.
5. **Combined Tracker & Export:** Combines validated items into one Pandas DataFrame with owner and due-date filters and CSV download (`action_item_tracker.csv`).

All prompts are documented in [`prompts/prompts.md`](prompts/prompts.md).

## Model Name Used

- **Provider:** Groq API (`groq` Python SDK)
- **Model:** `openai/gpt-oss-20b`
- **Key Management:** Read securely from `st.secrets["GROQ_API_KEY"]` or environment variable `GROQ_API_KEY` (`.env` / Streamlit Cloud App Secrets). No key is hardcoded or committed.

## Test Results (Pass / Fail)

Tested 10 representative rows from `data/meeting_notes.csv` (normal cases + edge cases including relative dates, non-attendees, cancelled work, and no-decision meetings) in [`test-log.md`](test-log.md):

- **Initial Run:** 10 / 10 passed JSON validity, owner validation, and real-date validation (`MTG001`, `MTG002`, `MTG004`, `MTG005`, `MTG006`, `MTG008`, `MTG009`, `MTG010`, `MTG013`, `MTG040`).
- **Deterministic Python Unit Checks:** Empty CSV, missing columns, attendee matching, relative date rejection, and fenced-JSON stripping all passed.

## Improvement and Re-test

- **What was changed:** Tightened **Rule 6 (`OPEN QUESTIONS RULE`)** in `app.py` to instruct the model to list only genuine unanswered questions or unresolved ownerless follow-ups phrased as clear questions, excluding general status updates, deferred items, or rejected ideas.
- **Re-test outcome:** Re-ran all 10 test cases. Precision clearly improved on `MTG001`, `MTG004`, `MTG006`, `MTG008`, and `MTG009` by eliminating status-update false positives from `open_questions`, with one honest trade-off on `MTG010` where an implicit ownerless follow-up was summarized rather than listed in `open_questions`. Full details are in [`test-log.md`](test-log.md).

## Responsible AI Checks

- **Strict Attendee Grounding:** Owners not listed in `attendees` (e.g., external names like `Vikram Sood` or `Leena Prakash`) are automatically marked `'Unassigned'`.
- **Strict Real-Date Validation:** Relative or vague dates (`next Friday`, `tomorrow`, `within two weeks`, `before the next review`) are automatically marked `'Not stated'`.
- **No LLM Math or Counting:** All counts, team breakdowns, totals, and filters are computed strictly with Pandas.
- **Data Privacy:** Only synthetic dataset records are included; no real personal or confidential data is used, and `.streamlit/secrets.toml` / `.env` are excluded via `.gitignore`.
- **Human Verification:** 10 extracted outputs were cross-checked directly against the raw `notes` text (see [`test-log.md`](test-log.md)).

## Live App Link

- **GitHub Repository:** https://github.com/Rohaanb7/MY_AI_Portfolio_44611031/tree/main/mini_project
- **Local Run:** `python -m streamlit run app.py`
- **Live Streamlit Cloud URL:** *Pending Streamlit Community Cloud deployment* (update this link after completing Step 3 & Step 4 of the deployment guide).
