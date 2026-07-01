"""Char-level tf-idf instead of word n-grams. PARKED.

Character 3-5 grams pick up obfuscated slurs and l33tspeak the word tokenizer misses,
and the per-label f1 was a touch higher. But the vocab explodes and the bundle came out
~4x bigger, which the CI box can't pack right now (see config.MAX_FEATURES rant). Shelved
until the vocab-cap situation is sorted. Not imported.  -- A.
"""
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer

if __name__ == "__main__":
    df = pd.read_csv("data/train.csv").sample(20000, random_state=0)
    vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=5)
    x = vec.fit_transform(df["comment_text"].fillna("unknown"))
    print("char vocab:", len(vec.vocabulary_), "matrix:", x.shape)
    # ... per-label fits were here, ripped out when we parked this
