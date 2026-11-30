"""Presentation tab: the project's story in order, for a 9-10 minute talk.

Presentation only. Every number is read from committed files in
``outputs/`` (or, for Cammy's spot check, quoted from ``specs_tried.md``
run 24). The two bar charts are raw averages of CAR[0,1] by score, which
Altair computes; no model is estimated here.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import streamlit as st

import charts
import exploratory

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs"
SCREEN = "v3.0_three_models"
RUN1 = ["eps_surprise_pct", "log_market_cap", "price_to_book", "return_52w_pct", "beta_252d"]
RUN2 = ["transcript_sentiment", "management_prepared_sentiment", "analyst_question_sentiment",
        "uncertainty_word_proportion", "congratulations_mentioned"]
LEAD_MODELS = {"gemma4": "Gemma 4", "qwen35_27b": "Qwen3.5"}
PUSHBACK = {0: "0 · none", 1: "1 · one analyst", 2: "2 · two or more"}
REACTION = {-1: "−1 · worse", 0: "0 · as expected", 1: "+1 · better"}


@st.cache_data
def base_sample() -> pd.DataFrame | None:
    """The 336-event base sample of runs 20-22, rebuilt with pandas (no estimation)."""
    try:
        cohort = pd.read_csv(OUT / "q2_2026_cohort.csv")
        text = pd.read_csv(OUT / "q2_2026_dictionary_features.csv")[["event_id", "after_training_cutoff", *RUN2]]
        day0 = pd.read_csv(OUT / "q2_2026_day0_transcript_check.csv")[["event_id", "day0_check"]]
    except Exception:
        return None
    frame = (cohort[["event_id", "ticker", "primary_timing_sample", "car_0_1_pct", *RUN1]]
             .merge(text, on="event_id", how="left").merge(day0, on="event_id", how="left"))
    frame = frame[(frame["primary_timing_sample"] == True) & (frame["after_training_cutoff"] == True)  # noqa: E712
                  & (frame["day0_check"] == "consistent_with_call")]
    return frame.dropna(subset=["car_0_1_pct", *RUN1, *RUN2]).reset_index(drop=True)


@st.cache_data
def lead_scores(model: str) -> pd.DataFrame | None:
    path = OUT / "llm_scores_real" / f"q2_2026_llm_scores_v3.0_{model}_after_cutoff395.csv"
    try:
        scores = pd.read_csv(path, na_values=["null"])
    except Exception:
        return None
    scores = scores[(scores["parse_status"] == "ok") & (scores["status"] == "scored")]
    return scores.rename(columns={"id": "event_id"})[["event_id", "analyst_pushback", "expected_investor_reaction"]]


def lead_frame(model: str) -> pd.DataFrame | None:
    base, scores = base_sample(), lead_scores(model)
    if base is None or scores is None:
        return None
    frame = base.merge(scores, on="event_id", how="inner")
    frame["pushback"] = frame["analyst_pushback"].map(PUSHBACK)
    frame["reaction"] = frame["expected_investor_reaction"].map(REACTION)
    return frame


def section(number: int, title: str, minutes: str):
    st.markdown(f"### {number}. {title}")
    st.caption(f"About {minutes}")


def render():
    st.markdown("## Does an LLM's reading of an earnings call predict the stock's reaction?")
    st.markdown(
        "**Team Magic · FIN331, fall 2026.** Q2 2026 S&P 500 earnings calls. Outcome: **CAR[0,1]**, the "
        "abnormal return on the call day and the next trading day (Fama–French 5 factors).")

    # 1 ------------------------------------------------------------------
    section(1, "The question and the design", "2 minutes")
    c = st.columns(3)
    c[0].metric("Cohort events", "499", border=True, help="S&P 500 roster of June 30, 2026; calendar Q2 2026 quarters.")
    c[1].metric("Calls after the models' training cutoff", "395", border=True,
                help="Of 474 matched Capital IQ transcripts. Earlier calls could be in a model's training data.")
    c[2].metric("Events in the models", "304–336", border=True,
                help="After timing, day-0 and complete-data filters. Missing values are dropped, never filled.")
    st.markdown(
        "Three nested regressions on the same events, as Professor Bowen suggested:\n"
        "1. **Fundamentals:** EPS surprise, size, price-to-book, 52-week return, beta.\n"
        "2. **+ Dictionary text:** Loughran–McDonald sentiment (whole call, prepared remarks, analyst "
        "questions), uncertainty words, analyst \"congratulations\".\n"
        "3. **+ LLM variables:** five questions a dictionary can't answer (guidance specificity and revision, "
        "Q&A evasiveness, one-off attribution, analyst concern focus).\n\n"
        "The test is **out of sample**: fit on the earliest 60% of calls, predict the latest 40%. Every rule "
        "was written down in `specs_tried.md` before the results. The transcripts were scored by local "
        "models on Professor Bowen's computer, so the licensed text never left it.")

    # 2 ------------------------------------------------------------------
    section(2, "The pre-specified answer: not supported", "2 minutes")
    try:
        runs = pd.read_csv(OUT / "model_runs.csv")
        runs = runs[runs["sample"] == "primary"].sort_values("run")
    except Exception:
        runs = None
    if runs is not None and len(runs) == 3:
        r1, r2, r3 = (runs.iloc[i] for i in range(3))
        c = st.columns(2)
        c[0].metric("In-sample R², Run 1 → 2 → 3", "{:.3f} → {:.3f} → {:.3f}".format(
            r1["in_sample_r2"], r2["in_sample_r2"], r3["in_sample_r2"]), border=True,
            help="Each language block is jointly significant in-sample (clustered Wald p = {:.4f} and {:.4f}).".format(
                r2["block_wald_p"], r3["block_wald_p"]))
        c[1].metric("Holdout R², Run 1 → 2 → 3", "{:.3f} → {:.3f} → {:.3f}".format(
            r1["out_of_sample_r2"], r2["out_of_sample_r2"], r3["out_of_sample_r2"]), border=True,
            help="Shuffled scores do at least as well in {:.0%} and {:.0%} of placebo draws.".format(
                r2["placebo_share_at_least_actual"], r3["placebo_share_at_least_actual"]))
        st.altair_chart(charts.run_metrics_chart(runs), width="stretch")
        st.markdown(
            "Language variables **fit the past better but predict new calls worse**. Adding the dictionary block "
            "and then the LLM block lowers holdout R² each time, and shuffled scores do as well in "
            "{:.0%} and {:.0%} of placebo draws. The pre-registered answer is **not supported**.".format(
                r2["placebo_share_at_least_actual"], r3["placebo_share_at_least_actual"]))
    else:
        st.info("Run results file not found.")

    # 3 ------------------------------------------------------------------
    section(3, "Exploring: 20 new questions, 3 models", "3 minutes")
    st.markdown(
        "Professor Bowen scored 20 more questions with **Gemma 4, gpt-oss-20b and Qwen3.5-27B**. These are "
        "**exploratory**: written after seeing the results. So we fixed the rule for a *lead* before any "
        "score arrived: the question must improve holdout predictions, survive the multiple-testing "
        "adjustment, and do both with the same sign in **at least 2 of the 3 models**.")
    leads = None
    try:
        leads = exploratory.proposed_leads(exploratory.load_screen(SCREEN)["one_at_a_time"])
    except Exception:
        pass
    if leads is not None:
        n_lead = leads.loc[leads["proposed_lead"], "variable"].nunique()
        st.markdown(f"**{n_lead} of 20 questions are leads.** Both pass for Gemma 4 and Qwen3.5, not gpt-oss.")
    a, b = st.columns(2, gap="large")
    for column, model in zip((a, b), LEAD_MODELS):
        frame = lead_frame(model)
        with column:
            st.markdown(f"**{LEAD_MODELS[model]}**")
            if frame is None:
                st.info("Score file not found.")
                continue
            st.markdown("Analysts openly push back on management")
            st.altair_chart(charts.group_mean_chart(frame, "pushback", "car_0_1_pct", "CAR[0,1] (%)"),
                            width="stretch")
            st.markdown("Overall read: better or worse than investors expected? (Q20)")
            st.altair_chart(charts.group_mean_chart(frame, "reaction", "car_0_1_pct", "CAR[0,1] (%)"),
                            width="stretch")
    st.caption("Raw averages of CAR[0,1] on the 336-event sample; bars show 95% intervals, and the end "
               "categories have few calls (hover for counts). Controlled estimates: about −1.7 to −1.9 pp per "
               "pushback step and +2.6 to +2.7 pp per Q20 step, with fundamentals and dictionary measures held "
               "fixed (`specs_tried.md` run 22).")

    # 4 ------------------------------------------------------------------
    section(4, "How much to believe it, and what we learned", "2 minutes")
    st.markdown(
        "- **Analyst pushback looks like a new signal.** It correlates at most 0.12 with anything we already "
        "measured.\n"
        "- **Q20 partly re-measures something we had.** It correlates 0.46 with our earlier guidance-revision "
        "variable.\n"
        "- **Robustness:** with our original five LLM variables added to the controls, both effects shrink "
        "but keep their sign and still help the holdout. Formally, neither is a lead there.\n"
        "- **Human spot check (Cammy, 12 calls chosen where models disagree):** Gemma matched her read on 10, "
        "gpt-oss and Qwen on 6 each. Qwen, one of the two lead models, was the weaker match.\n"
        "- **Limits:** a 2-week holdout we had already seen, the two most similar models carrying the result, "
        "and one scoring run per call.")
    st.success(
        "**Takeaway.** Our pre-specified LLM variables did not predict the market's reaction out of sample. "
        "Exploring further, an LLM's read of *analyst pushback*, and its overall *better-or-worse-than-expected* "
        "judgment, are two leads worth testing on the next earnings season.", icon="✅")
    st.caption("Details: *Results* and *New questions* tabs · `specs_tried.md` · "
               "github.com/fin331teammagic/magic")
