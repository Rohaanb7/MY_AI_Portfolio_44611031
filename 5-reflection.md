# 5. Reflection — Generative AI Module

## What AI Did Well
- **Rapid Prototyping & Decomposition:** Breaking the mini-project into focused prompts (problem framing, synthetic dataset generation, architecture planning, and strict JSON extraction) accelerated building a complete Streamlit + Pandas + Groq application.
- **Structured Extraction on Clear Commitments:** When given a strict JSON schema and explicit examples, `openai/gpt-oss-20b` accurately separated committed tasks from cancelled items (e.g., cancelled slide decks) and exploratory remarks (`"We could probably automate this later"`).
- **Iterative Tone & Policy Consistency:** In support-desk testing, AI tools consistently enforced policy constraints (such as the 7-day refund rule) even under prompt-injection attempts.

## Where AI Failed
- **Citation Fabrication (Hallucination):** When asked for IEEE papers without web grounding (`HALLUCINATION.pdf`), standard LLMs risked generating plausible-sounding but unverified citations unless verified via DOI / IEEE Xplore or source-grounded search.
- **Over-Inclusion in Open Questions (Run 1):** Under the initial Rule 6 wording, the model included general status updates and deferred schedule notes in `open_questions` on `MTG001`, `MTG006`, and `MTG008`.
- **Precision vs. Recall Trade-Off (Run 2):** Tightening Rule 6 to require clear question phrasing removed all status-update false positives, but caused an honest recall miss on `MTG010` where an implicit follow-up (`"Someone should repeat the test..."`) was summarized instead of listed under `open_questions`.

## What I Learned
- **Never Rely on Prompts Alone for Guardrails:** Prompt rules must be paired with deterministic Python validation (`validate_owner()`, `validate_due_date()`, `parse_llm_json()`) and deterministic Pandas math so hallucinations cannot enter final outputs.
- **Row-Scoped Context Matters:** Sending one meeting record at a time instead of the entire CSV prevents cross-meeting bleed, keeps token usage predictable, and makes debugging failures straightforward.
- **Security & Secret Hygiene:** Real API keys (like `GROQ_API_KEY`) must never be committed to GitHub and belong strictly in `.streamlit/secrets.toml` locally (excluded via `.gitignore`) and Streamlit Community Cloud Secrets in production.

## What I Will Do Differently Next Time
- Design **automated test cases and edge-case datasets first** (including negative tests like non-attendees, relative dates, and no-decision records) before finalizing prompt wording.
- Add few-shot examples directly in the system prompt for subtle edge cases (like implicit ownerless follow-ups) to balance precision and recall without manual trial and error.
- Set up the portfolio folder structure and root `README.md` from day one so every experiment, bug fix, and re-test log is organized in one clean repository.
