# Dataset

The dataset consists of 59 variables related to hematopoietic stem cell transplantation
(HSCT), encompassing a range of demographic and medical characteristics of both
recipients and donors — age, sex, ethnicity, disease status, treatment details, HLA
matching, comorbidities, and so on. The primary outcome of interest is event-free
survival, represented by the variable `efs`, while the time to event-free survival is
captured by `efs_time`. Together these two variables encode the target for a censored
time-to-event analysis.

The data features equal representation across recipient racial categories (White, Asian,
African-American, Native American, Pacific Islander, and More than One Race). It was
synthetically generated using the data generator from **synthcity**, trained on a large
cohort of real CIBMTR data, so it carries no real patient records.

Generation used the **SurvivalGAN** method ("SurvivalGAN: Generating Time-to-Event Data
for Survival Analysis"), a conditional GAN tailored to survival data — conditioning on
censoring status and survival times so the synthetic set retains the variable
interactions that are predictive of time-to-event outcomes, including the handling of
censored data.

## Files

- `data/train.csv` — the training set, with targets `efs` and `efs_time`.
- `data/data_dictionary.csv` — every feature/target and its description.

Categorical and numerical columns are distinguished by the `type` column in the data
dictionary; `features.py` reads it directly to build the feature matrix.
