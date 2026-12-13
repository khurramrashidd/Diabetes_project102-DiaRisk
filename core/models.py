"""Model training, honest evaluation and explanations. No Streamlit imports.

Every number shown in the app comes from data the model did NOT see while training (a fixed, stratified
25% test split), plus 5-fold cross-validation on the small Pima set. v1 showed training accuracy and
labelled a cross-validated ROC AUC as "accuracy"; both are corrected here.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, brier_score_loss, confusion_matrix, roc_auc_score,
                             roc_curve)
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier

from . import data

SEED = 42
TEST_SIZE = 0.25
DATASETS = ("pima", "brfss")
MODEL_KEYS = ("lr", "tree", "rf", "hgb")      # logistic regression, decision tree, random forest, boosting
RISK_MODEL = "lr"                              # used for the risk checks: well calibrated and explainable


def features(dataset: str, full: bool = False) -> list[str]:
    """Columns a model uses. full=False: the questions the risk check asks; full=True: every column."""
    if dataset == "pima":
        return list(data.PIMA_FEATURES if full else data.PIMA_RISK)
    return list(data.BRFSS_ALL if full else data.BRFSS_FEATURES)


def load(dataset: str) -> pd.DataFrame:
    return data.load_pima() if dataset == "pima" else data.load_brfss()


def make_model(key: str, dataset: str):
    big = dataset == "brfss"
    if key == "lr":
        return Pipeline([("impute", SimpleImputer(strategy="median")), ("scale", StandardScaler()),
                         ("model", LogisticRegression(max_iter=2000))])
    if key == "tree":
        return Pipeline([("impute", SimpleImputer(strategy="median")),
                         ("model", DecisionTreeClassifier(max_depth=4, min_samples_leaf=200 if big else 10,
                                                          random_state=SEED))])
    if key == "rf":
        return Pipeline([("impute", SimpleImputer(strategy="median")),
                         ("model", RandomForestClassifier(
                             n_estimators=150 if big else 300, min_samples_leaf=20 if big else 3,
                             max_samples=0.1 if big else None, n_jobs=-1, random_state=SEED))])
    if key == "hgb":
        if big:
            return HistGradientBoostingClassifier(max_iter=200, learning_rate=0.05, max_leaf_nodes=15,
                                                  random_state=SEED)
        return HistGradientBoostingClassifier(max_iter=150, learning_rate=0.05, max_depth=3,
                                              min_samples_leaf=20, random_state=SEED)
    raise KeyError(key)


@dataclass
class Split:
    X_train: pd.DataFrame
    X_test: pd.DataFrame
    y_train: pd.Series
    y_test: pd.Series


def split(df: pd.DataFrame, cols: list[str]) -> Split:
    X = df[cols].astype(float)
    y = df[data.TARGET].astype(int)
    Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=TEST_SIZE, stratify=y, random_state=SEED)
    return Split(Xtr, Xte, ytr, yte)


@dataclass
class Fitted:
    dataset: str
    key: str
    cols: list[str]
    model: object
    split: Split
    p_test: np.ndarray
    metrics: dict = field(default_factory=dict)

    @property
    def base_rate(self) -> float:
        return float(self.split.y_train.mean())

    def predict(self, row: dict) -> float:
        x = pd.DataFrame([{c: row.get(c, np.nan) for c in self.cols}], columns=self.cols).astype(float)
        return float(self.model.predict_proba(x)[0, 1])

    def predict_frame(self, X: pd.DataFrame) -> np.ndarray:
        return self.model.predict_proba(X[self.cols].astype(float))[:, 1]


def threshold_metrics(y: np.ndarray, p: np.ndarray, thr: float = 0.5) -> dict:
    y = np.asarray(y).astype(int)
    pred = (np.asarray(p) >= thr).astype(int)
    tn, fp, fn, tp = confusion_matrix(y, pred, labels=[0, 1]).ravel()
    sens = tp / (tp + fn) if (tp + fn) else 0.0
    spec = tn / (tn + fp) if (tn + fp) else 0.0
    ppv = tp / (tp + fp) if (tp + fp) else 0.0
    return {"accuracy": float(accuracy_score(y, pred)), "sensitivity": float(sens), "specificity": float(spec),
            "balanced": float((sens + spec) / 2), "ppv": float(ppv),
            "tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)}


def fit(dataset: str, key: str = RISK_MODEL, full: bool = False, cv: bool | None = None) -> Fitted:
    cols = features(dataset, full)
    sp = split(load(dataset), cols)
    model = make_model(key, dataset)
    model.fit(sp.X_train, sp.y_train)
    p = model.predict_proba(sp.X_test)[:, 1]
    m = {"auc": float(roc_auc_score(sp.y_test, p)), "brier": float(brier_score_loss(sp.y_test, p)),
         "train_accuracy": float(accuracy_score(sp.y_train, model.predict(sp.X_train))),
         "n_train": int(len(sp.y_train)), "n_test": int(len(sp.y_test))}
    m.update(threshold_metrics(sp.y_test, p, 0.5))
    if cv if cv is not None else dataset == "pima":
        X = pd.concat([sp.X_train, sp.X_test])
        y = pd.concat([sp.y_train, sp.y_test])
        scores = cross_val_score(make_model(key, dataset), X, y, scoring="roc_auc",
                                 cv=StratifiedKFold(5, shuffle=True, random_state=SEED))
        m["cv_auc"], m["cv_auc_sd"] = float(scores.mean()), float(scores.std())
    return Fitted(dataset, key, cols, model, sp, p, m)


def v1_replica() -> dict:
    """What the old app did: entropy tree, depth 3, six features, zeros kept as values, 70/30 split.

    Returns the accuracy it displayed (on training data) next to its accuracy on the held-out 30%.
    """
    df = data.load_pima(raw=True)
    cols = ["Glucose", "BloodPressure", "Insulin", "BMI", "DiabetesPedigreeFunction", "Age"]
    Xtr, Xte, ytr, yte = train_test_split(df[cols], df[data.TARGET], test_size=0.3, random_state=1)
    clf = DecisionTreeClassifier(criterion="entropy", max_depth=3, random_state=0).fit(Xtr, ytr)
    return {"shown": float(accuracy_score(ytr, clf.predict(Xtr))),
            "unseen": float(accuracy_score(yte, clf.predict(Xte))),
            "unseen_auc": float(roc_auc_score(yte, clf.predict_proba(Xte)[:, 1]))}


# ---------------------------------------------------------------- explanations (logistic regression)
def _lr_parts(f: Fitted):
    pipe = f.model
    if not isinstance(pipe, Pipeline) or not isinstance(pipe.named_steps.get("model"), LogisticRegression):
        raise TypeError("explanations need the logistic-regression risk model")
    return pipe.named_steps["impute"], pipe.named_steps["scale"], pipe.named_steps["model"]


def explain(f: Fitted, row: dict) -> pd.DataFrame:
    """Each answer's push on the risk, in log-odds, compared with an average person in the data.

    For logistic regression this is exact: logit = intercept + sum(coef_j * z_j), z = standardised value.
    Positive = raises risk. Returns columns feature, value (as used, after filling unknowns), contribution.
    """
    imp, sc, lr = _lr_parts(f)
    x = pd.DataFrame([{c: row.get(c, np.nan) for c in f.cols}], columns=f.cols).astype(float)
    filled = imp.transform(x)
    z = sc.transform(filled)[0]
    contrib = lr.coef_[0] * z
    out = pd.DataFrame({"feature": f.cols, "value": filled[0], "contribution": contrib})
    return out.reindex(out["contribution"].abs().sort_values(ascending=False).index).reset_index(drop=True)


def average_person_risk(f: Fitted) -> float:
    """Risk the model gives a person with every answer at the data average (the explanation's baseline)."""
    _, _, lr = _lr_parts(f)
    return float(1 / (1 + np.exp(-lr.intercept_[0])))


def odds_ratios(f: Fitted) -> pd.DataFrame:
    """Odds ratio per one standard deviation (continuous) - for the model lab table."""
    _, sc, lr = _lr_parts(f)
    return pd.DataFrame({"feature": f.cols, "coef": lr.coef_[0], "sd": sc.scale_,
                         "odds_ratio_per_sd": np.exp(lr.coef_[0])})


def sweep(f: Fitted, row: dict, feature: str, values) -> pd.DataFrame:
    """Risk as one answer changes and the rest stay fixed (the what-if curve)."""
    rows = []
    for v in values:
        r = dict(row)
        r[feature] = float(v)
        rows.append(r)
    X = pd.DataFrame(rows, columns=f.cols).astype(float)
    return pd.DataFrame({"value": list(values), "risk": f.predict_frame(X)})


def risk_band(p: float, base: float) -> str:
    """Compare with the average in the data: below half of it = lower, above 1.5x = higher."""
    if p < 0.5 * base:
        return "band_lower"
    if p > 1.5 * base:
        return "band_higher"
    return "band_average"


# ---------------------------------------------------------------- model-lab helpers
def roc(f: Fitted) -> pd.DataFrame:
    fpr, tpr, thr = roc_curve(f.split.y_test, f.p_test)
    return pd.DataFrame({"fpr": fpr, "tpr": tpr, "threshold": thr})


def calibration(f: Fitted, bins: int = 10) -> pd.DataFrame:
    """Mean predicted vs observed rate in equal-size groups of the test set."""
    d = pd.DataFrame({"p": f.p_test, "y": f.split.y_test.to_numpy()})
    q = min(bins, max(2, len(d) // 20))
    d["bin"] = pd.qcut(d["p"].rank(method="first"), q, labels=False)
    g = d.groupby("bin").agg(predicted=("p", "mean"), observed=("y", "mean"), n=("y", "size")).reset_index()
    return g


def importance(f: Fitted, max_rows: int = 4000) -> pd.DataFrame:
    """Permutation importance on (a sample of) the test set: drop in ROC AUC when a column is shuffled."""
    X, y = f.split.X_test, f.split.y_test
    if len(X) > max_rows:
        X = X.sample(max_rows, random_state=SEED)
        y = y.loc[X.index]
    r = permutation_importance(f.model, X, y, scoring="roc_auc", n_repeats=5, random_state=SEED, n_jobs=1)
    out = pd.DataFrame({"feature": f.cols, "importance": r.importances_mean, "sd": r.importances_std})
    return out.sort_values("importance", ascending=False).reset_index(drop=True)


def tree_model(f: Fitted):
    """The fitted DecisionTreeClassifier inside a 'tree' pipeline (for drawing)."""
    m = f.model.named_steps["model"] if isinstance(f.model, Pipeline) else f.model
    if not isinstance(m, DecisionTreeClassifier):
        raise TypeError("not a decision tree")
    return m
