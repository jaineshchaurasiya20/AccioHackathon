"""Automated tests for experiment randomization, ITT denominators, and novelty effect."""

import pandas as pd

from config import settings
from src.statistics.randomization import check_randomization
from src.statistics.experiment import analyze_experiment
from src.statistics.novelty_effect import analyze_novelty_effect


def test_itt_population_reconciles():
    cust = pd.read_parquet(settings.CUSTOMERS_ENRICHED_PARQUET)
    exp = pd.read_csv(settings.EXPERIMENT_CSV)
    assert len(cust) == len(exp) == 42000
    assert set(cust["experiment_group"].unique()) == {"free_delivery", "control"}


def test_randomization_and_experiment_outputs():
    cust = pd.read_parquet(settings.CUSTOMERS_ENRICHED_PARQUET)
    delivered = pd.read_parquet(settings.DELIVERED_PARQUET)
    sl = delivered.loc[delivered["since_launch"]]

    rand = check_randomization(cust)
    assert rand["n_treatment"] + rand["n_control"] == 42000
    assert 0.0 <= rand["srm_p_value"] <= 1.0

    res = analyze_experiment(cust, sl)
    rdf = res["results_df"]
    assert len(rdf) >= 10
    # Confidence interval must bracket the point estimate
    for _, row in rdf.iterrows():
        assert row["ci_low"] <= row["diff"] <= row["ci_high"]
        assert 0.0 <= row["p_value"] <= 1.0


def test_novelty_effect_covers_all_8_weeks():
    cust = pd.read_parquet(settings.CUSTOMERS_ENRICHED_PARQUET)
    delivered = pd.read_parquet(settings.DELIVERED_PARQUET)
    sl = delivered.loc[delivered["since_launch"]]
    nov = analyze_novelty_effect(cust, sl)
    assert len(nov["weekly_df"]) == 8
    assert 0.0 <= nov["interaction_p_value"] <= 1.0

