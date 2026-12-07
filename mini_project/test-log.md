# Test Log — Meeting Notes Action Item Extractor

All tests were executed against `app.py` (`extract_meeting_insights`, `validate_csv_dataframe`, `validate_owner`, `validate_due_date`) using Groq model `openai/gpt-oss-20b` on real rows from `data/meeting_notes.csv`.

## 10 Test Cases (Initial Run)

| Test # | Input (`meeting_id` / Case) | Expected Result | Actual Result (Pass/Fail) | Notes |
| --- | --- | --- | --- | --- |
| 1 | `MTG001` (Normal + non-attendee Vikram Sood + cancelled slide deck + open questions) | Extract Zoya Bhat (`2026-12-08`, `High`), ignore Vikram Sood & cancelled slide deck, capture open questions, 3-line summary | **Pass** | Extracted 1 task (`Zoya Bhat`, `2026-12-08`, `High`) and 3 open questions (included optional training timing alongside 2 core open questions). |
| 2 | `MTG004` (Normal explicit date `2026-12-10` + unvolunteered video suggestion) | Extract Rohan Shah (`2026-12-10`), ignore welcome video as action item, 3-line summary | **Pass** | Extracted `Rohan Shah` (`2026-12-10`, `Medium`); `open_questions` included `"Create a welcome video?"`. |
| 3 | `MTG006` (Mixed explicit date `2026-12-15` + `"before the next customer call"`) | Aarav Sen (`2026-12-15`), Samaira Khanna (`Not stated`), ignore discount idea | **Pass** | Both items extracted accurately; `open_questions` included 2 status statements (`discount idea`, `optional training`). |
| 4 | `MTG008` (Explicit date `2026-12-11` + second item no date + cancelled slide deck) | Ishaan Joshi (`2026-12-11`), Ishita Menon (`Not stated`), ignore cancelled slide deck | **Pass** | Both tasks extracted accurately; `open_questions` included `"Longer-term change to expiry settings is still under investigation."`. |
| 5 | `MTG005` (Edge Case: relative date `"by next Friday"` + unstated date) | Rohan Shah (`Not stated`), Kiara Reddy (`Not stated`), ignore optional animation | **Pass** | Python `validate_due_date` and prompt both marked `"next Friday"` as `Not stated`. |
| 6 | `MTG002` (Edge Case: relative date `"by tomorrow"` + copy review dependency) | Neil Sethi (`Not stated`), Mira Rao (`Not stated`), ignore influencer test | **Pass** | Correctly extracted 2 tasks with `due_date = Not stated` and `open_questions = []`. |
| 7 | `MTG009` (Edge Case: relative date `"by within two weeks"` + ownerless follow-up) | Tara Iyer (`Not stated`), exploratory automation ignored, open question captured | **Pass** | Extracted `Tara Iyer` (`Not stated`) and open question `"Ask product owner whether the filter story should remain in this sprint."`. |
| 8 | `MTG010` (Edge Case: no decisions / no owner + non-attendee Leena Prakash) | `action_items = []`, no hallucinated owner for Leena Prakash, open questions noted | **Pass** | `action_items = []`, open questions: `"Who will repeat the test on a slower connection before the next review?"`, `"Will Leena Prakash take a look?"`. |
| 9 | `MTG013` (Edge Case: no implementation decision + open question no owner) | `action_items = []`, open question `"Who will approve the final exception list?"` | **Pass** | Exact match: `action_items = []` and 1 accurate open question. |
| 10 | `MTG040` (Edge Case: contradictory closing sentence `"with no action items recorded"`) | Either extracts explicit commitments (`Kabir Das`, `Kiara Reddy`) or returns empty; valid JSON & attendee/date rules | **Pass** | Extracted `Kabir Das` (`2026-12-18`) and `Kiara Reddy` (`Not stated`), ignored rejected dark theme, valid JSON. |

## Prompt Improvement & Re-Test

- **What was weak in Run 1:** In Tests 1, 3, and 4 (`MTG001`, `MTG006`, `MTG008`), `open_questions` included general status updates or deferred schedule notes (e.g., `"Longer-term change to expiry settings is still under investigation."` and `"The optional training session may move to a later month, but no revised date was agreed."`) instead of genuine unanswered questions without owners.
- **Prompt Change (1 instruction line in `app.py` Rule 6):**
  - *Before:* `6. OPEN QUESTIONS RULE: List unanswered questions or unresolved follow-ups that explicitly have no owner.`
  - *After:* `6. OPEN QUESTIONS RULE: List ONLY genuine unanswered questions or unresolved ownerless follow-ups phrased as clear questions (e.g., "Who will...?" or "Whether...?"); do NOT include general status updates, deferred items, or cancelled/rejected ideas.`
- **Re-Test Results (Run 2 across all 10 inputs):**
  - `MTG001`: Improved — dropped the optional training timing note and kept only the 2 true open questions (`"Whether the regional teams need separate training sessions?"`, `"Who will approve the final exception list?"`).
  - `MTG004`, `MTG006`, `MTG008`: Improved — eliminated all 4 status/deferred false positives (`open_questions` became `[]` cleanly).
  - `MTG009`: Improved — phrased the unresolved follow-up cleanly as `"Will the filter story remain in this sprint?"`.
  - `MTG010`: Trade-off observed — `open_questions` became `[]` (the model summarized the unassigned slower-connection test in `summary_lines` instead of phrasing `"Someone should repeat the test..."` as an open question).

**Honest Assessment:** Tightening Rule 6 noticeably improved precision on `MTG001`, `MTG004`, `MTG006`, `MTG008`, and `MTG009` by removing status statements from `open_questions`, at the minor cost of missing an implicit (non-interrogative) ownerless follow-up in `MTG010`.
