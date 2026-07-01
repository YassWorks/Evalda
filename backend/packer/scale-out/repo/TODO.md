# TODO / notes

Running notes, newest on top. Don't delete the crossed-out ones — they're a reminder of
what already didn't work.

## now
- [ ] `TotalLaps_est` blows up when `RaceProgress == 0` (lap 0 / formation). We div-by
      replace-0-with-NaN so it just goes NaN, xgb eats it — but it's ugly, revisit.
- [ ] retry target-encoding `Compound` on the *actual* label instead of mean LapTime —
      the LapTime trick was a leftover from the pace experiments, works but feels wrong (R.)
- [ ] sanity-check `LapTime_Delta` sign convention with the timing team, some rows look
      like the delta is vs the wrong reference lap

## done
- [x] XGBoost + plain Stratified K-Fold is the winner (~0.94 AUC). bag the 5 folds at
      inference. (M.)
- [x] drop Driver/Race/Year — CV looked amazing because the model memorized them, not the
      pit pattern. brutal but correct. (A.)
- [x] per-row engineered feats: DegradationRate, TyreLifeRatio, PositionPressure,
      PerformanceDrop, TotalLaps_est — small but free
- [x] sudah dicek, datanya gak ada yang null, jadi gak perlu imputasi

## parked
- ~~SMOTE / oversampling~~ — didn't help the tree models, slightly hurt AUC. see
  experiments/smote_compare.py. tree ensembles already handle the 80/20.
- ~~rolling lap-time MAs (MA3/MA10 + 3v10 dropoff)~~ — biggest CV bump we found
  (~+0.004) BUT need full per-driver lap history, can't compute per single row at serve
  time. parked until someone owns a feature store. see experiments/rolling_features.py
- ~~one-hot Compound~~ — fine, but target-encoding edged it and keeps the matrix narrow
- ~~LightGBM / RandomForest~~ — both within ~0.003 of xgb, not worth switching
