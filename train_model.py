import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import joblib

from sklearn.model_selection import train_test_split
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import OneHotEncoder
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.tree import DecisionTreeClassifier
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix

# 1. Load & Clean Dataset
df = pd.read_csv("complaints.csv").drop_duplicates().dropna()
print(f"Dataset loaded: {df.shape[0]} rows")

# 2. Save EDA Charts for Report
sns.set_theme(style="whitegrid")
plt.figure(figsize=(6, 4))
sns.countplot(data=df, x="Priority", order=["Low", "Medium", "High"], palette=["#2E7D32", "#ED6C02", "#D32F2F"])
plt.title("Customer Complaint Priority Distribution")
plt.tight_layout()
plt.savefig("eda_priority_distribution.png", dpi=150)
plt.close()

plt.figure(figsize=(9, 5))
sns.countplot(data=df, x="Complaint_Type", hue="Priority", hue_order=["Low", "Medium", "High"], palette="Set2")
plt.title("Complaint Type vs Priority Level")
plt.xticks(rotation=25, ha="right")
plt.tight_layout()
plt.savefig("eda_type_vs_priority.png", dpi=150)
plt.close()

# 3. Features: Text + Lightweight Context
X = df[["Complaint_Text", "Complaint_Type", "Customer_Tier"]]
y = df["Priority"]

preprocessor = ColumnTransformer(
    transformers=[
        ("text", TfidfVectorizer(stop_words="english", ngram_range=(1, 2), max_features=600), "Complaint_Text"),
        ("cat", OneHotEncoder(handle_unknown="ignore"), ["Complaint_Type", "Customer_Tier"])
    ]
)

model = Pipeline(steps=[
    ("preprocessor", preprocessor),
    ("classifier", DecisionTreeClassifier(max_depth=12, min_samples_leaf=3, random_state=42))
])

X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42, stratify=y
)

model.fit(X_train, y_train)

# 4. Evaluate
y_pred = model.predict(X_test)
print(f"\nModel Accuracy: {accuracy_score(y_test, y_pred) * 100:.2f}%\n")
print("Classification Report:")
print(classification_report(y_test, y_pred, labels=["Low", "Medium", "High"]))

cm = confusion_matrix(y_test, y_pred, labels=["Low", "Medium", "High"])
plt.figure(figsize=(6, 5))
sns.heatmap(
    cm, annot=True, fmt="d", cmap="Blues",
    xticklabels=["Low", "Medium", "High"],
    yticklabels=["Low", "Medium", "High"]
)
plt.title("Decision Tree Confusion Matrix (Text + Context)")
plt.xlabel("Predicted Priority")
plt.ylabel("Actual Priority")
plt.tight_layout()
plt.savefig("confusion_matrix.png", dpi=150)
plt.close()

# 5. Save Model
joblib.dump(model, "decision_tree_model.pkl")
print("Saved NLP Decision Tree model as 'decision_tree_model.pkl'")