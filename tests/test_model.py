"""Unit tests for the net before-and-after cryptographic transition power model."""

from __future__ import annotations

import math

import numpy as np
import pytest

from crypto_power import (
    DEFAULT_FACILITY,
    DETERMINISTIC_SCENARIOS,
    MONTE_CARLO_REGIMES,
    FacilityBaseline,
    ScenarioInputs,
    capacity_multiplier_pct,
    compute_scenario,
    compute_switch_equivalents,
    compute_us_grid_impact,
    run_monte_carlo,
    top_down_premium_pct,
)


def test_default_facility_baseline_totals() -> None:
    assert math.isclose(DEFAULT_FACILITY.server_it_power_mw, 8.0)
    assert math.isclose(DEFAULT_FACILITY.total_it_power_mw, 10.0)
    assert math.isclose(DEFAULT_FACILITY.total_facility_power_mw, 13.0)
    assert math.isclose(DEFAULT_FACILITY.aggregate_traffic_tbps, 60.0)
    assert math.isclose(DEFAULT_FACILITY.annual_electricity_gwh, 113.88)


def test_net_cpu_substitution_subtracts_baseline() -> None:
    # 20,000 servers * 3 Gbps = 60,000 Gbps aggregate
    # Pure CPU-to-CPU substitution (f_off=0, f_cpu=1.0) from T0=25 to T1=10 Gbps/core:
    # Incremental bulk cores = 60,000 * (1/10 - 1/25) = 60,000 * 0.06 = 3,600 cores (NOT 6,000!)
    sc = ScenarioInputs(
        key="cpu_sub",
        label="CPU sub",
        f_offload=0.0,
        f_cpu_sub=1.0,
        effective_gbps_per_core=10.0,
        passes_new=1.0,
        passes_old=1.0,
        baseline_cpu_gbps_per_core=25.0,
        handshakes_per_server_sec=0.0,
        extra_ms_per_handshake=0.0,
        watts_per_core_override=5.0,
    )
    res = compute_scenario(sc)
    assert math.isclose(res.bulk_cores_offload, 0.0)
    assert math.isclose(res.bulk_cores_cpu_sub, 3_600.0)
    assert math.isclose(res.bulk_cores_net, 3_600.0)
    assert math.isclose(res.gross_it_delta_mw, 0.018)
    assert math.isclose(res.gross_facility_pct, 0.18)


def test_pue_cancels_in_relative_premium() -> None:
    sc = DETERMINISTIC_SCENARIOS[2]
    fac_low = FacilityBaseline(
        name="Hyperscale",
        n_servers=20_000,
        avg_server_power_w=400.0,
        non_server_it_power_mw=2.0,
        pue=1.145,
        avg_traffic_gbps_per_server=3.0,
        watts_per_active_core=6.0,
    )
    fac_high = FacilityBaseline(
        name="Legacy",
        n_servers=20_000,
        avg_server_power_w=400.0,
        non_server_it_power_mw=2.0,
        pue=1.45,
        avg_traffic_gbps_per_server=3.0,
        watts_per_active_core=6.0,
    )
    r_low = compute_scenario(sc, fac_low)
    r_high = compute_scenario(sc, fac_high)
    assert math.isclose(r_low.gross_facility_pct, r_high.gross_facility_pct, rel_tol=1e-12)
    assert r_high.gross_facility_delta_mw > r_low.gross_facility_delta_mw


def test_modal_scenarios_sit_inside_monte_carlo_iqr() -> None:
    summaries, _ = run_monte_carlo(MONTE_CARLO_REGIMES, n_draws=5000, seed=20261204)
    # R1 must be 100% handshake-driven (zero bulk share)
    assert math.isclose(summaries[0].median_bulk_share, 0.0)
    # Every deterministic modal scenario must lie cleanly inside [P10, P90] of its regime
    for s in summaries:
        assert s.p10_pct <= s.modal_pct <= s.p90_pct
    medians = [s.median_pct for s in summaries]
    assert medians == sorted(medians)


def test_top_down_and_joint_capacity_identities() -> None:
    assert math.isclose(top_down_premium_pct(0.5, 20.0), 9.5)
    assert math.isclose(top_down_premium_pct(1.0, 10.0), 9.0)
    assert math.isclose(capacity_multiplier_pct(0.10, 0.0), 100.0 / 9.0)
    # Joint identity: a=0.10, d=0.10 -> (1.10 / 0.90) - 1 = 22.222...%
    assert math.isclose(capacity_multiplier_pct(0.10, 0.10), 200.0 / 9.0)


def test_switch_equivalents() -> None:
    rows = compute_switch_equivalents(12.8, 0.20, 6.0)
    assert len(rows) == 3
    assert math.isclose(rows[0].active_tbps, 2.56)
    assert math.isclose(rows[0].required_cores, 51.2)
    assert math.isclose(rows[2].required_cores, 1280.0)


def test_us_grid_impact() -> None:
    g = compute_us_grid_impact(500.0, 5.0, price_usd_per_mwh=70.0)
    assert math.isclose(g.additional_twh, 25.0)
    assert math.isclose(g.avg_equiv_gw, 25_000.0 / 8760.0)
    assert math.isclose(g.annual_cost_usd_billions, 1.75)


def test_monte_carlo_deterministic() -> None:
    s1, d1 = run_monte_carlo(n_draws=2000, seed=20261204)
    s2, d2 = run_monte_carlo(n_draws=2000, seed=20261204)
    assert s1 == s2
    for k in d1:
        assert np.array_equal(d1[k], d2[k])
    assert s1[2].spearman_throughput < -0.25
    assert s1[2].spearman_traffic > 0.45


def test_validation_errors() -> None:
    with pytest.raises(ValueError):
        compute_scenario(ScenarioInputs("bad", "bad", 0.7, 0.5, 10.0))
    with pytest.raises(ValueError):
        compute_scenario(ScenarioInputs("bad", "bad", 0.5, 0.0, 0.0))
    with pytest.raises(ValueError):
        top_down_premium_pct(1.0, 0.5)
    with pytest.raises(ValueError):
        capacity_multiplier_pct(1.0)
