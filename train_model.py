import json
import os
import joblib
import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns

from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)
from sklearn.model_selection import GridSearchCV, GroupKFold, StratifiedKFold, cross_val_score, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder
from sklearn.tree import DecisionTreeClassifier, export_text, plot_tree

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_PATH = os.path.join(BASE_DIR, "complaints.csv")
MODEL_PATH = os.path.join(BASE_DIR, "decision_tree_model.pkl")
METRICS_PATH = os.path.join(BASE_DIR, "metrics.json")

LABELS = ["Low", "Medium", "High"]
TEXT_COL = "Complaint_Text"
CAT_COLS = ["Complaint_Type", "Severity", "Urgency", "Customer_Tier"]
FEATURE_COLS = [TEXT_COL] + CAT_COLS


def build_preprocessor() -> ColumnTransformer:
    return ColumnTransformer(
        transformers=[
            (
                "text",
                TfidfVectorizer(
                    stop_words="english",
                    ngram_range=(1, 2),
                    max_features=800,
                    min_df=2,
                ),
                TEXT_COL,
            ),
            (
                "cat",
                OneHotEncoder(handle_unknown="ignore"),
                CAT_COLS,
            ),
        ]
    )


def main() -> None:
    raw_df = pd.read_csv(DATA_PATH)
    df = (
        raw_df.drop_duplicates(subset=FEATURE_COLS)
        .dropna(subset=FEATURE_COLS + ["Priority"])
        .copy()
    )

    if "Base_Template" not in df.columns:
        df["Base_Template"] = df["Complaint_Text"]

    print(f"Raw rows: {len(raw_df)} | Deduplicated content rows: {len(df)}")

    sns.set_theme(style="whitegrid")
    plt.figure(figsize=(6, 4))
    sns.countplot(
        data=df,
        x="Priority",
        order=LABELS,
        palette=["#2E7D32", "#ED6C02", "#D32F2F"],
    )
    plt.title("Customer Complaint Priority Distribution")
    plt.tight_layout()
    plt.savefig(os.path.join(BASE_DIR, "eda_priority_distribution.png"), dpi=150)
    plt.close()

    plt.figure(figsize=(9, 5))
    sns.countplot(
        data=df,
        x="Complaint_Type",
        hue="Priority",
        hue_order=LABELS,
        palette="Set2",
    )
    plt.title("Complaint Type vs Priority Level")
    plt.xticks(rotation=20, ha="right")
    plt.tight_layout()
    plt.savefig(os.path.join(BASE_DIR, "eda_type_vs_priority.png"), dpi=150)
    plt.close()

    X = df[FEATURE_COLS]
    y = df["Priority"]
    groups = df["Base_Template"]

    gkf = GroupKFold(n_splits=5)
    dt_base = Pipeline(
        [
            ("prep", build_preprocessor()),
            ("clf", DecisionTreeClassifier(max_depth=6, min_samples_leaf=5, random_state=42)),
        ]
    )
    lr_base = Pipeline(
        [
            ("prep", build_preprocessor()),
            ("clf", LogisticRegression(max_iter=1000, random_state=42)),
        ]
    )
    rf_base = Pipeline(
        [
            ("prep", build_preprocessor()),
            ("clf", RandomForestClassifier(n_estimators=150, max_depth=10, min_samples_leaf=3, random_state=42)),
        ]
    )

    group_scores_dt = cross_val_score(dt_base, X, y, groups=groups, cv=gkf, scoring="accuracy")
    group_scores_lr = cross_val_score(lr_base, X, y, groups=groups, cv=gkf, scoring="accuracy")
    group_scores_rf = cross_val_score(rf_base, X, y, groups=groups, cv=gkf, scoring="accuracy")

    print("\n--- 5-Fold GroupKFold Accuracy (Unseen Templates) ---")
    print(f"Decision Tree:       {group_scores_dt.mean() * 100:.2f}% (+/- {group_scores_dt.std() * 100:.2f}%)")
    print(f"Logistic Regression: {group_scores_lr.mean() * 100:.2f}% (+/- {group_scores_lr.std() * 100:.2f}%)")
    print(f"Random Forest:       {group_scores_rf.mean() * 100:.2f}% (+/- {group_scores_rf.std() * 100:.2f}%)")

    param_grid = {
        "clf__max_depth": [5, 7, 10, None],
        "clf__min_samples_leaf": [3, 5, 10],
        "clf__ccp_alpha": [0.0, 0.002, 0.005],
    }
    grid = GridSearchCV(
        dt_base,
        param_grid=param_grid,
        cv=StratifiedKFold(n_splits=5, shuffle=True, random_state=42),
        scoring="f1_weighted",
        n_jobs=-1,
    )
    grid.fit(X, y)
    print("\nBest Decision Tree Params:", grid.best_params_)

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )
    best_model = grid.best_estimator_
    best_model.fit(X_train, y_train)
    y_pred = best_model.predict(X_test)

    acc = accuracy_score(y_test, y_pred)
    prec_wt = precision_score(y_test, y_pred, average="weighted", zero_division=0)
    rec_wt = recall_score(y_test, y_pred, average="weighted", zero_division=0)
    f1_wt = f1_score(y_test, y_pred, average="weighted", zero_division=0)

    report_dict = classification_report(y_test, y_pred, labels=LABELS, output_dict=True, zero_division=0)
    high_recall = report_dict["High"]["recall"]
    high_precision = report_dict["High"]["precision"]
    high_f1 = report_dict["High"]["f1-score"]

    print(f"\nHoldout Accuracy:      {acc * 100:.2f}%")
    print(f"Weighted Precision:    {prec_wt * 100:.2f}%")
    print(f"Weighted Recall:       {rec_wt * 100:.2f}%")
    print(f"Weighted F1-Score:     {f1_wt * 100:.2f}%")
    print(f"High-Priority Recall:  {high_recall * 100:.2f}%")
    print("\nClassification Report:")
    print(classification_report(y_test, y_pred, labels=LABELS, zero_division=0))

    cm = confusion_matrix(y_test, y_pred, labels=LABELS)
    print("Confusion Matrix (rows=Actual, cols=Predicted):\n", cm)

    plt.figure(figsize=(6, 5))
    sns.heatmap(
        cm,
        annot=True,
        fmt="d",
        cmap="Blues",
        xticklabels=LABELS,
        yticklabels=LABELS,
    )
    plt.title("Decision Tree Confusion Matrix")
    plt.xlabel("Predicted Priority")
    plt.ylabel("Actual Priority")
    plt.tight_layout()
    plt.savefig(os.path.join(BASE_DIR, "confusion_matrix.png"), dpi=150)
    plt.close()

    prep = best_model.named_steps["prep"]
    clf = best_model.named_steps["clf"]
    feature_names = prep.get_feature_names_out()

    plt.figure(figsize=(20, 9))
    plot_tree(
        clf,
        feature_names=feature_names,
        class_names=clf.classes_,
        filled=True,
        rounded=True,
        max_depth=3,
        fontsize=8,
    )
    plt.title("Decision Tree Structure (Top 3 Levels)")
    plt.tight_layout()
    plt.savefig(os.path.join(BASE_DIR, "decision_tree_plot.png"), dpi=150)
    plt.close()

    rules_text = export_text(clf, feature_names=list(feature_names), max_depth=4)
    with open(os.path.join(BASE_DIR, "decision_tree_rules.txt"), "w", encoding="utf-8") as f:
        f.write(rules_text)

    best_model.fit(X, y)
    joblib.dump(best_model, MODEL_PATH)

    metrics_payload = {
        "total_dataset_rows": int(len(raw_df)),
        "deduplicated_rows": int(len(df)),
        "train_split_rows": int(len(X_train)),
        "test_split_rows": int(len(X_test)),
        "holdout_accuracy": round(float(acc), 4),
        "weighted_precision": round(float(prec_wt), 4),
        "weighted_recall": round(float(rec_wt), 4),
        "weighted_f1": round(float(f1_wt), 4),
        "high_priority_precision": round(float(high_precision), 4),
        "high_priority_recall": round(float(high_recall), 4),
        "high_priority_f1": round(float(high_f1), 4),
        "group_cv_dt_mean": round(float(group_scores_dt.mean()), 4),
        "group_cv_dt_std": round(float(group_scores_dt.std()), 4),
        "group_cv_lr_mean": round(float(group_scores_lr.mean()), 4),
        "group_cv_rf_mean": round(float(group_scores_rf.mean()), 4),
        "best_params": grid.best_params_,
    }
    with open(METRICS_PATH, "w", encoding="utf-8") as f:
        json.dump(metrics_payload, f, indent=2)

    print(f"\nSaved model to {MODEL_PATH} and metrics to {METRICS_PATH}")


if __name__ == "__main__":
    main()