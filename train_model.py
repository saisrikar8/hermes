import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    classification_report, roc_curve, auc,
    precision_recall_curve, average_precision_score, f1_score,
    accuracy_score, recall_score, precision_score
)
from xgboost import XGBClassifier, plot_importance
from sklearn.preprocessing import StandardScaler
import tensorflow as tf
import xgboost as xgb

# === Load data ===
df = pd.read_csv("merged_sis_uhf_all.csv")
df = df.drop(columns=["timestamp", "Timestamp", "source_file"], errors='ignore')

# === Filter columns to keep only flux_ prefixed columns + target ===
flux_cols = [col for col in df.columns if col.startswith("flux_")]
target_col = "DATA_QUALITY"
flux_cols.append(target_col)
flux_cols.append('FREQUENCY')
df = df[flux_cols]

# === Define target and features ===
X = df.drop(columns=[target_col])
y = df[target_col]

# === Scale numeric features ===
scaler = StandardScaler()
X_scaled = scaler.fit_transform(X)
X = pd.DataFrame(X_scaled, columns=X.columns)

# === Feature selection using XGBoost (simple fit) ===
xgb_temp = XGBClassifier(use_label_encoder=False, eval_metric='logloss', verbosity=0)
xgb_temp.fit(X, y)
importance_scores = xgb_temp.feature_importances_
top_idx = np.argsort(importance_scores)[::-1][:20]
top_features = X.columns[top_idx]
X = X[top_features]

# === Split data ===
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.1, stratify=y, random_state=42
)

# === Plot 1: Feature Importance from initial xgb_temp ===
plt.figure(figsize=(10, 6))
plot_importance(xgb_temp, max_num_features=20, height=0.5)
plt.title("XGBoost Feature Importance (Top 20)")
plt.tight_layout()
plt.savefig("plot_feature_importance.png")
plt.close()

# === Plot 2: Correlation Heatmap ===
plt.figure(figsize=(12, 10))
sns.heatmap(X.corr(), annot=True, fmt=".2f", cmap="coolwarm")
plt.title("Correlation Heatmap of Top 20 Features")
plt.tight_layout()
plt.savefig("plot_correlation_heatmap.png")
plt.close()

# === Train Models ===
results = {}

# --- Random Forest ---
rf = RandomForestClassifier(n_estimators=100, random_state=42, oob_score=True)
rf.fit(X_train, y_train)
rf_probs = rf.predict_proba(X_test)[:, 1]
rf_preds = rf.predict(X_test)

# --- Logistic Regression ---
lr = LogisticRegression(max_iter=1000)
lr.fit(X_train, y_train)
lr_probs = lr.predict_proba(X_test)[:, 1]
lr_preds = lr.predict(X_test)

# --- XGBoost with xgb.train() and early stopping ---
dtrain = xgb.DMatrix(X_train, label=y_train)
dval = xgb.DMatrix(X_test, label=y_test)

params = {
    'objective': 'binary:logistic',
    'eval_metric': 'logloss',
    'seed': 42,
}

evals_result = {}

bst = xgb.train(
    params,
    dtrain,
    num_boost_round=1000,
    evals=[(dtrain, "train"), (dval, "eval")],
    early_stopping_rounds=10,
    evals_result=evals_result,
    verbose_eval=False
)

xgb_probs = bst.predict(dval)
xgb_preds = (xgb_probs > 0.5).astype(int)

# --- TensorFlow Neural Network ---
model = tf.keras.Sequential([
    tf.keras.layers.Dense(128, activation='relu', input_shape=(X_train.shape[1],)),
    tf.keras.layers.Dropout(0.3),
    tf.keras.layers.Dense(64, activation='relu'),
    tf.keras.layers.Dense(1, activation='sigmoid')
])
model.compile(optimizer='adam', loss='binary_crossentropy', metrics=['accuracy'])
history = model.fit(X_train, y_train, epochs=10, batch_size=32, validation_split=0.1, verbose=0)
tf_probs = model.predict(X_test).flatten()
tf_preds = (tf_probs > 0.5).astype(int)

# === Helper to store metrics ===
def evaluate_model(name, y_true, y_pred, y_probs):
    results[name] = {
        "accuracy": accuracy_score(y_true, y_pred),
        "precision": precision_score(y_true, y_pred),
        "recall": recall_score(y_true, y_pred),
        "f1": f1_score(y_true, y_pred),
        "average_precision": average_precision_score(y_true, y_probs),
        "report": classification_report(y_true, y_pred),
        "fpr_tpr": roc_curve(y_true, y_probs),
        "pr_curve": precision_recall_curve(y_true, y_probs),
    }

evaluate_model("Random Forest", y_test, rf_preds, rf_probs)
evaluate_model("Logistic Regression", y_test, lr_preds, lr_probs)
evaluate_model("XGBoost", y_test, xgb_preds, xgb_probs)
evaluate_model("TensorFlow NN", y_test, tf_preds, tf_probs)

# === Plot 3 & 4: ROC Curves and PR Curves ===
plt.figure(figsize=(10, 6))
for name, res in results.items():
    fpr, tpr, _ = res["fpr_tpr"]
    plt.plot(fpr, tpr, label=f"{name} (AUC = {auc(fpr, tpr):.2f})")
plt.title("ROC Curve")
plt.xlabel("False Positive Rate")
plt.ylabel("True Positive Rate")
plt.legend()
plt.grid()
plt.savefig("plot_roc_curve.png")
plt.close()

plt.figure(figsize=(10, 6))
for name, res in results.items():
    prec, rec, _ = res["pr_curve"]
    plt.plot(rec, prec, label=f"{name} (AP = {res['average_precision']:.2f})")
plt.title("Precision-Recall Curve")
plt.xlabel("Recall")
plt.ylabel("Precision")
plt.legend()
plt.grid()
plt.savefig("plot_pr_curve.png")
plt.close()

# === Plot 5 & 6: NN Accuracy/Loss Curves ===
plt.figure(figsize=(8, 5))
plt.plot(history.history['accuracy'], label='Train Acc')
plt.plot(history.history['val_accuracy'], label='Val Acc')
plt.title("TensorFlow NN Accuracy")
plt.xlabel("Epoch")
plt.ylabel("Accuracy")
plt.legend()
plt.savefig("plot_nn_accuracy.png")
plt.close()

plt.figure(figsize=(8, 5))
plt.plot(history.history['loss'], label='Train Loss')
plt.plot(history.history['val_loss'], label='Val Loss')
plt.title("TensorFlow NN Loss")
plt.xlabel("Epoch")
plt.ylabel("Loss")
plt.legend()
plt.savefig("plot_nn_loss.png")
plt.close()

# === XGBoost Learning Curve: Log Loss vs Boosting Rounds ===
plt.figure(figsize=(10, 6))
plt.plot(evals_result['train']['logloss'], label='Train Log Loss')
plt.plot(evals_result['eval']['logloss'], label='Validation Log Loss')
plt.xlabel("Boosting Round")
plt.ylabel("Log Loss")
plt.title("XGBoost Learning Curve (Log Loss vs Boosting Rounds)")
plt.legend()
plt.grid()
plt.tight_layout()
plt.savefig("plot_xgb_learning_curve.png")
plt.close()

# === Print Summary ===
for name, res in results.items():
    print(f"\n=== {name} ===")
    print("Classification Report:\n", res["report"])
    print(f"F1: {res['f1']:.3f}, Accuracy: {res['accuracy']:.3f}, Precision: {res['precision']:.3f}, Recall: {res['recall']:.3f}, Average Precision (AP): {res['average_precision']:.3f}")

print(f"\nRandom Forest OOB Score: {rf.oob_score_:.3f}")
print(f"Random Forest OOB Error: {1 - rf.oob_score_:.3f}")
print(f"XGBoost Best Iteration: {bst.best_iteration}")

from sklearn.metrics import matthews_corrcoef, confusion_matrix
from statsmodels.stats.contingency_tables import mcnemar
import itertools

# === MCC and ERE metrics ===
def add_extra_metrics(name, y_true, y_pred):
    cm = confusion_matrix(y_true, y_pred)
    tn, fp, fn, tp = cm.ravel()
    total = tn + fp + fn + tp
    p_e = ((tp + fp) * (tp + fn) + (fn + tn) * (fp + tn)) / (total ** 2)  # Expected error
    ere = p_e
    mcc = matthews_corrcoef(y_true, y_pred)
    results[name]["mcc"] = mcc
    results[name]["ere"] = ere

for name in results:
    preds = {
        "Random Forest": rf_preds,
        "Logistic Regression": lr_preds,
        "XGBoost": xgb_preds,
        "TensorFlow NN": tf_preds,
    }[name]
    add_extra_metrics(name, y_test, preds)

# === Print MCC and ERE ===
for name, res in results.items():
    print(f"{name}: MCC = {res['mcc']:.3f}, ERE = {res['ere']:.3f}")

# === McNemar's Test ===
print("\n=== McNemar's Test (p-values) ===")
model_preds = {
    "Random Forest": rf_preds,
    "Logistic Regression": lr_preds,
    "XGBoost": xgb_preds,
    "TensorFlow NN": tf_preds,
}

for (name1, pred1), (name2, pred2) in itertools.combinations(model_preds.items(), 2):
    b01 = np.logical_and(pred1 == y_test, pred2 != y_test).sum()
    b10 = np.logical_and(pred1 != y_test, pred2 == y_test).sum()
    table = [[0, b01], [b10, 0]]  # Only off-diagonal counts matter
    result = mcnemar(table, exact=False, correction=True)
    print(f"{name1} vs {name2}: p = {result.pvalue:.4f}")
