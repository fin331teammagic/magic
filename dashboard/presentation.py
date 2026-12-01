"""Presentation page: the project's story for a 9-10 minute talk.

Presentation only. Every number is read from committed files in
``outputs/`` (Cammy's spot check is quoted from ``specs_tried.md`` run 24).
The two bar charts are raw averages of CAR[0,1] by score, which Altair
computes; no model is estimated here.
"""

from __future__ import annotations

import html
from pathlib import Path

import pandas as pd
import streamlit as st

import charts

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs"
RUN1 = ["eps_surprise_pct", "log_market_cap", "price_to_book", "return_52w_pct", "beta_252d"]
RUN2 = ["transcript_sentiment", "management_prepared_sentiment", "analyst_question_sentiment",
        "uncertainty_word_proportion", "congratulations_mentioned"]
LEAD_MODELS = {"gemma4": "Gemma 4", "qwen35_27b": "Qwen3.5"}
PUSHBACK = {0: "None", 1: "One analyst", 2: "Two or more"}
REACTION = {-1: "Worse", 0: "As expected", 1: "Better"}

BLOCKS = [
    ("Fundamentals", [
        ("eps_surprise_pct", "EPS surprise"), ("log_market_cap", "Log market cap"),
        ("price_to_book", "Price-to-book"), ("price_change_52w_pct", "52-week return"), ("beta", "Beta")]),
    ("Dictionary text (Loughran–McDonald)", [
        ("transcript_sentiment", "Sentiment, whole call"),
        ("management_prepared_sentiment", "Sentiment, prepared remarks"),
        ("analyst_question_sentiment", "Sentiment, analyst questions"),
        ("uncertainty_word_proportion", "Uncertainty words"),
        ("congratulations_mentioned", "Analyst says “congratulations”")]),
    ("LLM variables (Gemma 4)", [
        ("guidance_specificity", "Guidance specificity"), ("guidance_revision", "Guidance revision (cut → raise)"),
        ("qa_evasiveness", "Q&A evasiveness"), ("one_off_attribution", "Blames one-off items"),
        ("analyst_concern_focus", "Analyst concern focus")]),
]
ESTIMATORS = {"ols": "OLS", "ridge": "Ridge", "lasso": "Lasso"}

CSS = """
<style>
.block-container {max-width: 1100px; padding-top: 2.2rem;}
.pres-kicker {text-transform: uppercase; letter-spacing: .08em; font-size: .8rem; font-weight: 700;
  opacity: .6; margin: 2.6rem 0 .1rem 0;}
.pres-lede {font-size: 1.15rem; line-height: 1.55; max-width: 60rem;}
table.reg {border-collapse: collapse; margin: .4rem auto 0 auto; font-size: .95rem; min-width: 560px;}
table.reg td, table.reg th {padding: .18rem .9rem; border: none !important; text-align: center;}
table.reg tr {border: none !important; background: transparent !important;}
table.reg td:first-child, table.reg th:first-child {text-align: left;}
table.reg thead th {border-top: 2px solid currentColor !important; border-bottom: 1px solid currentColor !important; font-weight: 700;}
table.reg tr.block td {font-weight: 700; padding-top: .7rem; font-size: .85rem; text-transform: uppercase;
  letter-spacing: .04em; opacity: .7;}
table.reg tr.se td {font-size: .8rem; opacity: .6; padding-top: 0;}
table.reg tr.first-stat td {border-top: 1px solid currentColor !important; padding-top: .45rem;}
table.reg tr.last td {border-bottom: 2px solid currentColor !important; padding-bottom: .4rem;}
table.reg td.sig {font-weight: 700;}
.reg-wrap {overflow-x: auto;}
.pres-howto {border-left: 3px solid #2a78d6; padding: .35rem 0 .35rem .8rem; margin: .8rem 0; font-size: .95rem;
  line-height: 1.5;}
.pres-step-n {font-size: 1.6rem; font-weight: 700; color: #2a78d6; line-height: 1;}
.reg-note {font-size: .8rem; opacity: .65; text-align: center; margin-top: .4rem;}
</style>
"""


def stars(p: float) -> str:
    return "***" if p < 0.01 else "**" if p < 0.05 else "*" if p < 0.10 else ""


@st.cache_data
def load_runs():
    try:
        coefs = pd.read_csv(OUT / "model_coefficients.csv")
        runs = pd.read_csv(OUT / "model_runs.csv")
    except Exception:
        return None, None
    coefs, runs = coefs[coefs["sample"] == "primary"], runs[runs["sample"] == "primary"].sort_values("run")
    return (coefs, runs) if len(runs) == 3 else (None, None)


@st.cache_data
def load_penalized():
    try:
        return pd.read_csv(OUT / "penalized_runs.csv")
    except Exception:
        return None


def regression_html(coefs: pd.DataFrame, runs: pd.DataFrame) -> str:
    """Three-column OLS table: coefficient per 1 SD, clustered SE below, stars by p."""
    cells = coefs.set_index(["variable", "run"])
    rows = ["<thead><tr><th></th><th>(1) Fundamentals</th><th>(2) + Dictionary</th><th>(3) + LLM</th></tr></thead>",
            "<tbody>"]
    for block, variables in BLOCKS:
        rows.append(f'<tr class="block"><td colspan="4">{html.escape(block)}</td></tr>')
        for variable, label in variables:
            top, bottom = [f"<td>{html.escape(label)}</td>"], ["<td></td>"]
            for run in (1, 2, 3):
                if (variable, run) not in cells.index:
                    top.append("<td></td>")
                    bottom.append("<td></td>")
                    continue
                c = cells.loc[(variable, run)]
                sd = c["coef_per_sd"] / c["coef"] if c["coef"] else 0.0
                mark = stars(c["p_value"])
                top.append(f'<td class="{"sig" if mark else ""}">{c["coef_per_sd"]:+.2f}{mark}</td>'.replace("-", "−"))
                bottom.append(f"<td>({c['std_error'] * abs(sd):.2f})</td>")
            rows += ["<tr>" + "".join(top) + "</tr>", '<tr class="se">' + "".join(bottom) + "</tr>"]
    r = {int(row["run"]): row for _, row in runs.iterrows()}
    stats = [
        ("Events", [f"{int(r[i]['in_sample_n'])}" for i in (1, 2, 3)]),
        ("R²", [f"{r[i]['in_sample_r2']:.3f}" for i in (1, 2, 3)]),
        ("Adjusted R²", [f"{r[i]['in_sample_adj_r2']:.3f}" for i in (1, 2, 3)]),
        ("Wald p, added block = 0", ["—"] + [f"{r[i]['block_wald_p']:.4f}" for i in (2, 3)]),
        ("Holdout R² (113 later calls)", [f"{r[i]['out_of_sample_r2']:.3f}".replace("-", "−") for i in (1, 2, 3)]),
    ]
    for k, (label, values) in enumerate(stats):
        cls = "first-stat" if k == 0 else "last" if k == len(stats) - 1 else ""
        rows.append(f'<tr class="{cls}"><td>{label}</td>' + "".join(f"<td>{v}</td>" for v in values) + "</tr>")
    rows.append("</tbody>")
    return '<div class="reg-wrap"><table class="reg">' + "".join(rows) + "</table></div>"


def significant_in_full_model(coefs: pd.DataFrame, level: float) -> list[str]:
    names = {v: label for _, variables in BLOCKS for v, label in variables}
    full = coefs[(coefs["run"] == 3) & (coefs["p_value"] < level)].sort_values("p_value")
    return [f"{names.get(v, v)} ({'+' if b > 0 else '−'}, p = {p:.3f})"
            for v, b, p in zip(full["variable"], full["coef"], full["p_value"])]


@st.cache_data
def base_sample() -> pd.DataFrame | None:
    """The 336-event base sample of the exploratory screen (runs 20-22), rebuilt with pandas."""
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


STEPS = [
    ("Collect the calls", "499 earnings announcements by S&amp;P 500 companies in summer 2026, with the call "
     "transcripts from Capital IQ."),
    ("Measure the reaction", "How much each stock moved beyond its normal expected return (given the market and "
     "other risk factors) on the call day and the next day: CAR[0,1]."),
    ("Turn each call into numbers", "Three ways: the company's fundamentals, words counted with a finance "
     "dictionary, and an AI (Gemma 4) answering five questions about the call."),
    ("Test on calls the model has not seen", "Fit on the earliest 60% of calls, then predict the latest 40%. "
     "The rules were written down first."),
]


def how_to_read(text: str):
    st.markdown(f'<div class="pres-howto"><b>How to read this:</b> {text}</div>', unsafe_allow_html=True)


def kicker(number: int, text: str):
    st.markdown(f'<div class="pres-kicker">{number} · {html.escape(text)}</div>', unsafe_allow_html=True)


def render():
    st.markdown(CSS, unsafe_allow_html=True)
    coefs, runs = load_runs()
    penalized = load_penalized()

    st.title("Can an AI's reading of an earnings call predict the stock's reaction?")
    st.markdown('<div class="pres-lede">Team Magic: Michelle, Cammy, Gus and Abby · FIN331, fall 2026. '
                "S&amp;P 500 earnings calls from calendar Q2 2026. Outcome: <b>CAR[0,1]</b>, the stock's "
                "abnormal return (Fama–French 5 factors) on the call day and the next trading day.</div>",
                unsafe_allow_html=True)

    st.markdown("#### What we did")
    steps = st.columns(4)
    for i, (column, (title, text)) in enumerate(zip(steps, STEPS), start=1):
        with column.container(border=True):
            st.markdown(f'<div class="pres-step-n">{i}</div><b>{title}</b><br>{text}', unsafe_allow_html=True)

    # 1 ------------------------------------------------------------------
    kicker(1, "Design")
    st.subheader("Three nested models on the same 304 events")
    c = st.columns(4)
    c[0].metric("S&P 500 earnings events", "499", border=True)
    c[1].metric("Calls after the AI's training cutoff", "395", border=True,
                help="Earlier calls could be in the model's training data, so they are left out.")
    c[2].metric("Events with complete data", "304", border=True, help="Missing values are dropped, never filled.")
    c[3].metric("Train → predict", "191 → 113", border=True,
                help="Earliest 60% of calls (day 0 through July 30) to fit; the later 40% to test.")
    b = st.columns(3)
    for column, (title, variables) in zip(b, BLOCKS):
        with column.container(border=True):
            st.markdown(f"**{title}**")
            st.markdown("\n".join(f"- {label}" for _, label in variables))
    st.caption("The LLM ran on Professor Bowen's computer, so the licensed Capital IQ transcripts never left it. "
               "The main test's rules were written down in `specs_tried.md` before any results.")

    # 2 ------------------------------------------------------------------
    kicker(2, "Regression table")
    st.subheader("In sample, both text blocks are jointly significant")
    if coefs is None:
        st.info("Run results not found.")
    else:
        st.markdown(regression_html(coefs, runs), unsafe_allow_html=True)
        st.markdown('<div class="reg-note">OLS with an intercept. Coefficients are the change in CAR[0,1], in '
                    "percentage points, for a one-SD increase. Standard errors clustered by announcement day "
                    "(day 0) in parentheses. * p &lt; 0.10, ** p &lt; 0.05, *** p &lt; 0.01.</div>",
                    unsafe_allow_html=True)
        how_to_read("each column is one model, adding a group of variables. Each number is how many percentage "
                    "points the stock's two-day reaction changes when that variable rises by a typical amount "
                    "(+ up, − down). Stars mean the effect is unlikely to be luck. <b>R²</b> is how much of the "
                    "reaction the model explains on the calls it was fit on; <b>holdout R²</b> is the same on "
                    "the 113 later calls it never saw, where 0 means no better than guessing the average.")
        five, ten = significant_in_full_model(coefs, 0.05), significant_in_full_model(coefs, 0.10)
        st.markdown("**Significant in the full model (3):** at 5%, " + "; ".join(five) + ". Also at 10%: "
                    + "; ".join(x for x in ten if x not in five) + ".")

    # 3 ------------------------------------------------------------------
    kicker(3, "Out of sample")
    st.subheader("Out of sample, OLS gets worse; ridge finds a faint signal")
    if penalized is not None and runs is not None:
        table = (penalized.pivot(index="run", columns="estimator", values="out_of_sample_r2")
                 [list(ESTIMATORS)].rename(columns=ESTIMATORS))
        table.index = ["(1) Fundamentals", "(2) + Dictionary", "(3) + LLM"]
        left, right = st.columns([1, 1], gap="large")
        with left:
            how_to_read("<b>OLS</b> is the standard regression. <b>Ridge</b> shrinks every coefficient toward "
                        "zero so the model can't memorize noise. <b>Lasso</b> shrinks harder and drops variables "
                        "that don't help. Higher is better; 0 means no better than guessing the average.")
            st.markdown("**Holdout R² on the 113 later calls, by estimator**")
            st.dataframe(table.style.format("{:.3f}"), width="stretch")
            st.caption("Penalties chosen by time-ordered cross-validation inside the training set. Ridge is our "
                       "pre-registered robustness check; lasso and the ridge placebo are exploratory "
                       "(`specs_tried.md` Amendment 7).")
        p = penalized.set_index(["estimator", "run"])
        r = {int(row["run"]): row for _, row in runs.iterrows()}
        with right:
            st.markdown(
                f"- **OLS (the pre-registered test):** each text block makes predictions *worse*, "
                f"{r[1]['out_of_sample_r2']:.3f} → {r[2]['out_of_sample_r2']:.3f} → "
                f"{r[3]['out_of_sample_r2']:.3f}. Shuffled scores do as well in "
                f"{r[2]['placebo_share_at_least_actual']:.0%} and {r[3]['placebo_share_at_least_actual']:.0%} "
                "of placebo draws.\n"
                f"- **Ridge** shrinks the coefficients, and then the text helps: "
                f"{p.loc[('ridge', 1), 'out_of_sample_r2']:.3f} → {p.loc[('ridge', 2), 'out_of_sample_r2']:.3f} → "
                f"{p.loc[('ridge', 3), 'out_of_sample_r2']:.3f}. Shuffled LLM scores reach that in only "
                f"{p.loc[('ridge', 3), 'placebo_share_at_least_actual']:.1%} of draws. But it only ties "
                f"fundamentals-only OLS ({r[1]['out_of_sample_r2']:.3f}).\n"
                "- **Lasso** keeps **no variable at all** in any model, so it just predicts the average.")
            st.error("**Pre-registered answer: not supported.** The OLS test fails. Ridge hints at a small "
                     "signal, but on a 2-week holdout and with a check we added after seeing results, that is "
                     "a lead, not a finding.", icon="✖️")
    else:
        st.info("Estimator comparison not found.")

    # 4 ------------------------------------------------------------------
    kicker(4, "Exploring")
    st.subheader("20 new questions, 3 AI models: two leads")
    st.markdown(
        "After the main test, Professor Bowen scored 20 more questions with Gemma 4, gpt-oss-20b and "
        "Qwen3.5-27B. Because this came *after* seeing results, we set a strict rule first: a question is a "
        "**lead** only if it improves holdout predictions, survives the multiple-testing adjustment, beats "
        "shuffled scores, and does all of that with the same sign in **at least 2 of the 3 models**.")
    how_to_read("each bar is the average two-day stock reaction for calls where the AI saw no, one, or two or "
                "more analysts openly challenge management. The thin line shows the uncertainty. The same "
                "question is scored by two different AI models.")
    a, b = st.columns(2, gap="large")
    for column, model in zip((a, b), LEAD_MODELS):
        frame = lead_frame(model)
        with column:
            st.markdown(f"**Analysts openly push back on management · {LEAD_MODELS[model]}**")
            if frame is None:
                st.info("Score file not found.")
                continue
            st.altair_chart(charts.group_mean_chart(frame, "pushback", "car_0_1_pct", "CAR[0,1] (%)"),
                            width="stretch")
    st.markdown("**Lead 1, analyst pushback:** about −1.7 to −1.9 pp per step, with fundamentals and dictionary "
                "measures held fixed. **Lead 2, the AI's overall read** (better or worse than investors "
                "expected): about +2.6 to +2.7 pp per step. Both pass for Gemma 4 and Qwen3.5, not gpt-oss.")
    st.caption("Bars: raw average CAR[0,1] by score on 336 events, with 95% intervals; few calls sit in the end "
               "groups (hover for counts). Controlled estimates from `specs_tried.md` run 22.")

    # 5 ------------------------------------------------------------------
    kicker(5, "Conclusion")
    st.subheader("What we learned")
    left, right = st.columns(2, gap="large")
    with left:
        st.markdown(
            "**How much to believe the leads**\n"
            "- Pushback looks genuinely new: it correlates at most 0.12 with anything we already measured.\n"
            "- The overall read partly repeats guidance revision (correlation 0.46).\n"
            "- Cammy read 12 calls where the models disagreed: Gemma matched her on 10, Qwen on 6.\n"
            "- The holdout is only 2 weeks, and we had already seen it.")
    with right:
        st.success("**Takeaway.** Our pre-registered test says the LLM variables do not predict the market's "
                   "reaction to new calls. Penalized regression and the new questions point to small signals "
                   "(ridge, *analyst pushback*, the AI's *overall read*) worth testing on the next earnings "
                   "season.", icon="✅")
    st.caption("Everything else (data, checks, every run) is on the **Full project dashboard** page above, and in "
               "github.com/fin331teammagic/magic.")
