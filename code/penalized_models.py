"""Ridge and lasso versions of nested Runs 1-3 (``specs_tried.md`` Amendment 7).

Ridge is the pre-specified robustness check of section 6; lasso is
EXPLORATORY. Same primary sample, winsorizing and 60/40 chronological split
as ``code/run_nested_models.py`` (runs 12-15). Predictors are standardized
with training means and SDs. The penalty is chosen inside the training set by
expanding-window cross-validation over 5 consecutive blocks of day-0 dates,
then the model is refit on the whole training set and scored once on the
holdout. For ridge Runs 2-3, a shuffled-score placebo (200 draws, seed 331)
shuffles the added block and re-chooses the penalty each draw. OLS is refit the same way as a check against ``model_runs.csv``.

    python code/penalized_models.py \
      --llm-scores outputs/llm_scores_real/q2_2026_llm_scores_v2.0_gemma4_after_cutoff395.csv
"""

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import Lasso, LinearRegression, Ridge

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_models as rm  # noqa: E402
import run_nested_models as nm  # noqa: E402

CV_BLOCKS = 5
PLACEBO_DRAWS = 200
GRIDS = {"ridge": np.logspace(-2, 5, 61), "lasso": np.logspace(-3, 1.5, 61)}
STATUS = {"ols": "pre-specified (runs 12-15)", "ridge": "pre-specified robustness (section 6)",
          "lasso": "EXPLORATORY (Amendment 7)"}


def make(estimator, alpha=None):
    if estimator == "ols":
        return LinearRegression()
    if estimator == "ridge":
        return Ridge(alpha=alpha)
    return Lasso(alpha=alpha, max_iter=100_000)


def matrix(frame, columns, bounds, center=None, scale=None):
    x = nm.design(frame, columns, bounds).drop(columns="const")
    if center is None:
        center, scale = x.mean(), x.std(ddof=0).replace(0, 1)
    return ((x - center) / scale).to_numpy(), center, scale


def cv_folds(train, blocks=CV_BLOCKS):
    """Expanding-window folds on consecutive blocks of training day-0 dates."""
    days = np.array(sorted(train["day0"].unique()))
    groups = np.array_split(days, blocks)
    for k in range(1, blocks):
        fit_mask = train["day0"].isin(np.concatenate(groups[:k])).to_numpy()
        val_mask = train["day0"].isin(groups[k]).to_numpy()
        yield fit_mask, val_mask


def choose_alpha(train, columns, bounds, estimator):
    y = train[rm.OUTCOME].to_numpy(dtype=float)
    scores = []
    for alpha in GRIDS[estimator]:
        mse = []
        for fit_mask, val_mask in cv_folds(train):
            x_fit, center, scale = matrix(train[fit_mask], columns, bounds)
            x_val, _, _ = matrix(train[val_mask], columns, bounds, center, scale)
            model = make(estimator, alpha).fit(x_fit, y[fit_mask])
            mse.append(np.mean((y[val_mask] - model.predict(x_val)) ** 2))
        scores.append(np.mean(mse))
    best = int(np.argmin(scores))
    return GRIDS[estimator][best], scores[best], best in (0, len(GRIDS[estimator]) - 1)


def placebo_share(train, test, number, estimator, actual_r2, draws=PLACEBO_DRAWS, seed=rm.SEED):
    """Share of draws, with the run's added block shuffled in training and holdout
    (penalty re-chosen each time), whose holdout R2 is at least the actual one."""
    rng = np.random.default_rng(seed)
    columns, added = nm.BLOCKS[number], nm.ADDED[number]
    hits = 0
    for _ in range(draws):
        tr, te = train.copy(), test.copy()
        tr[added] = tr[added].to_numpy()[rng.permutation(len(tr))]
        te[added] = te[added].to_numpy()[rng.permutation(len(te))]
        bounds = nm.bounds_for(tr)
        alpha, _, _ = choose_alpha(tr, columns, bounds, estimator)
        x_tr, center, scale = matrix(tr, columns, bounds)
        x_te, _, _ = matrix(te, columns, bounds, center, scale)
        y_tr, y_te = tr[rm.OUTCOME].to_numpy(dtype=float), te[rm.OUTCOME].to_numpy(dtype=float)
        err = y_te - make(estimator, alpha).fit(x_tr, y_tr).predict(x_te)
        hits += 1 - np.sum(err ** 2) / np.sum((y_te - y_tr.mean()) ** 2) >= actual_r2
    return hits / draws


def run(llm_scores, placebo_draws=PLACEBO_DRAWS):
    paths = (nm.DEFAULT_COHORT, nm.DEFAULT_DICTIONARY, nm.DEFAULT_DAY0, llm_scores)
    frame, _ = nm.load_sample(*paths, primary_only=True)
    train, test = rm.chronological_split(frame)
    bounds = nm.bounds_for(train)
    y_train = train[rm.OUTCOME].to_numpy(dtype=float)
    y_test = test[rm.OUTCOME].to_numpy(dtype=float)
    benchmark = np.sum((y_test - y_train.mean()) ** 2)
    runs, coefs = [], []
    for number, columns in nm.BLOCKS.items():
        x_train, center, scale = matrix(train, columns, bounds)
        x_test, _, _ = matrix(test, columns, bounds, center, scale)
        for estimator in ("ols", "ridge", "lasso"):
            alpha, cv_mse, at_edge = (np.nan, np.nan, False)
            if estimator != "ols":
                alpha, cv_mse, at_edge = choose_alpha(train, columns, bounds, estimator)
            model = make(estimator, alpha).fit(x_train, y_train)
            err = y_test - model.predict(x_test)
            nonzero = [c for c, b in zip(columns, model.coef_) if abs(b) > 1e-10]
            r2 = 1 - np.sum(err ** 2) / benchmark
            placebo = np.nan
            if estimator == "ridge" and number > 1 and placebo_draws:
                placebo = placebo_share(train, test, number, estimator, r2, placebo_draws)
            runs.append({
                "run": number, "label": nm.LABELS[number], "estimator": estimator, "status": STATUS[estimator],
                "n_features": len(columns), "train_n": len(train), "test_n": len(test),
                "alpha": alpha, "alpha_at_grid_edge": at_edge, "cv_mse": cv_mse,
                "out_of_sample_r2": r2, "placebo_share_at_least_actual": placebo,
                "rmse": np.sqrt(np.mean(err ** 2)),
                "n_nonzero": len(nonzero), "nonzero_variables": ";".join(nonzero),
            })
            for name, value in zip(columns, model.coef_):
                coefs.append({"run": number, "estimator": estimator, "variable": name,
                              "coef_per_train_sd": value})
    return pd.DataFrame(runs), pd.DataFrame(coefs)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--llm-scores", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, default=nm.DEFAULT_OUT)
    parser.add_argument("--placebo-draws", type=int, default=PLACEBO_DRAWS)
    args = parser.parse_args(argv)
    runs, coefs = run(args.llm_scores, args.placebo_draws)
    provenance = rm.provenance_fields(nm.DEFAULT_COHORT)
    runs = runs.assign(sample="primary", outcome=rm.OUTCOME, **provenance)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    runs.to_csv(args.out_dir / "penalized_runs.csv", index=False)
    coefs.to_csv(args.out_dir / "penalized_coefficients.csv", index=False)
    for r in runs.itertuples():
        print(f"Run {r.run} {r.estimator:5s} alpha={r.alpha:9.4g} edge={r.alpha_at_grid_edge!s:5s} "
              f"OOS R2={r.out_of_sample_r2:7.4f} placebo={r.placebo_share_at_least_actual:.3f} nonzero={r.n_nonzero}/{r.n_features} {r.nonzero_variables}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
