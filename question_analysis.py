import hashlib
from io import BytesIO

import pandas as pd
import streamlit as st

from analysis import build_report_model
from demo import demo_model, show_example
from design import HOME, configure, demo_card, masthead
from helper import normalize_total_sc
from html_report import count_report_plots, generate_html_report
from plots import exam_stats, render_comparison, render_single_exam


@st.cache_data(show_spinner=False, max_entries=8)
def build_cached_report_model(file_payloads):
    """Parse uploaded CSV bytes and cache the complete reusable analysis model."""

    names = []
    score_frames = []
    for name, csv_bytes in file_payloads:
        score_frame = pd.read_csv(BytesIO(csv_bytes)).dropna(axis=0, how="any")
        score_frames.append(normalize_total_sc(score_frame))
        names.append(name)
    return build_report_model(score_frames, names)


@st.fragment
def comparison_mode_tabs(comparison, key_prefix):
    """Render only the selected individual/combined comparison view."""

    individual_stats, combined_stats = st.tabs(
        ["Individual Stats", "Combined Stats"],
        key=f"{key_prefix}-mode-tabs",
        on_change="rerun",
    )
    if individual_stats.open:
        with individual_stats:
            render_comparison(
                comparison,
                key_prefix=f"{key_prefix}-individual",
            )
    if combined_stats.open:
        with combined_stats:
            render_single_exam(
                comparison.combined,
                key_prefix=f"{key_prefix}-combined",
            )


@st.fragment
def report_selector(report_model, *, demo=False):
    """Render the dynamic pair selector and downloadable static report."""

    st.header("Generate HTML Report")
    st.write(
        "Generate a self-contained report with the exam breakdown, every individual "
        "exam, and any ordered exam comparisons selected below."
    )

    names = report_model.names
    if len(names) < 2:
        st.info("Upload at least two exams to add a pairwise comparison.")

    upload_key = "demo" if demo else hashlib.sha256("\0".join(names).encode("utf-8")).hexdigest()[:12]
    count_key = f"html_report_pair_count_{upload_key}"
    result_key = f"html_report_result_{upload_key}"
    if count_key not in st.session_state:
        st.session_state[count_key] = 1 if len(names) >= 2 else 0

    def adjust_pair_count(change):
        st.session_state[count_key] += change

    selected_pairs = []
    for row_index in range(st.session_state[count_key]):
        number_column, lower_column, higher_column = st.columns([0.08, 0.46, 0.46])
        with number_column:
            st.markdown(f"**{row_index + 1}.**")
        with lower_column:
            lower_name = st.selectbox(
                "Lower division",
                options=names,
                index=row_index % len(names),
                key=f"html_report_lower_{upload_key}_{row_index}",
            )
        with higher_column:
            higher_name = st.selectbox(
                "Higher division",
                options=names,
                index=(row_index + 1) % len(names),
                key=f"html_report_higher_{upload_key}_{row_index}",
            )
        selected_pairs.append((lower_name, higher_name))

    with st.container(horizontal=True):
        st.button(
            "Add comparison",
            disabled=len(names) < 2,
            key=f"html_report_add_{upload_key}",
            on_click=adjust_pair_count,
            args=(1,),
        )
        st.button(
            "Remove last",
            disabled=st.session_state[count_key] == 0,
            key=f"html_report_remove_{upload_key}",
            on_click=adjust_pair_count,
            args=(-1,),
        )

    if st.button(
        "Generate HTML Report",
        type="primary",
        key=f"html_report_generate_{upload_key}",
    ):
        same_exam_rows = [
            index + 1
            for index, (lower_name, higher_name) in enumerate(selected_pairs)
            if lower_name == higher_name
        ]
        duplicate_rows = []
        seen_pairs = set()
        for index, pair in enumerate(selected_pairs):
            if pair in seen_pairs:
                duplicate_rows.append(index + 1)
            seen_pairs.add(pair)

        if same_exam_rows:
            rows = ", ".join(str(row) for row in same_exam_rows)
            st.error(f"Select two different exams in comparison row(s): {rows}.")
        elif duplicate_rows:
            rows = ", ".join(str(row) for row in duplicate_rows)
            st.error(f"Remove duplicate comparison row(s): {rows}.")
        else:
            total_plots = count_report_plots(report_model, selected_pairs)
            progress_bar = st.progress(
                0.0,
                text=f"Drawing report plots: 0 of {total_plots}",
            )

            def update_plot_progress(completed, total):
                progress_bar.progress(
                    completed / total,
                    text=f"Drawing report plots: {completed} of {total}",
                )

            with st.spinner("Generating all report tables and graphics..."):
                report_bytes = generate_html_report(
                    report_model,
                    selected_pairs,
                    progress_callback=update_plot_progress,
                    demo=demo,
                )
            st.session_state[result_key] = {
                "data": report_bytes,
                "pairs": tuple(selected_pairs),
            }
            st.success("The HTML report is ready to download.")

    if result_key in st.session_state:
        result = st.session_state[result_key]
        st.download_button(
            "Download HTML Report",
            data=result["data"],
            file_name="WUCT_Demo_Report.html" if demo else "WUCT_Exam_Review_Report.html",
            mime="text/html",
            key=f"html_report_download_{upload_key}",
        )
        if result["pairs"] != tuple(selected_pairs):
            st.caption(
                "The available download reflects the last generated selections. "
                "Generate the report again to apply the current comparison rows."
            )


def render_analysis(model, *, demo=False):
    st.divider()
    exam_stats(model.stats, model.total_scores)

    st.divider()
    st.header("Question Breakdown")

    @st.fragment()
    def question_breakdown():
        first, second = st.columns(2)
        selected_name = first.selectbox(
            label="Select an exam (lower division)",
            options=model.names,
        )
        compare_name = second.selectbox(
            label="Select a second scores set (higher division, optional)",
            options=[None] + [name for name in model.names if name != selected_name],
            index=1 if demo else 0,
            format_func=lambda value: (
                "None" if value is None else value.replace("_", " ")
            ),
        )

        selected_exam = model.exam(selected_name)
        if compare_name is None:
            render_single_exam(
                selected_exam,
                key_prefix=f"question-single-{selected_exam.name}",
            )
        else:
            comparison = model.compare(selected_name, compare_name)
            comparison_mode_tabs(
                comparison,
                key_prefix=(
                    f"question-comparison-{comparison.lower.name}-"
                    f"{comparison.higher.name}"
                ),
            )

    question_breakdown()
    st.divider()
    report_selector(model, demo=demo)


def review():
    masthead(
        "Exam Review",
        "Analyze exam scores, compare divisions, and identify questions that need review.",
    )
    upload, example = st.columns([1.8, 1], gap="large")
    with upload:
        st.header("Upload scores", anchor=False)
        st.write("Select one or more CSV files exported from Gradescope.")
        files = st.file_uploader(
            "Upload Gradescope scores", type="csv", accept_multiple_files=True,
            label_visibility="collapsed", key="scores",
        )
        with st.expander("CSV format guide", icon=":material/table_view:"):
            st.write(
                "Use one row per student. Include `Name`, `Total Score`, and one "
                "column per question. Include a decimal in each point value."
            )
            st.code(
                "Name,Total Score,Question 1 (5.0 pts),Question 2 (5.0 pts)\n"
                "Student 1,8,3,5\n"
                "Student 2,5,2,3\n"
                "Student 3,9,5,4\n"
                "Student 4,3,1,2",
                language="csv",
            )
            st.caption("To compare divisions, use matching question columns and unique filenames.")
    with example:
        demo_card(demo_page)

    if files:
        payloads = tuple((file.name[:-4], file.getvalue()) for file in files)
        try:
            model = build_cached_report_model(payloads)
        except (ValueError, KeyError) as exc:
            st.error(f"Check the CSV format and column names. {exc}")
            return
        render_analysis(model)


def demo():
    masthead(
        "Demo Analysis",
        "Explore a 10-question exam with 100 students in each division. "
        "All students and scores are fictional.",
    )
    model = demo_model()
    show_example(model)
    render_analysis(model, demo=True)


configure()
demo_page = st.Page(demo, title="Demo analysis", url_path="demo")
page = st.navigation(
    [
        st.Page(review, title="Exam review", default=True),
        demo_page,
        st.Page(HOME, title="WUCT home ↗"),
        st.Page("https://wuct-exam-analysis.streamlit.app/", title="Difficulty Prediction ↗")
    ],
    position="top",
)
page.run()
