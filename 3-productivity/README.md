# 3. Productivity — AI-Assisted Summary, Email & Slide Outline

## 1. AI-Made Summary (Meeting `MTG001` — Development Team)
> **AI Output:**
> - Product walked the Development Team through the revised mobile dashboard scope and identified loading delay as the top customer-facing issue.
> - **Committed Action:** `Zoya Bhat` will profile dashboard queries and share findings by `2026-12-08` (**High priority**).
> - Earlier requests for a separate slide deck were cancelled, exploratory automation remarks had no owner, and two open questions remain unassigned (regional training sessions and exception-list approval).

- **What I Verified:** Cross-checked directly against raw `notes` and `attendees` (`Zoya Bhat;Ritvik Mehta;Inaya Reddy;Mira Rao`) in `data/meeting_notes.csv`: confirmed `Vikram Sood` was excluded (non-attendee), the cancelled slide deck was not listed as active work, and `2026-12-08` matched the exact date in the notes.

---

## 2. AI-Made Email (Customer Support Policy-Compliant Reply)
> **Subject:** Update on Your Order #4582
>
> **AI Output:**  
> Hi [Customer Name],  
> Thank you for reaching out, and I sincerely apologize for the 5-day delay on your paid order `#4582`. I completely understand your frustration and have escalated your shipment with our logistics team for priority tracking today. Please note that under our company policy, refund requests are eligible within 7 days of purchase, so I have also shared your order status directly so we can resolve this promptly. Let me know if you prefer expedited delivery updates or would like our support lead to review your case.

- **What I Verified:** Verified against [`Audit__Support_Desk_Prompt_Comparison.pdf`](../1-prompt-templates/Audit__Support_Desk_Prompt_Comparison.pdf): confirmed calm 4-line empathy structure, accurate order reference (`#4582`), adherence to the 7-day refund policy constraint, and that **no real customer PII** (credit card numbers, phone numbers, or home addresses) was pasted into any AI tool.

---

## 3. AI-Made Slide Outline (Project Presentation — 6 Slides)
> **AI Output:**
> 1. **Title & Problem:** *Meeting Notes Action Item Extractor (AI-34)* — Why messy cross-team notes cause missed owners and ambiguous deadlines.
> 2. **Dataset & Scope:** 100 synthetic meetings (`MTG001`–`MTG100`) across 8 teams with 5 required CSV columns.
> 3. **System Architecture:** Streamlit UI + Pandas deterministic analytics + row-scoped Groq API (`openai/gpt-oss-20b`).
> 4. **Anti-Hallucination Guardrails:** `validate_owner()` against `attendees`, `validate_due_date()` rejecting relative dates, and raw JSON validation.
> 5. **Testing & Iteration:** 10/10 guardrail passes; tightening Rule 6 improved `open_questions` precision from 7/10 to 9/10 (with an honest `MTG010` recall trade-off).
> 6. **Live Demo & Future Scope:** Live app at `https://miniproject44611031.streamlit.app/`, CSV export, and future Jira/Notion/audio integrations.

- **What I Verified:** Checked every statistic and symbol name against `app.py`, `test-log.md`, and `data/meeting_notes.csv` (100 records, 8 teams, `openai/gpt-oss-20b`, live URL) so no numbers or capabilities were exaggerated.
