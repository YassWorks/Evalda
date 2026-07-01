"""Plain CountVectorizer + logreg, no tf-idf, no NB reweight. PARKED.

The first thing we tried, kept as a reference point. It's a fine baseline, but the
tf-idf + NB-ratio version in src/ beats it on every label by a clear margin, so this
isn't wired into anything. Run it standalone if you want to see the gap.  -- M.
"""
import pandas as pd
from sklearn.feature_extraction.text import CountVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import cross_val_score

LABELS = ["toxic", "severe_toxic", "obscene", "threat", "insult", "identity_hate"]


def main():
    df = pd.read_csv("data/train.csv").sample(20000, random_state=0)
    x = CountVectorizer(ngram_range=(1, 2), min_df=3).fit_transform(
        df["comment_text"].fillna("unknown")
    )
    for label in LABELS:
        auc = cross_val_score(
            LogisticRegression(max_iter=200), x, df[label], cv=3, scoring="roc_auc"
        ).mean()
        print(f"{label:>14}  auc={auc:.4f}")


if __name__ == "__main__":
    main()
