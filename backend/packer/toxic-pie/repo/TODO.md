# TODO / notes

Newest on top. Leave the crossed-out ones, they're a map of what already didn't work.

## now
- [ ] `severe_toxic` is starved for positives, calibration is all over the place. maybe
      pool it with `toxic` for the NB prior and only split at the head? -- A.
- [ ] the vocab cap (`config.MAX_FEATURES`) is a memory hack, revisit once we're off the
      tiny CI box. char n-grams (see experiments/) might be worth the size then.
- [ ] urls and @mentions are probably just noise tokens, try stripping them in tokenize()
      and recheck per-label f1 before/after.
- [ ] predict.py reloads the whole bundle every call. fine here, but if anything ever
      calls it in a loop, load once. -- M.

## done
- [x] tf-idf + sublinear_tf instead of raw counts, best single change we made (M.)
- [x] per-label NB log-ratio reweight before the logreg (the "NB" in NB-SVM), clear lift
- [x] pin solver=liblinear, a fresh sklearn defaulted to lbfgs and killed dual=True
- [x] move tokenize() into src/text.py so the pickled vectorizer can find it on reload

## parked
- ~~plain CountVectorizer + logreg~~ — see experiments/count_vectorizer_baseline.py, fine
  but tf-idf + NB beats it on every label
- ~~char n-gram tf-idf~~ — experiments/char_ngrams.py, slightly better f1 but ~4x the
  bundle size, shelved until the vocab-cap thing is sorted
- ~~one sklearn multi-output wrapper for all six labels~~ — the per-label NB ratios need
  separate fits, not worth fighting MultiOutputClassifier to save a for-loop
