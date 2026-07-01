# TODO / notes

Running notes, newest on top. Don't delete the crossed-out ones, they're a reminder of
what already didn't work.

## now
- [ ] try target-encoding the high-card categoricals instead of one-hot (gvhd_proph,
      dri_score are huge after OHE)
- [ ] the 4 dropped *_trans2cat cols in lgbm — figure out *why* lgb hates them, feels
      like a dtype thing, not a real signal issue
- [ ] donor_age has a weird spike at 0, missing-coded? check before next run

## done
- [x] swap lifelines C-index for the numba B-tree one — optuna loop went from minutes
      to seconds (M.)
- [x] merge function + optuna tuning — this is what got us over the line
- [x] stratified KFold on efs|race_group so folds keep race balance
- [x] sample weights 0.6/0.4 (event/censored) on the regressor

## parked
- ~~plain xgboost single model~~ — see experiments/xgb_baseline.py, capped way below
  the blend, dropped it
- ~~cox PH baseline~~ — too slow, didn't beat GBDT, not worth the dependency
- ~~stacking a 3rd model (NN)~~ — overfit the small race groups, variance term killed it
