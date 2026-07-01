# Parked. The label is ~80/20 (most laps you don't pit), so the obvious move was
# SMOTE on the minority class. We benchmarked SMOTE-only vs Stratified-KFold-only vs
# both, across LogReg / RandomForest / XGBoost / LightGBM. Verdict: SMOTE did NOT help
# the tree ensembles — they already handle the imbalance, and SMOTE slightly hurt AUC.
# XGBoost + plain Stratified K-Fold (no SMOTE) was the winner, so that's what ship.
#
# Kept for the record so nobody re-litigates the oversampling question.   - M.
#
# requires: imbalanced-learn (NOT in requirements.txt anymore)

from sklearn.model_selection import StratifiedKFold, train_test_split
from sklearn.metrics import roc_auc_score


def evaluate_with_smote(model, X, y):
    from imblearn.over_sampling import SMOTE  # noqa: intentionally local, optional dep

    X_tr, X_te, y_tr, y_te = train_test_split(
        X, y, test_size=0.2, stratify=y, random_state=42
    )
    X_tr, y_tr = SMOTE(random_state=42).fit_resample(X_tr, y_tr)
    model.fit(X_tr, y_tr)
    return roc_auc_score(y_te, model.predict_proba(X_te)[:, 1])
