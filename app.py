from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import streamlit as st


BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
RESULTS_DIR = BASE_DIR / "results"
USERNAME_RE = re.compile(r"^person-([1-9]|[12][0-9]|30)$")
MODEL_LABELS = ["Model A", "Model B", "Model C", "Model D"]
SECTION_ORDER = ["summary", "strengths", "weaknesses", "questions"]
SECTION_TITLES = {
    "summary": "Summary",
    "strengths": "Strengths",
    "weaknesses": "Weaknesses",
    "questions": "Questions",
}
INSTRUCTION_EMAIL = "yash.more@research.iiit.ac.in"
INSTRUCTION_SUBJECT = "annotations"


def utc_timestamp() -> str:
    return datetime.now(timezone.utc).isoformat()


def read_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as file:
        json.dump(payload, file, indent=2)


def normalize_value(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, list):
        lines = []
        for item in value:
            text = str(item).strip()
            if text:
                lines.append(f"- {text}")
        return "\n".join(lines)
    return str(value).strip()


def normalize_model_review(payload: dict[str, Any]) -> dict[str, str]:
    return {section: normalize_value(payload.get(section, "")) for section in SECTION_ORDER}


def normalize_bundle(payload: dict[str, Any]) -> dict[str, Any]:
    assigned_papers = list(payload.get("assigned_papers", []))
    normalized_papers: dict[str, Any] = {}

    for paper_id in assigned_papers:
        paper_payload = payload["papers"][paper_id]
        normalized_papers[paper_id] = {
            "paper_id": paper_payload.get("paper_id", paper_id),
            "raw_reviews": paper_payload.get("raw_reviews", []),
            "models": {
                model_label: normalize_model_review(paper_payload["models"].get(model_label, {}))
                for model_label in MODEL_LABELS
            },
        }

    return {
        "username": payload.get("username"),
        "assigned_papers": assigned_papers,
        "papers": normalized_papers,
    }


def is_valid_username(username: str) -> bool:
    return bool(USERNAME_RE.fullmatch(username.strip()))


def expected_usernames() -> list[str]:
    return [f"person-{index}" for index in range(1, 31)]


def validate_bundle_payload(payload: Any, username: str) -> list[str]:
    errors: list[str] = []

    if not isinstance(payload, dict):
        return [f"`{username}.json` must contain a JSON object."]

    if payload.get("username") != username:
        errors.append(f"`{username}.json` must contain `username: {username}`.")

    assigned_papers = payload.get("assigned_papers")
    if not isinstance(assigned_papers, list) or len(assigned_papers) != 5 or len(set(assigned_papers)) != 5:
        errors.append(f"`{username}.json` must contain 5 unique paper IDs in `assigned_papers`.")
        return errors

    papers = payload.get("papers")
    if not isinstance(papers, dict):
        errors.append(f"`{username}.json` must contain a `papers` object.")
        return errors

    if set(papers) != set(assigned_papers):
        errors.append(f"`{username}.json` papers must exactly match `assigned_papers`.")
        return errors

    for paper_id in assigned_papers:
        paper_payload = papers.get(paper_id)
        if not isinstance(paper_payload, dict):
            errors.append(f"`{username}.json` has an invalid payload for paper `{paper_id}`.")
            continue

        if paper_payload.get("paper_id") != paper_id:
            errors.append(f"`{username}.json` paper `{paper_id}` must repeat its `paper_id` field.")

        if not isinstance(paper_payload.get("raw_reviews"), list):
            errors.append(f"`{username}.json` paper `{paper_id}` must contain `raw_reviews` as a list.")

        models = paper_payload.get("models")
        if not isinstance(models, dict) or sorted(models) != MODEL_LABELS:
            errors.append(
                f"`{username}.json` paper `{paper_id}` must contain model keys exactly `Model A-D`."
            )
            continue

        for model_label in MODEL_LABELS:
            model_payload = models.get(model_label)
            if not isinstance(model_payload, dict):
                errors.append(
                    f"`{username}.json` paper `{paper_id}` model `{model_label}` must be a JSON object."
                )
                continue

            for section in SECTION_ORDER:
                if section not in model_payload:
                    errors.append(
                        f"`{username}.json` paper `{paper_id}` model `{model_label}` is missing `{section}`."
                    )

    return errors


@st.cache_data(show_spinner=False)
def load_data_index() -> dict[str, Any]:
    errors: list[str] = []

    if not DATA_DIR.exists():
        return {"errors": [f"Missing required directory: `{DATA_DIR.name}`."]}

    usernames = expected_usernames()
    paper_counts: dict[str, int] = {}

    for username in usernames:
        path = DATA_DIR / f"{username}.json"
        if not path.exists():
            errors.append(f"Missing annotator bundle: `{DATA_DIR.name}/{username}.json`.")
            continue

        try:
            payload = read_json(path)
        except json.JSONDecodeError as exc:
            errors.append(f"`{DATA_DIR.name}/{username}.json` is not valid JSON: {exc}")
            continue

        bundle_errors = validate_bundle_payload(payload, username)
        errors.extend(bundle_errors)
        if bundle_errors:
            continue

        for paper_id in payload["assigned_papers"]:
            paper_counts[paper_id] = paper_counts.get(paper_id, 0) + 1

    if not errors:
        if len(paper_counts) != 50:
            errors.append(f"`{DATA_DIR.name}` should cover 50 unique papers, found {len(paper_counts)}.")
        for paper_id, count in sorted(paper_counts.items()):
            if count != 3:
                errors.append(f"Paper `{paper_id}` should be assigned 3 times, found {count}.")

    return {
        "errors": errors,
        "available_usernames": usernames,
    }


@st.cache_data(show_spinner=False)
def load_annotator_bundle(username: str) -> dict[str, Any]:
    payload = read_json(DATA_DIR / f"{username}.json")
    return normalize_bundle(payload)


def build_default_result(username: str, assigned_papers: list[str]) -> dict[str, Any]:
    responses = {
        paper_id: {
            "paper_id": paper_id,
            "ranking_order": [],
            "ranks": {},
            "last_saved_at": None,
        }
        for paper_id in assigned_papers
    }
    return {
        "username": username,
        "assigned_papers": assigned_papers,
        "current_paper_index": 0,
        "responses": responses,
        "completed": False,
        "completed_at": None,
        "created_at": utc_timestamp(),
        "updated_at": utc_timestamp(),
    }


def result_path_for(username: str) -> Path:
    return RESULTS_DIR / f"{username}.json"


def save_result(payload: dict[str, Any]) -> None:
    payload["updated_at"] = utc_timestamp()
    write_json(result_path_for(payload["username"]), payload)


def load_result(username: str, assigned_papers: list[str]) -> dict[str, Any]:
    path = result_path_for(username)
    if path.exists():
        payload = read_json(path)
        if (
            isinstance(payload, dict)
            and payload.get("username") == username
            and payload.get("assigned_papers") == assigned_papers
        ):
            responses = payload.setdefault("responses", {})
            for paper_id in assigned_papers:
                responses.setdefault(
                    paper_id,
                    {
                        "paper_id": paper_id,
                        "ranking_order": [],
                        "ranks": {},
                        "last_saved_at": None,
                    },
                )
            current_index = int(payload.setdefault("current_paper_index", 0))
            payload["current_paper_index"] = min(max(current_index, 0), len(assigned_papers) - 1)
            payload.setdefault("completed", False)
            payload.setdefault("completed_at", None)
            payload.setdefault("created_at", utc_timestamp())
            payload.setdefault("updated_at", utc_timestamp())
            return payload

    payload = build_default_result(username, assigned_papers)
    save_result(payload)
    return payload


def response_is_complete(response: dict[str, Any]) -> bool:
    ranking_order = response.get("ranking_order", [])
    return sorted(ranking_order) == sorted(MODEL_LABELS)


def completed_count(result_payload: dict[str, Any]) -> int:
    return sum(
        1
        for paper_id in result_payload["assigned_papers"]
        if response_is_complete(result_payload["responses"][paper_id])
    )


def set_current_paper_index(result_payload: dict[str, Any], paper_index: int) -> None:
    max_index = len(result_payload["assigned_papers"]) - 1
    result_payload["current_paper_index"] = min(max(paper_index, 0), max_index)
    save_result(result_payload)


def build_rank_map(ranking_order: list[str]) -> dict[str, int]:
    return {model_label: index + 1 for index, model_label in enumerate(ranking_order)}


def selectbox_state_key(username: str, paper_id: str, index: int) -> str:
    return f"rank_{username}_{paper_id}_{index}"


def initialize_ranking_state(username: str, paper_id: str, response: dict[str, Any]) -> None:
    ranking_order = response.get("ranking_order", [])
    defaults = ranking_order[:] if len(ranking_order) == 4 else MODEL_LABELS[:]


    for index, model_label in enumerate(defaults):
        key = selectbox_state_key(username, paper_id, index)
        if key not in st.session_state:
            st.session_state[key] = model_label


def ranking_from_session(username: str, paper_id: str) -> list[str]:
    return [
        st.session_state.get(selectbox_state_key(username, paper_id, index), MODEL_LABELS[index])
        for index in range(4)
    ]


def saved_ranking_matches_session(username: str, response: dict[str, Any], paper_id: str) -> bool:
    return response.get("ranking_order", []) == ranking_from_session(username, paper_id)


def save_ranking_if_valid(result_payload: dict[str, Any], paper_id: str) -> tuple[bool, str]:
    ranking_order = ranking_from_session(result_payload["username"], paper_id)
    if any(model_label not in MODEL_LABELS for model_label in ranking_order):
        return False, "Each rank must be assigned to one of Model A, Model B, Model C, or Model D."

    if len(set(ranking_order)) != 4:
        return False, "Each rank must point to a different model. Duplicate selections are not allowed."

    response = result_payload["responses"][paper_id]
    if response.get("ranking_order") == ranking_order:
        return True, "Saved"

    response["ranking_order"] = ranking_order
    response["ranks"] = build_rank_map(ranking_order)
    response["last_saved_at"] = utc_timestamp()
    save_result(result_payload)
    return True, "Saved"


def render_markdown_section(title: str, value: str) -> None:
    st.markdown(f"**{title}**")
    if value:
        st.markdown(value)
    else:
        st.caption("No content provided.")


def render_raw_reviews(raw_reviews: list[dict[str, Any]]) -> None:
    st.subheader("Raw Reviews")
    st.caption("Read the original reviewer feedback here before comparing the consolidated outputs.")

    for index, review in enumerate(raw_reviews, start=1):
        with st.container(border=True):
            st.markdown(f"### Reviewer {index}")
            for section in SECTION_ORDER:
                render_markdown_section(
                    SECTION_TITLES[section],
                    normalize_value(review.get(section, "")),
                )


def render_model_cards(model_payloads: dict[str, dict[str, str]]) -> None:
    st.subheader("Anonymized Consolidated Reviews")
    st.caption("Rank the models based on how well they consolidate the raw reviews.")

    model_tabs = st.tabs(MODEL_LABELS)
    for index, model_label in enumerate(MODEL_LABELS):
        with model_tabs[index]:
            with st.container(border=True):
                st.markdown(f"### {model_label}")
                for section in SECTION_ORDER:
                    render_markdown_section(
                        SECTION_TITLES[section],
                        model_payloads[model_label].get(section, ""),
                    )


def ordinal_label(index: int) -> str:
    return ["1st", "2nd", "3rd", "4th"][index]


def render_ranking_panel(
    result_payload: dict[str, Any],
    username: str,
    paper_id: str,
    paper_index: int,
    read_only: bool,
) -> None:
    response = result_payload["responses"][paper_id]
    initialize_ranking_state(username, paper_id, response)

    with st.container(border=True):
        st.markdown("### Ranking")
        st.caption("Choose one model for each rank, then press `Save this paper`.")

        for index, label in enumerate(["1st", "2nd", "3rd", "4th"]):
            st.selectbox(
                label,
                MODEL_LABELS,
                key=selectbox_state_key(username, paper_id, index),
                disabled=read_only,
            )

        if read_only:
            st.info("This assignment has been submitted and is now read-only.")
            return

        if response_is_complete(response) and saved_ranking_matches_session(username, response, paper_id):
            timestamp = response.get("last_saved_at")
            if timestamp:
                st.success(f"Saved for this paper. Last saved at {timestamp}.")
        elif response_is_complete(response):
            st.warning("You have unsaved changes for this paper.")
        else:
            st.info("This paper is not saved yet.")

        if st.button("Save this paper", key=f"save_paper_{paper_id}", type="primary"):
            is_valid, message = save_ranking_if_valid(result_payload, paper_id)
            if is_valid:
                next_index = min(paper_index + 1, len(result_payload["assigned_papers"]) - 1)
                set_current_paper_index(result_payload, next_index)
                st.session_state["save_message"] = f"Saved {paper_id}."
                st.rerun()
            else:
                st.error(message)


def render_instructions() -> None:
    st.subheader("Instructions for Annotators")
    st.markdown(
        """
        1. Log in using your assigned username, for example `person-7`.
        2. Read the raw reviews on the left.
        3. Compare them against the 4 anonymized model outputs on the right.
        4. Use the dropdown menus to assign `Model A` to `Model D` from best (`1st`) to weakest (`4th`).
        5. Each rank must be unique. Ties are not allowed.
        6. Press `Save this paper` after you finish ranking each paper.
        7. You may revisit and edit any paper until final submit.
        8. After all five papers are complete, press `Final Submit`.
        9. Email your saved result file from `results/` to `yash.more@research.iiit.ac.in` with subject `annotations`.
        """
    )


def final_submit(result_payload: dict[str, Any]) -> None:
    result_payload["completed"] = True
    result_payload["completed_at"] = utc_timestamp()
    save_result(result_payload)


def render_completion_panel(result_payload: dict[str, Any]) -> None:
    result_file = result_path_for(result_payload["username"]).resolve()
    is_complete = completed_count(result_payload) == len(result_payload["assigned_papers"])

    with st.container(border=True):
        st.markdown("### Final Submission")
        st.caption("You can edit any paper until you submit. Submission locks your assignment.")

        if result_payload["completed"]:
            st.success("Submission received. This assignment is now read-only.")
            st.markdown(
                f"Email `[results/{result_payload['username']}.json]` or `{result_file}` to `{INSTRUCTION_EMAIL}` with subject `{INSTRUCTION_SUBJECT}`."
            )
            return

        if not is_complete:
            st.info("Save all 5 papers before final submission.")
            return

        confirm = st.checkbox(
            "I have reviewed all five papers and want to lock my final submission.",
            key="final_submit_confirm",
        )
        if st.button("Final Submit", type="primary", disabled=not confirm):
            final_submit(result_payload)
            st.rerun()


def format_paper_label(paper_id: str, is_ranked: bool) -> str:
    status = "Completed" if is_ranked else "Pending"
    return f"{paper_id} ({status})"


def render_sidebar(result_payload: dict[str, Any]) -> None:
    st.sidebar.header("Annotator Session")
    st.sidebar.write(f"**Username:** `{result_payload['username']}`")
    st.sidebar.write(f"**Saved file:** `results/{result_payload['username']}.json`")

    finished = completed_count(result_payload)
    total = len(result_payload["assigned_papers"])
    st.sidebar.progress(finished / total)
    st.sidebar.write(f"Completed papers: **{finished}/{total}**")
    st.sidebar.markdown("Use the five paper tabs in the main view to move between papers.")
    for paper_id in result_payload["assigned_papers"]:
        status = "Saved" if response_is_complete(result_payload["responses"][paper_id]) else "Not saved"
        st.sidebar.write(f"- `{paper_id}`: {status}")

    if st.sidebar.button("Log Out"):
        st.session_state.pop("username", None)
        st.rerun()

    st.sidebar.markdown("---")
    st.sidebar.markdown(
        f"After final submit, email `results/{result_payload['username']}.json` to `{INSTRUCTION_EMAIL}` with subject `{INSTRUCTION_SUBJECT}`."
    )


def render_login(available_usernames: list[str]) -> None:
    st.title("Human Evaluation for Consolidated Paper Reviews")
    st.markdown("Log in with your assigned username to review your 5 papers.")

    with st.form("login_form"):
        username = st.text_input("Username", placeholder="person-7").strip()
        submitted = st.form_submit_button("Start Evaluating")

    if submitted:
        if not is_valid_username(username):
            st.error("Username must match the format `person-<number>` where the number is between 1 and 30.")
        elif username not in available_usernames:
            st.error("This username does not have an annotator data file.")
        else:
            st.session_state["username"] = username
            st.rerun()

    st.markdown("---")
    render_instructions()


def render_app(data_index: dict[str, Any]) -> None:
    if "username" not in st.session_state:
        render_login(data_index["available_usernames"])
        return

    username = st.session_state["username"]
    if username not in data_index["available_usernames"]:
        st.error("This username does not have an annotator data file. Please log out and try again.")
        return

    bundle = load_annotator_bundle(username)
    result_payload = load_result(username, bundle["assigned_papers"])
    render_sidebar(result_payload)
    assigned_papers = bundle["assigned_papers"]
    current_paper_index = int(result_payload.get("current_paper_index", 0))

    st.title("Human Evaluation for Consolidated Paper Reviews")
    if st.session_state.get("save_message"):
        st.success(st.session_state.pop("save_message"))

    evaluation_tab, instructions_tab = st.tabs(["Evaluation", "Instructions"])

    with instructions_tab:
        render_instructions()

    with evaluation_tab:
        st.progress(completed_count(result_payload) / len(assigned_papers))
        paper_tab_labels = [f"Paper {index + 1}" for index in range(len(assigned_papers))]
        paper_tabs = st.tabs(
            paper_tab_labels,
            default=paper_tab_labels[current_paper_index],
        )

        for index, paper_id in enumerate(assigned_papers):
            current_paper = bundle["papers"][paper_id]
            with paper_tabs[index]:
                st.markdown(f"### Paper {index + 1} of {len(assigned_papers)}")
                st.markdown(f"**Paper ID:** `{paper_id}`")
                if response_is_complete(result_payload["responses"][paper_id]):
                    st.caption("Status: saved")
                else:
                    st.caption("Status: not saved")

                left_col, right_col = st.columns([1.1, 1.3], gap="large")
                with left_col:
                    render_raw_reviews(current_paper["raw_reviews"])
                with right_col:
                    render_ranking_panel(result_payload, username, paper_id, index, result_payload["completed"])
                    render_model_cards(current_paper["models"])

        render_completion_panel(result_payload)


def main() -> None:
    st.set_page_config(
        page_title="Human Evaluation App",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    data_index = load_data_index()
    if data_index["errors"]:
        st.title("Human Evaluation for Consolidated Paper Reviews")
        st.error("The app cannot start until the annotator data files are valid.")
        for error in data_index["errors"]:
            st.write(f"- {error}")
        return

    render_app(data_index)


if __name__ == "__main__":
    main()
