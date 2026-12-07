import json
import os
import re
from datetime import datetime
from pathlib import Path

import pandas as pd
import streamlit as st
from dotenv import load_dotenv
from groq import Groq

load_dotenv()

MODEL_NAME = "openai/gpt-oss-20b"
REQUIRED_COLUMNS = ["meeting_id", "meeting_date", "team", "attendees", "notes"]
SAMPLE_CSV_PATH = Path(__file__).parent / "data" / "meeting_notes.csv"

SYSTEM_PROMPT = """You are a precise Meeting Notes Action Item Extractor.
Given ONE meeting record (meeting_id, meeting_date, team, attendees, notes), extract ONLY genuine, committed action items, a 3-line summary, and open questions that have no owner.

Return ONLY valid JSON matching this exact schema:
{
  "summary_lines": [
    "Line 1: ...",
    "Line 2: ...",
    "Line 3: ..."
  ],
  "action_items": [
    {
      "task": "Short clear description of the committed action item",
      "owner": "Full name from the attendees list, or 'Unassigned'",
      "due_date": "Explicit calendar date in YYYY-MM-DD format, or 'Not stated'",
      "priority": "High | Medium | Low"
    }
  ],
  "open_questions": [
    "Unanswered question or follow-up item with no assigned owner"
  ]
}

STRICT RULES:
1. Extract ONLY committed tasks/actions. Do NOT treat cancelled requests, rejected ideas, exploratory remarks ("we could probably..."), or status-only discussions as action items. If there are no committed action items, return "action_items": [].
2. OWNER RULE: An owner MUST be an exact name present in the provided attendees list. If a person mentioned is NOT in the attendees list, or no owner committed, set "owner": "Unassigned". Never guess an owner.
3. DUE DATE RULE: A due date MUST be an explicit real calendar date stated in the notes (e.g., 2026-12-08). For relative, vague, or unstated deadlines (such as "tomorrow", "next Friday", "next Wednesday", "within two weeks", "before the next review", or no deadline mentioned), ALWAYS set "due_date": "Not stated".
4. PRIORITY RULE: Use "High" if the notes indicate urgency or blocking impact, "Low" if marked low priority or optional/capacity-permitting, and "Medium" otherwise.
5. SUMMARY RULE: Write exactly 3 concise lines summarizing what happened in this meeting.
6. OPEN QUESTIONS RULE: List ONLY genuine unanswered questions or unresolved ownerless follow-ups phrased as clear questions (e.g., "Who will...?" or "Whether...?"); do NOT include general status updates, deferred items, or cancelled/rejected ideas.
7. Output raw valid JSON only, with no markdown code fences or extra text."""


def get_groq_api_key() -> str:
    """Read GROQ_API_KEY safely from st.secrets or environment variables."""
    key = ""
    try:
        key = st.secrets.get("GROQ_API_KEY", "")
    except Exception:
        key = ""
    if not key:
        key = os.getenv("GROQ_API_KEY", "")
    return str(key).strip()


def validate_csv_dataframe(df: pd.DataFrame) -> tuple[bool, str, pd.DataFrame]:
    """Validate uploaded CSV DataFrame columns, emptiness, and date parsing."""
    if df is None or df.empty:
        return False, "The CSV file is empty. Please upload a dataset with at least 1 meeting row.", pd.DataFrame()

    df = df.copy()
    df.columns = [str(col).strip() for col in df.columns]
    missing = [col for col in REQUIRED_COLUMNS if col not in df.columns]
    if missing:
        return (
            False,
            f"Missing required column(s): {', '.join(missing)}. Required columns: {', '.join(REQUIRED_COLUMNS)}.",
            pd.DataFrame(),
        )

    for col in REQUIRED_COLUMNS:
        df[col] = df[col].fillna("").astype(str).str.strip()

    if (df["meeting_id"] == "").all() or (df["notes"] == "").all():
        return False, "The CSV rows contain no valid meeting_id or notes content.", pd.DataFrame()

    df["parsed_meeting_date"] = pd.to_datetime(df["meeting_date"], errors="coerce")
    return True, "", df


def validate_owner(raw_owner: object, attendees_str: str) -> str:
    """Ensure owner is an exact listed attendee (case-insensitive); otherwise 'Unassigned'."""
    if raw_owner is None:
        return "Unassigned"
    candidate = str(raw_owner).strip()
    if not candidate or candidate.lower() in {"unassigned", "none", "null", "n/a", "na", "unknown", "tbd", "someone"}:
        return "Unassigned"

    attendees = [a.strip() for a in str(attendees_str).split(";") if a.strip()]
    attendee_lookup = {a.lower(): a for a in attendees}
    if candidate.lower() in attendee_lookup:
        return attendee_lookup[candidate.lower()]
    return "Unassigned"


RELATIVE_DATE_TERMS = (
    "next",
    "tomorrow",
    "today",
    "yesterday",
    "within",
    "week",
    "month",
    "year",
    "before",
    "after",
    "soon",
    "later",
    "review",
    "call",
    "sprint",
    "tbd",
    "not stated",
    "n/a",
    "na",
    "none",
    "unknown",
    "unspecified",
    "end of",
)

DATE_FORMATS = (
    "%Y-%m-%d",
    "%Y/%m/%d",
    "%d-%m-%Y",
    "%d/%m/%Y",
    "%m/%d/%Y",
    "%B %d, %Y",
    "%b %d, %Y",
    "%d %B %Y",
    "%d %b %Y",
)


def validate_due_date(raw_date: object) -> str:
    """Validate that due_date is a real explicit calendar date; otherwise 'Not stated'."""
    if raw_date is None:
        return "Not stated"
    text = str(raw_date).strip()
    if not text:
        return "Not stated"

    lowered = text.lower()
    if any(term in lowered for term in RELATIVE_DATE_TERMS):
        return "Not stated"

    for fmt in DATE_FORMATS:
        try:
            parsed = datetime.strptime(text, fmt)
            return parsed.strftime("%Y-%m-%d")
        except ValueError:
            continue

    return "Not stated"


def normalize_priority(raw_priority: object) -> str:
    """Normalize priority label to High, Medium, or Low."""
    if raw_priority is None:
        return "Medium"
    val = str(raw_priority).strip().lower()
    if val in {"high", "urgent", "critical"}:
        return "High"
    if val in {"low", "minor"}:
        return "Low"
    return "Medium"


def normalize_summary_lines(raw_lines: object) -> list[str]:
    """Ensure summary is cleanly formatted as exactly 3 non-empty lines."""
    if isinstance(raw_lines, list):
        lines = [str(line).strip() for line in raw_lines if str(line).strip()]
    elif isinstance(raw_lines, str):
        lines = [line.strip("-• ").strip() for line in raw_lines.splitlines() if line.strip()]
    else:
        lines = []

    if not lines:
        return [
            "Summary line 1: Meeting details were reviewed by the team.",
            "Summary line 2: No additional summary details were returned.",
            "Summary line 3: See raw meeting notes for complete context.",
        ]
    while len(lines) < 3:
        lines.append("No additional details recorded.")
    return lines[:3]


def parse_llm_json(raw_text: str) -> dict:
    """Parse JSON from model output, stripping optional markdown fences."""
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)

    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
        if match:
            return json.loads(match.group(0))
        raise


def extract_meeting_insights(client: Groq, row: pd.Series) -> dict:
    """Send only one meeting row's required columns to Groq and validate outputs in Python."""
    user_payload = {
        "meeting_id": row["meeting_id"],
        "meeting_date": row["meeting_date"],
        "team": row["team"],
        "attendees": row["attendees"],
        "notes": row["notes"],
    }
    user_message = (
        "Analyze the following single meeting record and return strict JSON.\n\n"
        f"{json.dumps(user_payload, ensure_ascii=False, indent=2)}"
    )

    completion = client.chat.completions.create(
        model=MODEL_NAME,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_message},
        ],
        temperature=0.1,
        max_tokens=1024,
    )

    content = completion.choices[0].message.content or ""
    parsed = parse_llm_json(content)
    if not isinstance(parsed, dict):
        raise ValueError("Model response JSON must be an object.")

    validated_items = []
    raw_items = parsed.get("action_items", [])
    if isinstance(raw_items, list):
        for item in raw_items:
            if not isinstance(item, dict):
                continue
            task_text = str(item.get("task", "")).strip()
            if not task_text:
                continue
            owner = validate_owner(item.get("owner"), row["attendees"])
            due_date = validate_due_date(item.get("due_date"))
            priority = normalize_priority(item.get("priority"))
            status = "Needs Owner" if owner == "Unassigned" else "Open"
            validated_items.append(
                {
                    "meeting_id": row["meeting_id"],
                    "meeting_date": row["meeting_date"],
                    "team": row["team"],
                    "task": task_text,
                    "owner": owner,
                    "due_date": due_date,
                    "priority": priority,
                    "status": status,
                }
            )

    raw_questions = parsed.get("open_questions", [])
    open_questions = (
        [str(q).strip() for q in raw_questions if str(q).strip()]
        if isinstance(raw_questions, list)
        else []
    )

    return {
        "meeting_id": row["meeting_id"],
        "meeting_date": row["meeting_date"],
        "team": row["team"],
        "attendees": row["attendees"],
        "summary_lines": normalize_summary_lines(parsed.get("summary_lines")),
        "action_items": validated_items,
        "open_questions": open_questions,
    }


def main() -> None:
    st.set_page_config(
        page_title="Meeting Notes Action Item Extractor",
        page_icon="📋",
        layout="wide",
    )

    st.title("📋 Meeting Notes Action Item Extractor")
    st.caption("Convert raw meeting notes into a validated action-item tracker using Pandas + Groq AI.")

    api_key = get_groq_api_key()
    if not api_key:
        st.error(
            "GROQ_API_KEY is missing. Add it to `.streamlit/secrets.toml` or `.env` (or Streamlit Cloud Secrets) before running AI extraction."
        )

    st.header("1. Upload & Validate Meeting Notes CSV")
    col_upload, col_sample = st.columns([3, 2])
    with col_upload:
        uploaded_file = st.file_uploader(
            "Upload your meeting_notes.csv file",
            type=["csv"],
            help="Required columns: meeting_id, meeting_date, team, attendees, notes",
        )
    with col_sample:
        use_sample = st.checkbox(
            "Use sample dataset (data/meeting_notes.csv)",
            value=uploaded_file is None,
            disabled=uploaded_file is not None,
        )

    raw_df = None
    if uploaded_file is not None:
        try:
            raw_df = pd.read_csv(uploaded_file)
        except pd.errors.EmptyDataError:
            st.error("The uploaded CSV file is empty and has no columns or rows.")
            return
        except Exception as exc:
            st.error(f"Could not read the uploaded CSV file: {exc}")
            return
    elif use_sample:
        if SAMPLE_CSV_PATH.exists():
            try:
                raw_df = pd.read_csv(SAMPLE_CSV_PATH)
            except Exception as exc:
                st.error(f"Could not load sample dataset: {exc}")
                return
        else:
            st.error(f"Sample dataset not found at {SAMPLE_CSV_PATH}.")
            return
    else:
        st.info("Upload a CSV file or enable the sample dataset checkbox to begin.")
        return

    is_valid, err_msg, df = validate_csv_dataframe(raw_df)
    if not is_valid:
        st.error(err_msg)
        return

    invalid_dates_count = int(df["parsed_meeting_date"].isna().sum())
    if invalid_dates_count > 0:
        st.warning(f"{invalid_dates_count} row(s) have unparseable `meeting_date` values and may be excluded by date range filters.")

    with st.expander("Preview Dataset", expanded=False):
        st.dataframe(df[REQUIRED_COLUMNS], use_container_width=True)

    st.header("2. Meetings Overview & Filters (Pandas)")
    m_col1, m_col2, m_col3 = st.columns(3)
    m_col1.metric("Total Meetings", int(len(df)))
    m_col2.metric("Total Teams", int(df["team"].nunique()))

    valid_dates = df["parsed_meeting_date"].dropna()
    min_date = valid_dates.min().date() if not valid_dates.empty else datetime.today().date()
    max_date = valid_dates.max().date() if not valid_dates.empty else datetime.today().date()

    f_col1, f_col2 = st.columns(2)
    with f_col1:
        teams = sorted(df["team"].unique().tolist())
        selected_teams = st.multiselect("Filter by Team", options=teams, default=teams)
    with f_col2:
        selected_dates = st.date_input(
            "Filter by Meeting Date Range",
            value=(min_date, max_date),
            min_value=min_date,
            max_value=max_date,
        )

    if isinstance(selected_dates, tuple) and len(selected_dates) == 2:
        start_date, end_date = selected_dates
    elif isinstance(selected_dates, tuple) and len(selected_dates) == 1:
        start_date = end_date = selected_dates[0]
    else:
        start_date = end_date = selected_dates

    filtered_df = df[df["team"].isin(selected_teams)].copy()
    if not valid_dates.empty:
        date_series = filtered_df["parsed_meeting_date"].dt.date
        filtered_df = filtered_df[(date_series >= start_date) & (date_series <= end_date)]

    m_col3.metric("Filtered Meetings", int(len(filtered_df)))

    team_counts_df = (
        filtered_df.groupby("team", as_index=False)["meeting_id"]
        .count()
        .rename(columns={"team": "Team", "meeting_id": "Meetings"})
        .sort_values(by="Meetings", ascending=False)
    )

    ov_col1, ov_col2 = st.columns([1, 2])
    with ov_col1:
        st.subheader("Meetings per Team")
        st.dataframe(team_counts_df, use_container_width=True, hide_index=True)
    with ov_col2:
        if not team_counts_df.empty:
            st.bar_chart(team_counts_df.set_index("Team")["Meetings"])

    if filtered_df.empty:
        st.warning("No meetings match the selected team and date range filters.")
        return

    st.header("3. Extract Action Items, 3-Line Summaries & Open Questions (Groq AI)")
    selection_mode = st.radio(
        "Choose meetings to analyze (each meeting is sent individually—never the whole CSV):",
        options=["Select first N filtered meetings", "Pick specific Meeting IDs"],
        horizontal=True,
    )

    if selection_mode == "Select first N filtered meetings":
        max_n = min(len(filtered_df), 25)
        default_n = min(5, max_n)
        count_to_run = st.slider("Number of filtered meetings to analyze", min_value=1, max_value=max_n, value=default_n)
        target_df = filtered_df.head(count_to_run)
    else:
        available_ids = filtered_df["meeting_id"].tolist()
        picked_ids = st.multiselect(
            "Select Meeting ID(s)",
            options=available_ids,
            default=available_ids[: min(3, len(available_ids))],
        )
        target_df = filtered_df[filtered_df["meeting_id"].isin(picked_ids)]

    st.caption(f"Ready to analyze {len(target_df)} meeting(s) using Groq model `{MODEL_NAME}`.")

    if "extraction_results" not in st.session_state:
        st.session_state["extraction_results"] = []

    if st.button("🚀 Run AI Action Item Extraction", type="primary", disabled=target_df.empty or not api_key):
        client = Groq(api_key=api_key)
        results = []
        errors = []
        progress = st.progress(0.0, text="Starting extraction...")
        total = len(target_df)

        for idx, (_, row) in enumerate(target_df.iterrows(), start=1):
            progress.progress(idx / total, text=f"Analyzing {row['meeting_id']} ({idx}/{total})...")
            try:
                res = extract_meeting_insights(client, row)
                results.append(res)
            except json.JSONDecodeError as exc:
                errors.append(f"{row['meeting_id']}: Invalid JSON output from AI ({exc}).")
            except Exception as exc:
                errors.append(f"{row['meeting_id']}: API or processing error ({exc}).")

        progress.empty()
        st.session_state["extraction_results"] = results
        if errors:
            for err in errors:
                st.error(err)
        if results:
            st.success(f"Completed AI extraction and Python validation for {len(results)} meeting(s).")

    results = st.session_state.get("extraction_results", [])
    if not results:
        st.info("Click **Run AI Action Item Extraction** to generate the action tracker, 3-line summaries, and open questions.")
    else:
        all_actions = [item for res in results for item in res["action_items"]]

        st.header("4. Combined Action Tracker Table")
        if not all_actions:
            st.warning("No committed action items were extracted from the analyzed meetings (only discussions, cancelled items, or open questions found).")
        else:
            tracker_df = pd.DataFrame(all_actions)

            t_m1, t_m2, t_m3, t_m4 = st.columns(4)
            t_m1.metric("Total Action Items", int(len(tracker_df)))
            t_m2.metric("Assigned Owners", int((tracker_df["owner"] != "Unassigned").sum()))
            t_m3.metric("Valid Due Dates", int((tracker_df["due_date"] != "Not stated").sum()))
            t_m4.metric("High Priority", int((tracker_df["priority"] == "High").sum()))

            tf_col1, tf_col2 = st.columns(2)
            with tf_col1:
                owner_options = sorted(tracker_df["owner"].unique().tolist())
                selected_owners = st.multiselect("Filter Tracker by Owner", options=owner_options, default=owner_options)
            with tf_col2:
                due_date_options = sorted(tracker_df["due_date"].unique().tolist())
                selected_due_dates = st.multiselect("Filter Tracker by Due Date", options=due_date_options, default=due_date_options)

            filtered_tracker_df = tracker_df[
                tracker_df["owner"].isin(selected_owners) & tracker_df["due_date"].isin(selected_due_dates)
            ].copy()

            if filtered_tracker_df.empty:
                st.warning("No action items match the selected owner and due date filters.")
            else:
                st.dataframe(filtered_tracker_df, use_container_width=True, hide_index=True)

            csv_bytes = filtered_tracker_df.to_csv(index=False).encode("utf-8")
            st.download_button(
                label="⬇️ Download Action Tracker as CSV",
                data=csv_bytes,
                file_name="action_item_tracker.csv",
                mime="text/csv",
            )

        st.header("5. Meeting Summaries & Open Questions (No Owner)")
        for res in results:
            with st.expander(f"{res['meeting_id']} | {res['meeting_date']} | {res['team']}", expanded=True):
                st.caption(f"**Listed Attendees:** {res['attendees']}")
                st.markdown("**3-Line Summary:**")
                for line in res["summary_lines"]:
                    st.write(f"- {line}")

                st.markdown("**Open Questions (No Owner):**")
                if res["open_questions"]:
                    for q in res["open_questions"]:
                        st.write(f"- ❓ {q}")
                else:
                    st.write("- None detected.")

                st.markdown("**Validated Action Items:**")
                if res["action_items"]:
                    st.dataframe(pd.DataFrame(res["action_items"])[["task", "owner", "due_date", "priority", "status"]], use_container_width=True, hide_index=True)
                else:
                    st.info("No committed action items for this meeting.")

    st.divider()
    st.caption(
        "**Responsible AI Note:** Owners are strictly validated against each meeting's `attendees` list (otherwise marked `Unassigned`), "
        "and deadlines are strictly validated as real calendar dates in Python (otherwise marked `Not stated`). "
        "All counts, totals, and filters are computed with Pandas rather than the LLM. Do not upload confidential or real personal data."
    )


if __name__ == "__main__":
    main()
