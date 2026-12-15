# Meeting Notes Action Item Extractor (AI-34)

**Deliverable:** Individual AI Mini-Project  
**Live Streamlit App:** https://miniproject44611031.streamlit.app/  
**GitHub Repository:** https://github.com/Rohaanb7/MY_AI_Portfolio_44611031/tree/main/4-ai-mini-project  

---

## 1. Problem

Project teams record unstructured multi-team meeting notes containing cancelled tasks, non-attendee mentions, and vague deadlines, making manual action-item tracking slow and prone to missed commitments or hallucinated owners and dates.

---

## 2. Solution (Workflow, Prompts & Implementation)

This application combines **deterministic Pandas analytics**, **row-scoped Groq AI extraction (`openai/gpt-oss-20b`)**, and **strict Python validation rules** inside a Streamlit web interface:

1. **CSV Upload & Schema Validation (`validate_csv_dataframe` in `app.py`):**
   - Loads an uploaded `.csv` via `st.file_uploader` or the built-in sample dataset (`data/meeting_notes.csv`).
   - Verifies non-empty rows and all 5 required columns: `meeting_id`, `meeting_date`, `team`, `attendees`, `notes`.
2. **Deterministic Analytics & Pre-Filtering (Pandas):**
   - Computes total meetings, total teams, filtered counts, and a meetings-per-team breakdown/bar chart strictly with Pandas (no LLM math).
   - Filters records by `team` and `meeting_date` range before any AI call.
3. **Row-Scoped AI Extraction (`extract_meeting_insights` in `app.py`):**
   - Sends **one meeting row at a time** (never the entire CSV) to Groq model `openai/gpt-oss-20b` (`temperature=0.1`, `max_tokens=1024`).
   - Returns strict JSON with `summary_lines` (3 lines), `action_items` (`task`, `owner`, `due_date`, `priority`), and `open_questions` (ownerless unresolved questions).
4. **Python Anti-Hallucination Validation (`app.py`):**
   - `parse_llm_json()`: Strips optional markdown code fences and parses valid JSON.
   - `validate_owner()`: Requires `owner` to match a listed name in the row's semicolon-separated `attendees` column (case-insensitive exact match); otherwise marks `'Unassigned'` and sets `status = 'Needs Owner'`.
   - `validate_due_date()`: Rejects relative/vague deadlines (`next`, `tomorrow`, `within`, `before`, `review`, `tbd`, etc.) and parses only explicit calendar dates into `YYYY-MM-DD`; otherwise marks `'Not stated'`.
   - `normalize_priority()` & `normalize_summary_lines()`: Enforces `High | Medium | Low` and exactly 3 concise summary lines.
5. **Combined Tracker & CSV Export:**
   - Merges all validated items into a single Pandas DataFrame with owner and due-date filters, summary metrics, per-meeting expandable cards, and one-click CSV export (`action_item_tracker.csv`).

All system and user prompt templates are documented in [`prompts/prompts.md`](prompts/prompts.md).

---

## 3. Working Demo (Live App & Sample Input / Output)

- **Live Deployed App:** https://miniproject44611031.streamlit.app/
- **Local Run Command:** `python -m streamlit run app.py`
- **Dataset:** [`data/meeting_notes.csv`](data/meeting_notes.csv) — 100 synthetic meeting records (`MTG001`–`MTG100`, `2026-01-01` to `2026-12-27`) across 8 teams.

### Sample Input (`MTG001` from `data/meeting_notes.csv`)

- **meeting_id:** `MTG001`
- **meeting_date:** `2026-01-01`
- **team:** `Development Team`
- **attendees:** `Zoya Bhat;Ritvik Mehta;Inaya Reddy;Mira Rao`
- **notes:** *"Priya from product walked everyone through the revised scope for the mobile dashboard. The team agreed that the loading delay is the most visible issue for customers. Zoya Bhat will profile the dashboard queries and share a short findings note by 2026-12-08. The smaller icon changes were discussed but nobody committed to taking them. The open question is whether the regional teams need separate training sessions; it remains unanswered. This is high priority because it blocks the release. The rest of the meeting was a status exchange; no decisions or follow-up commitments were made. The notes mention that Vikram Sood from the external operations group could take a look, but Vikram Sood was not present and no assignment was confirmed. The team explicitly cancelled the earlier request to prepare a separate slide deck; it should not be treated as active work. Someone said, 'We could probably automate this later,' but the comment was exploratory and nobody committed to it. A question remains about who will approve the final exception list; no owner was identified. The team mentioned that the optional training session may move to a later month, but no revised date was agreed."*

### Sample Validated Output (`MTG001`)

- **3-Line Summary:** Concise summary covering the mobile dashboard loading delay, Zoya Bhat's query profiling task, and unresolved training/exception-list questions.
- **Validated Action Items:**
  - `task`: Profile the dashboard queries and share a short findings note | `owner`: `Zoya Bhat` | `due_date`: `2026-12-08` | `priority`: `High` | `status`: `Open`
  - *(Cancelled slide deck, exploratory automation remark, and non-attendee `Vikram Sood` are excluded.)*
- **Open Questions (No Owner):**
  - `Whether the regional teams need separate training sessions?`
  - `Who will approve the final exception list?`

---

## 4. Testing (Multiple Inputs, Pass/Fail Counts & Failure Observations)

Tested against **10 representative rows** from `data/meeting_notes.csv` (`MTG001`, `MTG002`, `MTG004`, `MTG005`, `MTG006`, `MTG008`, `MTG009`, `MTG010`, `MTG013`, `MTG040`) plus deterministic Python unit checks (`validate_csv_dataframe`, `validate_owner`, `validate_due_date`, `parse_llm_json`):

- **Run 1 (Initial Prompt):**
  - **Schema, Owner & Date Guardrails:** **10 / 10 passed** (0 failures).
  - **End-to-End Precision (including `open_questions`):** **7 / 10 clean passes**, **3 precision issues** (`MTG001`, `MTG006`, `MTG008`) where `open_questions` included status updates or deferred schedule notes instead of genuine ownerless questions.
- **Run 2 (After Rule 6 Refinement):**
  - **Schema, Owner & Date Guardrails:** **10 / 10 passed** (0 failures).
  - **End-to-End Precision:** **9 / 10 clean passes**, **1 honest recall miss** (`MTG010`) where an implicit non-question follow-up (*"Someone should repeat the test..."*) was captured in `summary_lines` instead of `open_questions`.
- **Deterministic Python Unit Checks:** **Passed** (empty CSV, missing columns, attendee lookup, relative-date rejection, and markdown-fence JSON stripping).

Full case-by-case observations are recorded in [`test-log.md`](test-log.md).

---

## 5. Improvement (Change Made, Re-Test & Honest Result)

- **Change Made:** Tightened **Rule 6 (`OPEN QUESTIONS RULE`)** in `app.py` to instruct the model to list *only* genuine unanswered questions or unresolved ownerless follow-ups phrased as clear questions (e.g., `"Who will...?"` or `"Whether...?"`), excluding general status updates, deferred items, or rejected ideas.
- **Re-Test Outcome:** Re-ran all 10 cases. Precision improved on `MTG001`, `MTG004`, `MTG006`, `MTG008`, and `MTG009` by eliminating all status-update false positives from `open_questions`, with one honest trade-off on `MTG010` where the implicit non-interrogative follow-up moved into `summary_lines` instead of `open_questions`.

---

## 6. Responsible AI Checks

- **Owner Hallucination Prevention:** `validate_owner()` rejects names not present in each meeting's `attendees` list (e.g., external names like `Vikram Sood` or `Leena Prakash`) and assigns `'Unassigned'`.
- **Date Hallucination Prevention:** `validate_due_date()` rejects relative/vague deadlines (`"by tomorrow"`, `"by next Friday"`, `"within two weeks"`, `"before the next review"`) and sets them to `'Not stated'`.
- **No LLM Math or Counting:** All totals, team breakdowns, KPI counts, and filters are computed deterministically with Pandas.
- **Data Privacy & Secret Safety:** Uses synthetic dataset records (`data/meeting_notes.csv`) with no personal/confidential data; `GROQ_API_KEY` is loaded from `st.secrets` or environment variables (`.streamlit/secrets.toml` and `.env` are excluded via `.gitignore`).
- **Human Verification:** All 10 test outputs in [`test-log.md`](test-log.md) were manually verified against the raw `notes` text.

---

## Project Files

- [`app.py`](app.py) — Streamlit application, Groq extraction call, and Python validation rules
- [`prompts/prompts.md`](prompts/prompts.md) — System prompt, user prompt template, and Rule 6 change log
- [`test-log.md`](test-log.md) — 10-case test matrix, Run 1 vs. Run 2 comparison, and honest evaluation
- [`data/meeting_notes.csv`](data/meeting_notes.csv) — 100 synthetic meeting records
- [`requirements.txt`](requirements.txt) — Python dependencies (`streamlit`, `pandas`, `groq`, `python-dotenv`)
- [`.env.example`](.env.example) & [`.gitignore`](.gitignore) — Safe environment template and secret exclusions
