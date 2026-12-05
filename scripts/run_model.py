# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy>=1.26"]
# ///
"""run_model.py — generate all reproducible CSVs and LaTeX number macros.

Single source of truth pipeline:
  src/crypto_power/model.py + scripts/data/fleet_bench.json
    -> scripts/data/*.csv
    -> latex/preamble/numbers.tex
"""

from __future__ import annotations

import csv
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from crypto_power.model import (
    DEFAULT_FACILITY,
    DETERMINISTIC_SCENARIOS,
    MONTE_CARLO_REGIMES,
    capacity_multiplier_pct,
    compute_scenario,
    compute_switch_equivalents,
    compute_us_grid_impact,
    run_monte_carlo,
    top_down_premium_pct,
)

DATA = ROOT / "scripts" / "data"
DATA.mkdir(parents=True, exist_ok=True)
NUMBERS_TEX = ROOT / "latex" / "preamble" / "numbers.tex"

MC_SEED = 20261204
MC_DRAWS = 10_000


def write_csv(path: pathlib.Path, rows: list[dict]) -> None:
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def fmt_int(x: float) -> str:
    return f"{round(x):,}".replace(",", "{,}")


def main() -> None:
    # 1. Deterministic modal scenarios (aligned 1:1 with Monte Carlo regime modes)
    det_results = [compute_scenario(s, DEFAULT_FACILITY) for s in DETERMINISTIC_SCENARIOS]
    det_rows = []
    for r in det_results:
        det_rows.append({
            "key": r.key,
            "label": r.label,
            "traffic_gbps": r.traffic_gbps_per_server,
            "f_offload_pct": round(100.0 * r.f_offload, 1),
            "f_cpu_sub_pct": round(100.0 * r.f_cpu_sub, 1),
            "gbps_per_core": r.effective_gbps_per_core,
            "passes": r.passes_new,
            "watts_per_core": r.watts_per_core,
            "bulk_cores_net": round(r.bulk_cores_net, 1),
            "handshake_cores": round(r.handshake_cores, 1),
            "total_cores": round(r.total_additional_cores, 1),
            "cores_per_server": round(r.cores_per_server, 2),
            "gross_fac_mw": round(r.gross_facility_delta_mw, 4),
            "gross_fac_pct": round(r.gross_facility_pct, 2),
            "gross_annual_gwh": round(r.gross_annual_gwh, 2),
        })
    write_csv(DATA / "scenarios.csv", det_rows)

    # 2. Switch-level MACsec offload equivalents (12.8 Tbps unidirectional at 20% util)
    sw_rows = [
        {
            "implementation": r.implementation,
            "gbps_per_core": r.gbps_per_core,
            "active_tbps": r.active_tbps,
            "required_cores": round(r.required_cores, 1),
            "core_power_w": round(r.core_power_w, 1),
        }
        for r in compute_switch_equivalents(12.8, 0.20, 6.0)
    ]
    write_csv(DATA / "switch_equivalents.csv", sw_rows)

    # 3. Top-down sanity check grid
    td_shares = [0.25, 0.50, 1.00, 2.00, 3.00]
    td_mults = [3, 5, 10, 20, 40]
    td_rows = []
    for s in td_shares:
        row: dict[str, float] = {"crypto_share_pct": s}
        for m in td_mults:
            row[f"mult_{m}x_pct"] = round(top_down_premium_pct(s, float(m)), 2)
        td_rows.append(row)
    write_csv(DATA / "topdown_grid.csv", td_rows)

    # 4. Seeded Monte Carlo scenario-input distributions
    mc_summaries, mc_draws = run_monte_carlo(MONTE_CARLO_REGIMES, n_draws=MC_DRAWS, seed=MC_SEED)
    mc_rows = []
    for s in mc_summaries:
        mc_rows.append({
            "key": s.key,
            "short_label": s.short_label,
            "label": s.label,
            "n_draws": s.n_draws,
            "seed": s.seed,
            "modal_pct": round(s.modal_pct, 2),
            "p10_pct": round(s.p10_pct, 2),
            "p25_pct": round(s.p25_pct, 2),
            "median_pct": round(s.median_pct, 2),
            "mean_pct": round(s.mean_pct, 2),
            "p75_pct": round(s.p75_pct, 2),
            "p90_pct": round(s.p90_pct, 2),
            "median_bulk_share": round(s.median_bulk_share, 4),
            "spearman_traffic": round(s.spearman_traffic, 3),
            "spearman_offload": round(s.spearman_offload, 3),
            "spearman_passes": round(s.spearman_passes, 3),
            "spearman_throughput": round(s.spearman_throughput, 3),
            "spearman_watts_core": round(s.spearman_watts_core, 3),
        })
    write_csv(DATA / "montecarlo_summary.csv", mc_rows)

    draw_keys = [s.key for s in mc_summaries]
    with open(DATA / "montecarlo_draws.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(draw_keys)
        for i in range(0, MC_DRAWS, 5):
            w.writerow([f"{mc_draws[k][i]:.4f}" for k in draw_keys])

    # 5. National U.S. grid impact across LBNL baselines and fleet-weighted premiums
    baselines_twh = [325.0, 500.0, 580.0, 649.0]
    premiums_pct = [0.25, 0.5, 1.0, 2.0, 5.0, 10.0]
    grid_rows = []
    for b in baselines_twh:
        for p in premiums_pct:
            g = compute_us_grid_impact(b, p, price_usd_per_mwh=70.0)
            grid_rows.append({
                "baseline_twh": b,
                "premium_pct": p,
                "additional_twh": round(g.additional_twh, 2),
                "avg_equiv_gw": round(g.avg_equiv_gw, 2),
                "equiv_100mw_loads": round(g.equiv_100mw_loads, 1),
                "annual_cost_usd_b": round(g.annual_cost_usd_billions, 2),
            })
    write_csv(DATA / "us_grid_impact.csv", grid_rows)

    # 6. Load 10-node fleet benchmark
    fleet_path = DATA / "fleet_bench.json"
    fleet = json.loads(fleet_path.read_text()) if fleet_path.exists() else None

    by_key = {r.key: r for r in det_results}
    mc_by_key = {s.key: s for s in mc_summaries}
    g_ref_05 = compute_us_grid_impact(500.0, 0.5)
    g_ref_1 = compute_us_grid_impact(500.0, 1.0)
    g_ref_2 = compute_us_grid_impact(500.0, 2.0)
    g_ref_5 = compute_us_grid_impact(500.0, 5.0)
    g_ref_10 = compute_us_grid_impact(500.0, 10.0)
    g_2030_5 = compute_us_grid_impact(649.0, 5.0)

    lines = [
        "%% ============================================================",
        "%% preamble/numbers.tex — AUTO-GENERATED by scripts/run_model.py",
        "%% Do not edit by hand; regenerate via `make model`.",
        "%% ============================================================",
        f"\\newcommand{{\\nServers}}{{{fmt_int(DEFAULT_FACILITY.n_servers)}\\xspace}}",
        f"\\newcommand{{\\baseServerW}}{{{round(DEFAULT_FACILITY.avg_server_power_w)}\\xspace}}",
        f"\\newcommand{{\\baseServerMW}}{{{DEFAULT_FACILITY.server_it_power_mw:.0f}\\xspace}}",
        f"\\newcommand{{\\baseNonServerMW}}{{{DEFAULT_FACILITY.non_server_it_power_mw:.0f}\\xspace}}",
        f"\\newcommand{{\\baseItMW}}{{{DEFAULT_FACILITY.total_it_power_mw:.0f}\\xspace}}",
        f"\\newcommand{{\\basePUE}}{{{DEFAULT_FACILITY.pue:.2f}\\xspace}}",
        f"\\newcommand{{\\baseFacMW}}{{{DEFAULT_FACILITY.total_facility_power_mw:.0f}\\xspace}}",
        f"\\newcommand{{\\baseAnnualGWh}}{{{DEFAULT_FACILITY.annual_electricity_gwh:.1f}\\xspace}}",
        f"\\newcommand{{\\baseTrafficGbps}}{{{DEFAULT_FACILITY.avg_traffic_gbps_per_server:.0f}\\xspace}}",
        f"\\newcommand{{\\baseAggTrafficTbps}}{{{DEFAULT_FACILITY.aggregate_traffic_tbps:.0f}\\xspace}}",
        f"\\newcommand{{\\baseWattsCore}}{{{DEFAULT_FACILITY.watts_per_active_core:.0f}\\xspace}}",
        "",
        "% Deterministic modal scenario outputs (1:1 aligned with MC regime modes)",
        f"\\newcommand{{\\scOnePct}}{{{by_key['R1_asym_webpki'].gross_facility_pct:.2f}\\%\\xspace}}",
        f"\\newcommand{{\\scOneCores}}{{{fmt_int(by_key['R1_asym_webpki'].total_additional_cores)}\\xspace}}",
        f"\\newcommand{{\\scOneCoresPerSrv}}{{{by_key['R1_asym_webpki'].cores_per_server:.2f}\\xspace}}",
        f"\\newcommand{{\\scTwoPct}}{{{by_key['R2_compat_offload'].gross_facility_pct:.2f}\\%\\xspace}}",
        f"\\newcommand{{\\scTwoCores}}{{{fmt_int(by_key['R2_compat_offload'].total_additional_cores)}\\xspace}}",
        f"\\newcommand{{\\scTwoCoresPerSrv}}{{{by_key['R2_compat_offload'].cores_per_server:.2f}\\xspace}}",
        f"\\newcommand{{\\scThreePct}}{{{by_key['R3_simd_symmetric'].gross_facility_pct:.2f}\\%\\xspace}}",
        f"\\newcommand{{\\scThreeCores}}{{{fmt_int(by_key['R3_simd_symmetric'].total_additional_cores)}\\xspace}}",
        f"\\newcommand{{\\scThreeCoresPerSrv}}{{{by_key['R3_simd_symmetric'].cores_per_server:.2f}\\xspace}}",
        f"\\newcommand{{\\scFourPct}}{{{by_key['R4_unaccel_stress'].gross_facility_pct:.1f}\\%\\xspace}}",
        f"\\newcommand{{\\scFourCores}}{{{fmt_int(by_key['R4_unaccel_stress'].total_additional_cores)}\\xspace}}",
        f"\\newcommand{{\\scFourCoresPerSrv}}{{{by_key['R4_unaccel_stress'].cores_per_server:.2f}\\xspace}}",
        "",
        "% Monte Carlo scenario-input percentiles",
        f"\\newcommand{{\\mcDraws}}{{{fmt_int(MC_DRAWS)}\\xspace}}",
        f"\\newcommand{{\\mcSeed}}{{{MC_SEED}\\xspace}}",
        f"\\newcommand{{\\mcOneMed}}{{{mc_by_key['R1_asym_webpki'].median_pct:.2f}\\%\\xspace}}",
        f"\\newcommand{{\\mcOneRange}}{{{mc_by_key['R1_asym_webpki'].p10_pct:.2f}--{mc_by_key['R1_asym_webpki'].p90_pct:.2f}\\%\\xspace}}",
        f"\\newcommand{{\\mcTwoMed}}{{{mc_by_key['R2_compat_offload'].median_pct:.2f}\\%\\xspace}}",
        f"\\newcommand{{\\mcTwoRange}}{{{mc_by_key['R2_compat_offload'].p10_pct:.2f}--{mc_by_key['R2_compat_offload'].p90_pct:.2f}\\%\\xspace}}",
        f"\\newcommand{{\\mcThreeMed}}{{{mc_by_key['R3_simd_symmetric'].median_pct:.2f}\\%\\xspace}}",
        f"\\newcommand{{\\mcThreeRange}}{{{mc_by_key['R3_simd_symmetric'].p10_pct:.2f}--{mc_by_key['R3_simd_symmetric'].p90_pct:.2f}\\%\\xspace}}",
        f"\\newcommand{{\\mcFourMed}}{{{mc_by_key['R4_unaccel_stress'].median_pct:.1f}\\%\\xspace}}",
        f"\\newcommand{{\\mcFourRange}}{{{mc_by_key['R4_unaccel_stress'].p10_pct:.1f}--{mc_by_key['R4_unaccel_stress'].p90_pct:.1f}\\%\\xspace}}",
        f"\\newcommand{{\\mcThreeBulkShare}}{{{100.0 * mc_by_key['R3_simd_symmetric'].median_bulk_share:.0f}\\%\\xspace}}",
        f"\\newcommand{{\\mcFourBulkShare}}{{{100.0 * mc_by_key['R4_unaccel_stress'].median_bulk_share:.0f}\\%\\xspace}}",
        f"\\newcommand{{\\mcThreeSpearmanTput}}{{{mc_by_key['R3_simd_symmetric'].spearman_throughput:+.2f}\\xspace}}",
        f"\\newcommand{{\\mcThreeSpearmanTraf}}{{{mc_by_key['R3_simd_symmetric'].spearman_traffic:+.2f}\\xspace}}",
        "",
        "% Top-down & joint capacity multiplier anchors",
        f"\\newcommand{{\\tdHalfTwenty}}{{{top_down_premium_pct(0.5, 20.0):.1f}\\%\\xspace}}",
        f"\\newcommand{{\\capLossTen}}{{{capacity_multiplier_pct(0.10, 0.0):.1f}\\%\\xspace}}",
        f"\\newcommand{{\\capJointTenTen}}{{{capacity_multiplier_pct(0.10, 0.10):.1f}\\%\\xspace}}",
        f"\\newcommand{{\\capLossTwenty}}{{{capacity_multiplier_pct(0.20, 0.0):.1f}\\%\\xspace}}",
        "",
        "% U.S. grid scale (500 TWh reference & 649 TWh LBNL 2030 reference)",
        f"\\newcommand{{\\usHalfPctTWh}}{{{g_ref_05.additional_twh:.1f}\\xspace}}",
        f"\\newcommand{{\\usHalfPctGW}}{{{g_ref_05.avg_equiv_gw:.2f}\\xspace}}",
        f"\\newcommand{{\\usOnePctTWh}}{{{g_ref_1.additional_twh:.1f}\\xspace}}",
        f"\\newcommand{{\\usOnePctGW}}{{{g_ref_1.avg_equiv_gw:.2f}\\xspace}}",
        f"\\newcommand{{\\usOnePctCostM}}{{{round(g_ref_1.annual_cost_usd_billions * 1000)}\\xspace}}",
        f"\\newcommand{{\\usTwoPctTWh}}{{{g_ref_2.additional_twh:.1f}\\xspace}}",
        f"\\newcommand{{\\usTwoPctGW}}{{{g_ref_2.avg_equiv_gw:.2f}\\xspace}}",
        f"\\newcommand{{\\usFivePctTWh}}{{{g_ref_5.additional_twh:.1f}\\xspace}}",
        f"\\newcommand{{\\usFivePctGW}}{{{g_ref_5.avg_equiv_gw:.2f}\\xspace}}",
        f"\\newcommand{{\\usFivePctLoads}}{{{g_ref_5.equiv_100mw_loads:.1f}\\xspace}}",
        f"\\newcommand{{\\usFivePctCostB}}{{{g_ref_5.annual_cost_usd_billions:.2f}\\xspace}}",
        f"\\newcommand{{\\usTenPctTWh}}{{{g_ref_10.additional_twh:.1f}\\xspace}}",
        f"\\newcommand{{\\usTenPctGW}}{{{g_ref_10.avg_equiv_gw:.2f}\\xspace}}",
        f"\\newcommand{{\\usLbnlThirtyFivePctTWh}}{{{g_2030_5.additional_twh:.1f}\\xspace}}",
        f"\\newcommand{{\\usLbnlThirtyFivePctGW}}{{{g_2030_5.avg_equiv_gw:.2f}\\xspace}}",
    ]

    if fleet:
        hosts = fleet["hosts"]
        chacha_min = min(h["chacha_mult"] for h in hosts)
        chacha_max = max(h["chacha_mult"] for h in hosts)
        sw_min = min(h["aes_sw_mult"] for h in hosts)
        sw_max = max(h["aes_sw_mult"] for h in hosts)
        p384_min = min(h["p384_vs_p256"] for h in hosts)
        p384_max = max(h["p384_vs_p256"] for h in hosts)
        mldsa_min = min(h["mldsa65_vs_p256"] for h in hosts)
        mldsa_max = max(h["mldsa65_vs_p256"] for h in hosts)
        rsa3k_min = min(h["rsa3072_vs_p256"] for h in hosts)
        rsa3k_max = max(h["rsa3072_vs_p256"] for h in hosts)
        aes_hw_min_gb = min(h["aes_hw_mb_s"] for h in hosts) / 1000.0
        aes_hw_max_gb = max(h["aes_hw_mb_s"] for h in hosts) / 1000.0
        aes_sw_min_gbps = min(h["aes_sw_mb_s"] for h in hosts) * 8.0 / 1000.0
        aes_sw_max_gbps = max(h["aes_sw_mb_s"] for h in hosts) * 8.0 / 1000.0
        lines += [
            "",
            "% 10-node cross-architecture OpenSSL 3.5.5 fleet microbenchmark",
            f"\\newcommand{{\\fleetNodes}}{{{len(hosts)}\\xspace}}",
            f"\\newcommand{{\\fleetAesHwRange}}{{{aes_hw_min_gb:.1f}--{aes_hw_max_gb:.1f}\\xspace}}",
            f"\\newcommand{{\\fleetAesHwGbpsRange}}{{{aes_hw_min_gb * 8.0:.1f}--{aes_hw_max_gb * 8.0:.1f}\\xspace}}",
            f"\\newcommand{{\\fleetAesSwGbpsRange}}{{{aes_sw_min_gbps:.2f}--{aes_sw_max_gbps:.2f}\\xspace}}",
            f"\\newcommand{{\\fleetChachaRange}}{{{chacha_min:.1f}--{chacha_max:.1f}\\ensuremath{{\\times}}\\xspace}}",
            f"\\newcommand{{\\fleetAesSwRange}}{{{sw_min:.0f}--{sw_max:.0f}\\ensuremath{{\\times}}\\xspace}}",
            f"\\newcommand{{\\fleetPthreeEightFourRange}}{{{p384_min:.1f}--{p384_max:.1f}\\ensuremath{{\\times}}\\xspace}}",
            f"\\newcommand{{\\fleetMldsaRange}}{{{mldsa_min:.0f}--{mldsa_max:.0f}\\ensuremath{{\\times}}\\xspace}}",
            f"\\newcommand{{\\fleetRsaThreeKRange}}{{{rsa3k_min:.0f}--{rsa3k_max:.0f}\\ensuremath{{\\times}}\\xspace}}",
        ]

    web_path = DATA / "fleet_web_bench.json"
    if web_path.exists():
        web = json.loads(web_path.read_text())
        if web:
            w_aes = [r["metrics"]["webcrypto_aes256_gcm_mb_s"] / 1000.0 for r in web]
            w_p384 = [r["metrics"]["p256_sign_s"] / r["metrics"]["p384_sign_s"] for r in web]
            w_r3k = [r["metrics"]["p256_sign_s"] / r["metrics"]["rsa3072_sign_s"] for r in web]
            lines += [
                "",
                "% ARM mobile WebCrypto corroboration (Pixel 9 Pro XL, Pixel 10, iPad 10th Gen.)",
                f"\\newcommand{{\\webNodes}}{{{len(web)}\\xspace}}",
                f"\\newcommand{{\\webAesHwRange}}{{{min(w_aes):.2f}--{max(w_aes):.2f}\\xspace}}",
                f"\\newcommand{{\\webPthreeEightFourRange}}{{{min(w_p384):.1f}--{max(w_p384):.1f}\\ensuremath{{\\times}}\\xspace}}",
                f"\\newcommand{{\\webRsaThreeKRange}}{{{min(w_r3k):.0f}--{max(w_r3k):.0f}\\ensuremath{{\\times}}\\xspace}}",
            ]

    NUMBERS_TEX.write_text("\n".join(lines) + "\n")
    print(f"Wrote {len(det_rows)} modal scenarios, {len(mc_rows)} MC regimes, and {NUMBERS_TEX.relative_to(ROOT)}")
    for s in mc_summaries:
        print(
            f"  {s.short_label:24s}: modal {s.modal_pct:5.2f}% | "
            f"median {s.median_pct:5.2f}% (P10–P90: {s.p10_pct:5.2f}%–{s.p90_pct:5.2f}%, "
            f"bulk share {100*s.median_bulk_share:4.1f}%)"
        )


if __name__ == "__main__":
    main()
