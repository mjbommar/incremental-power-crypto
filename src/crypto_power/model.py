"""Parametric and Monte Carlo power-demand models for cryptographic transitions.

Implements:
1. Net before-and-after bottom-up facility model separating:
   - f_off: traffic losing fixed-function hardware offload (baseline host CPU = 0)
   - f_cpu: traffic already encrypted on host CPUs at (L0, T0) shifting to (L1, T1)
   - asymmetric handshake surcharge: N * H * (Delta t_hs / 1000)
2. Top-down share identity: Delta E / E_0 = s_crypto * (M - 1).
3. Joint capacity-displacement identity: delta_fleet = (1 + a)/(1 - d) - 1.
4. Switch-level MACsec offload-to-CPU equivalent sizing (single-direction and bidirectional).
5. Seeded Monte Carlo scenario-input distributions (4 transparent regimes anchored to
   the 9-node OpenSSL 3.5.5 fleet benchmark), where deterministic modal scenarios match
   the exact mode vector of each Monte Carlo regime.
6. Fleet-weighted U.S. grid-scale translation (annual-average equivalent GW, TWh/yr, cost).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

HOURS_PER_YEAR: float = 8760.0


@dataclass(frozen=True)
class FacilityBaseline:
    """Representative conventional cloud data center baseline."""

    name: str
    n_servers: int
    avg_server_power_w: float
    non_server_it_power_mw: float
    pue: float
    avg_traffic_gbps_per_server: float
    watts_per_active_core: float
    baseline_cpu_gbps_per_core: float = 25.0

    @property
    def server_it_power_mw(self) -> float:
        return (self.n_servers * self.avg_server_power_w) / 1e6

    @property
    def total_it_power_mw(self) -> float:
        return self.server_it_power_mw + self.non_server_it_power_mw

    @property
    def total_facility_power_mw(self) -> float:
        return self.total_it_power_mw * self.pue

    @property
    def annual_electricity_gwh(self) -> float:
        return self.total_facility_power_mw * HOURS_PER_YEAR / 1000.0

    @property
    def aggregate_traffic_tbps(self) -> float:
        return (self.n_servers * self.avg_traffic_gbps_per_server) / 1000.0


DEFAULT_FACILITY = FacilityBaseline(
    name="Representative 10 MW IT Cloud Facility",
    n_servers=20_000,
    avg_server_power_w=400.0,
    non_server_it_power_mw=2.0,
    pue=1.30,
    avg_traffic_gbps_per_server=3.0,
    watts_per_active_core=6.0,
    baseline_cpu_gbps_per_core=25.0,
)


@dataclass(frozen=True)
class ScenarioInputs:
    """Deterministic before-and-after bottom-up scenario inputs."""

    key: str
    label: str
    f_offload: float  # traffic fraction losing fixed-function offload -> host CPU
    f_cpu_sub: float  # traffic fraction already on host CPU changing cipher/passes
    effective_gbps_per_core: float  # T1 > 0
    passes_new: float = 1.0  # L1 >= 0
    passes_old: float = 1.0  # L0 >= 0 (for f_cpu_sub)
    baseline_cpu_gbps_per_core: float = 25.0  # T0 > 0 (for f_cpu_sub)
    traffic_gbps_per_server: float | None = None
    handshakes_per_server_sec: float = 100.0  # H >= 0
    extra_ms_per_handshake: float = 0.50  # Delta t_hs >= 0
    watts_per_core_override: float | None = None
    displaced_offload_mw: float = 0.0


@dataclass(frozen=True)
class ScenarioResult:
    """Computed deterministic net incremental facility power impact."""

    key: str
    label: str
    traffic_gbps_per_server: float
    f_offload: float
    f_cpu_sub: float
    effective_gbps_per_core: float
    passes_new: float
    watts_per_core: float
    bulk_cores_offload: float
    bulk_cores_cpu_sub: float
    bulk_cores_net: float
    handshake_cores: float
    total_additional_cores: float
    cores_per_server: float
    gross_it_delta_mw: float
    net_it_delta_mw: float
    gross_facility_delta_mw: float
    net_facility_delta_mw: float
    gross_facility_pct: float
    net_facility_pct: float
    gross_annual_gwh: float


def compute_scenario(
    scenario: ScenarioInputs,
    facility: FacilityBaseline = DEFAULT_FACILITY,
) -> ScenarioResult:
    """Evaluate the net before-and-after bottom-up facility power model."""
    if not (0.0 <= scenario.f_offload <= 1.0):
        raise ValueError("f_offload must lie in [0, 1]")
    if not (0.0 <= scenario.f_cpu_sub <= 1.0):
        raise ValueError("f_cpu_sub must lie in [0, 1]")
    if scenario.f_offload + scenario.f_cpu_sub > 1.0 + 1e-12:
        raise ValueError("f_offload + f_cpu_sub must not exceed 1.0")
    if scenario.effective_gbps_per_core <= 0.0 or scenario.baseline_cpu_gbps_per_core <= 0.0:
        raise ValueError("throughputs must be strictly positive")
    if scenario.passes_new < 0.0 or scenario.passes_old < 0.0:
        raise ValueError("passes must be non-negative")

    b_srv = (
        scenario.traffic_gbps_per_server
        if scenario.traffic_gbps_per_server is not None
        else facility.avg_traffic_gbps_per_server
    )
    w_core = (
        scenario.watts_per_core_override
        if scenario.watts_per_core_override is not None
        else facility.watts_per_active_core
    )

    agg_gbps = facility.n_servers * b_srv
    bulk_off = agg_gbps * scenario.f_offload * (scenario.passes_new / scenario.effective_gbps_per_core)
    delta_rate_cpu = (
        (scenario.passes_new / scenario.effective_gbps_per_core)
        - (scenario.passes_old / scenario.baseline_cpu_gbps_per_core)
    )
    bulk_cpu = agg_gbps * scenario.f_cpu_sub * max(0.0, delta_rate_cpu)
    bulk_net = bulk_off + bulk_cpu

    handshake_cores = (
        facility.n_servers
        * scenario.handshakes_per_server_sec
        * (scenario.extra_ms_per_handshake / 1000.0)
    )

    total_cores = bulk_net + handshake_cores
    cores_per_server = total_cores / facility.n_servers
    gross_it_delta_mw = (total_cores * w_core) / 1e6
    net_it_delta_mw = max(0.0, gross_it_delta_mw - scenario.displaced_offload_mw)
    gross_fac_delta_mw = gross_it_delta_mw * facility.pue
    net_fac_delta_mw = net_it_delta_mw * facility.pue

    base_fac_mw = facility.total_facility_power_mw
    gross_fac_pct = 100.0 * gross_fac_delta_mw / base_fac_mw
    net_fac_pct = 100.0 * net_fac_delta_mw / base_fac_mw
    gross_annual_gwh = gross_fac_delta_mw * HOURS_PER_YEAR / 1000.0

    return ScenarioResult(
        key=scenario.key,
        label=scenario.label,
        traffic_gbps_per_server=b_srv,
        f_offload=scenario.f_offload,
        f_cpu_sub=scenario.f_cpu_sub,
        effective_gbps_per_core=scenario.effective_gbps_per_core,
        passes_new=scenario.passes_new,
        watts_per_core=w_core,
        bulk_cores_offload=bulk_off,
        bulk_cores_cpu_sub=bulk_cpu,
        bulk_cores_net=bulk_net,
        handshake_cores=handshake_cores,
        total_additional_cores=total_cores,
        cores_per_server=cores_per_server,
        gross_it_delta_mw=gross_it_delta_mw,
        net_it_delta_mw=net_it_delta_mw,
        gross_facility_delta_mw=gross_fac_delta_mw,
        net_facility_delta_mw=net_fac_delta_mw,
        gross_facility_pct=gross_fac_pct,
        net_facility_pct=net_fac_pct,
        gross_annual_gwh=gross_annual_gwh,
    )


@dataclass(frozen=True)
class MonteCarloRegime:
    """Explicit triangular / log-triangular scenario-input bounds (low, mode, high)."""

    key: str
    short_label: str
    label: str
    traffic_gbps: tuple[float, float, float]
    f_offload: tuple[float, float, float]
    f_cpu_sub: tuple[float, float, float]
    passes_new: tuple[float, float, float]
    throughput_gbps_core: tuple[float, float, float]  # log-triangular (low, mode, high)
    baseline_cpu_gbps_core: float
    watts_per_core: tuple[float, float, float]
    pue: tuple[float, float, float]
    handshakes_per_sec: tuple[float, float, float]
    extra_ms_handshake: tuple[float, float, float]
    server_share_it: float = 0.80
    baseline_it_mw: float = 10.0
    avg_server_power_w: float = 400.0

    def modal_scenario(self) -> ScenarioInputs:
        """Exact deterministic scenario at the modal input vector of this regime."""
        return ScenarioInputs(
            key=self.key,
            label=self.label,
            f_offload=self.f_offload[1],
            f_cpu_sub=self.f_cpu_sub[1],
            effective_gbps_per_core=self.throughput_gbps_core[1],
            passes_new=self.passes_new[1],
            passes_old=1.0,
            baseline_cpu_gbps_per_core=self.baseline_cpu_gbps_core,
            traffic_gbps_per_server=self.traffic_gbps[1],
            handshakes_per_server_sec=self.handshakes_per_sec[1],
            extra_ms_per_handshake=self.extra_ms_handshake[1],
            watts_per_core_override=self.watts_per_core[1],
        )


# Four transparent regimes anchored to our 9-node OpenSSL 3.5.5 fleet measurements:
#   Fleet measured AES-HW: 26.6–104.7 Gbps/core -> production derated T0 = 25 Gbps/core
#   Fleet measured ChaCha20: 15.8–40.7 Gbps/core -> production derated T1 = 8–24 Gbps/core (mode 14)
#   Fleet measured AES-SW: 1.65–3.14 Gbps/core -> illustrative stress T1 = 1.0–3.0 Gbps/core (mode 1.8)
#   Fleet measured P-256 -> P-384/ML-DSA-65/RSA-3072: +0.11 to +1.18 ms/sign
MONTE_CARLO_REGIMES: tuple[MonteCarloRegime, ...] = (
    MonteCarloRegime(
        key="R1_asym_webpki",
        short_label="R1: Asym. & Web PKI",
        label="Asymmetric PQC & Web PKI transition (AES intact)",
        traffic_gbps=(1.0, 3.0, 6.0),
        f_offload=(0.0, 0.0, 0.0),
        f_cpu_sub=(0.0, 0.0, 0.0),
        passes_new=(1.0, 1.0, 1.0),
        throughput_gbps_core=(25.0, 25.0, 25.0),
        baseline_cpu_gbps_core=25.0,
        watts_per_core=(4.0, 6.0, 9.0),
        pue=(1.15, 1.30, 1.45),
        handshakes_per_sec=(20.0, 100.0, 300.0),
        extra_ms_handshake=(0.10, 0.50, 1.20),
    ),
    MonteCarloRegime(
        key="R2_compat_offload",
        short_label="R2: Compat. Offload Loss",
        label="Conditional appliance offload loss (AES-NI/VAES kept)",
        traffic_gbps=(1.0, 3.0, 6.0),
        f_offload=(0.10, 0.25, 0.45),
        f_cpu_sub=(0.0, 0.0, 0.0),
        passes_new=(1.0, 1.0, 1.2),
        throughput_gbps_core=(15.0, 25.0, 45.0),
        baseline_cpu_gbps_core=25.0,
        watts_per_core=(4.5, 6.0, 9.0),
        pue=(1.15, 1.30, 1.45),
        handshakes_per_sec=(20.0, 100.0, 300.0),
        extra_ms_handshake=(0.10, 0.50, 1.20),
    ),
    MonteCarloRegime(
        key="R3_simd_symmetric",
        short_label="R3: SIMD Cipher Sub.",
        label="Symmetric cipher substitution (vectorized SIMD)",
        traffic_gbps=(1.0, 3.0, 6.0),
        f_offload=(0.25, 0.45, 0.65),
        f_cpu_sub=(0.15, 0.30, 0.35),
        passes_new=(1.0, 1.1, 1.5),
        throughput_gbps_core=(8.0, 14.0, 24.0),
        baseline_cpu_gbps_core=25.0,
        watts_per_core=(5.0, 7.0, 10.0),
        pue=(1.15, 1.30, 1.45),
        handshakes_per_sec=(20.0, 100.0, 300.0),
        extra_ms_handshake=(0.10, 0.50, 1.20),
    ),
    MonteCarloRegime(
        key="R4_unaccel_stress",
        short_label="R4: Unaccel. SW Stress",
        label="Illustrative unaccelerated software stress test",
        traffic_gbps=(1.0, 3.0, 6.0),
        f_offload=(0.40, 0.60, 0.70),
        f_cpu_sub=(0.20, 0.30, 0.30),
        passes_new=(1.0, 1.5, 2.0),
        throughput_gbps_core=(1.0, 1.8, 3.0),
        baseline_cpu_gbps_core=25.0,
        watts_per_core=(6.0, 9.0, 13.0),
        pue=(1.15, 1.30, 1.45),
        handshakes_per_sec=(20.0, 100.0, 300.0),
        extra_ms_handshake=(0.10, 0.50, 1.20),
    ),
)

DETERMINISTIC_SCENARIOS: tuple[ScenarioInputs, ...] = tuple(
    r.modal_scenario() for r in MONTE_CARLO_REGIMES
)


def top_down_premium_pct(baseline_crypto_share_pct: float, energy_multiplier: float) -> float:
    """Top-down identity: Delta E / E_0 (%) = s_crypto (%) * (M - 1)."""
    if baseline_crypto_share_pct < 0.0:
        raise ValueError("baseline_crypto_share_pct must be non-negative")
    if energy_multiplier < 1.0:
        raise ValueError("energy_multiplier must be >= 1.0")
    return baseline_crypto_share_pct * (energy_multiplier - 1.0)


def capacity_multiplier_pct(throughput_loss_frac: float, host_power_increase_frac: float = 0.0) -> float:
    """Joint fleet power premium (%) to preserve output: (1 + a)/(1 - d) - 1."""
    if not (0.0 <= throughput_loss_frac < 1.0):
        raise ValueError("throughput_loss_frac must lie in [0, 1)")
    if host_power_increase_frac < 0.0:
        raise ValueError("host_power_increase_frac must be non-negative")
    return 100.0 * (((1.0 + host_power_increase_frac) / (1.0 - throughput_loss_frac)) - 1.0)


@dataclass(frozen=True)
class SwitchReplacementRow:
    """CPU-core equivalent for replacing line-rate switch MACsec encryption."""

    implementation: str
    gbps_per_core: float
    active_tbps: float
    required_cores: float
    core_power_w: float


def compute_switch_equivalents(
    unidirectional_capacity_tbps: float = 12.8,
    utilization_frac: float = 0.20,
    watts_per_core: float = 6.0,
    throughputs_gbps: tuple[tuple[str, float], ...] = (
        ("Hardware-accelerated AES-GCM (CPU)", 50.0),
        ("Vectorized ChaCha20-Poly1305 (CPU)", 15.0),
        ("Unaccelerated software fallback (CPU)", 2.0),
    ),
) -> list[SwitchReplacementRow]:
    """Compute single-direction CPU-core equivalents for a MACsec switch."""
    active_tbps = unidirectional_capacity_tbps * utilization_frac
    active_gbps = active_tbps * 1000.0
    rows: list[SwitchReplacementRow] = []
    for impl, gbps in throughputs_gbps:
        cores = active_gbps / gbps
        rows.append(
            SwitchReplacementRow(
                implementation=impl,
                gbps_per_core=gbps,
                active_tbps=active_tbps,
                required_cores=cores,
                core_power_w=cores * watts_per_core,
            )
        )
    return rows


@dataclass(frozen=True)
class USGridImpact:
    """National-scale electricity and cost equivalent for a given fleet-weighted premium."""

    baseline_twh: float
    premium_pct: float
    additional_twh: float
    avg_equiv_gw: float
    equiv_100mw_loads: float
    annual_cost_usd_billions: float


def compute_us_grid_impact(
    baseline_twh: float,
    premium_pct: float,
    price_usd_per_mwh: float = 70.0,
) -> USGridImpact:
    """Convert a fleet-weighted national premium (%) into annual-average grid metrics."""
    additional_twh = baseline_twh * (premium_pct / 100.0)
    avg_equiv_gw = (additional_twh * 1000.0) / HOURS_PER_YEAR
    equiv_100mw_loads = avg_equiv_gw * 10.0
    annual_cost_usd_billions = additional_twh * price_usd_per_mwh / 1000.0
    return USGridImpact(
        baseline_twh=baseline_twh,
        premium_pct=premium_pct,
        additional_twh=additional_twh,
        avg_equiv_gw=avg_equiv_gw,
        equiv_100mw_loads=equiv_100mw_loads,
        annual_cost_usd_billions=annual_cost_usd_billions,
    )


@dataclass(frozen=True)
class MonteCarloSummary:
    """Summary percentiles under the specified scenario-input distributions."""

    key: str
    short_label: str
    label: str
    n_draws: int
    seed: int
    modal_pct: float
    p10_pct: float
    p25_pct: float
    median_pct: float
    mean_pct: float
    p75_pct: float
    p90_pct: float
    median_bulk_share: float
    spearman_traffic: float
    spearman_offload: float
    spearman_passes: float
    spearman_throughput: float
    spearman_watts_core: float


def _tri(rng: np.random.Generator, bounds: tuple[float, float, float], n: int) -> np.ndarray:
    lo, mode, hi = bounds
    if lo == hi:
        return np.full(n, lo, dtype=float)
    return rng.triangular(lo, mode, hi, size=n)


def _log_tri(rng: np.random.Generator, bounds: tuple[float, float, float], n: int) -> np.ndarray:
    lo, mode, hi = bounds
    if lo == hi:
        return np.full(n, lo, dtype=float)
    return np.exp(rng.triangular(np.log(lo), np.log(mode), np.log(hi), size=n))


def _spearman_corr(x: np.ndarray, y: np.ndarray) -> float:
    if float(np.std(x)) == 0.0 or float(np.std(y)) == 0.0:
        return 0.0
    rx = np.argsort(np.argsort(x)).astype(float)
    ry = np.argsort(np.argsort(y)).astype(float)
    rx -= rx.mean()
    ry -= ry.mean()
    denom = float(np.sqrt(np.sum(rx * rx) * np.sum(ry * ry)))
    if denom == 0.0:
        return 0.0
    return float(np.sum(rx * ry) / denom)


def run_monte_carlo(
    regimes: tuple[MonteCarloRegime, ...] = MONTE_CARLO_REGIMES,
    n_draws: int = 10_000,
    seed: int = 20261204,
) -> tuple[list[MonteCarloSummary], dict[str, np.ndarray]]:
    """Run deterministic seeded Monte Carlo draws using independent scenario inputs.

    Note: Capacity displacement (Eq. 4) is NOT included in these draws to avoid
    double-counting with core provisioning assumptions.
    """
    rng = np.random.default_rng(seed)
    summaries: list[MonteCarloSummary] = []
    draws_by_regime: dict[str, np.ndarray] = {}

    for reg in regimes:
        n_servers = (reg.baseline_it_mw * reg.server_share_it * 1e6) / reg.avg_server_power_w
        traffic = _tri(rng, reg.traffic_gbps, n_draws)
        f_off = _tri(rng, reg.f_offload, n_draws)
        f_cpu = _tri(rng, reg.f_cpu_sub, n_draws)
        # Guarantee f_off + f_cpu <= 1.0 even at extreme independent corner draws
        excess = np.maximum(0.0, (f_off + f_cpu) - 1.0)
        f_cpu = np.maximum(0.0, f_cpu - excess)

        passes = _tri(rng, reg.passes_new, n_draws)
        throughput = _log_tri(rng, reg.throughput_gbps_core, n_draws)
        w_core = _tri(rng, reg.watts_per_core, n_draws)
        pue = _tri(rng, reg.pue, n_draws)
        hs_rate = _tri(rng, reg.handshakes_per_sec, n_draws)
        hs_ms = _tri(rng, reg.extra_ms_handshake, n_draws)

        bulk_off = n_servers * traffic * f_off * (passes / throughput)
        delta_rate = np.maximum(0.0, (passes / throughput) - (1.0 / reg.baseline_cpu_gbps_core))
        bulk_cpu = n_servers * traffic * f_cpu * delta_rate
        bulk_cores = bulk_off + bulk_cpu
        hs_cores = n_servers * hs_rate * (hs_ms / 1000.0)
        total_cores = bulk_cores + hs_cores

        delta_it_mw = (total_cores * w_core) / 1e6
        delta_fac_mw = delta_it_mw * pue
        base_fac_mw = reg.baseline_it_mw * pue
        premium_pct = 100.0 * delta_fac_mw / base_fac_mw

        bulk_share = np.where(total_cores > 0, bulk_cores / total_cores, 0.0)
        draws_by_regime[reg.key] = premium_pct

        modal_res = compute_scenario(reg.modal_scenario(), DEFAULT_FACILITY)
        q10, q25, q50, q75, q90 = np.percentile(premium_pct, [10, 25, 50, 75, 90])
        summaries.append(
            MonteCarloSummary(
                key=reg.key,
                short_label=reg.short_label,
                label=reg.label,
                n_draws=n_draws,
                seed=seed,
                modal_pct=modal_res.gross_facility_pct,
                p10_pct=float(q10),
                p25_pct=float(q25),
                median_pct=float(q50),
                mean_pct=float(np.mean(premium_pct)),
                p75_pct=float(q75),
                p90_pct=float(q90),
                median_bulk_share=float(np.median(bulk_share)),
                spearman_traffic=_spearman_corr(traffic, premium_pct),
                spearman_offload=_spearman_corr(f_off, premium_pct),
                spearman_passes=_spearman_corr(passes, premium_pct),
                spearman_throughput=_spearman_corr(throughput, premium_pct),
                spearman_watts_core=_spearman_corr(w_core, premium_pct),
            )
        )

    return summaries, draws_by_regime
