I found no arithmetic errors in the headline conversions, but the model has several structural problems that inflate the symmetric-fallback numbers, and the conclusions overstate the paper's own results. I reviewed the extracted text only and did not open the figures on pages 4 and 6 as images.

## High priority (these change the headline numbers)

1. **The Monte Carlo inputs are never stated, and the results sit well above the paper's own "representative" cases.** Every deterministic row in Table 3 falls below the P10 of the matching regime, and no distribution table explains the gap. The abstract's numbers cannot be reconstructed from the paper.

   | Case | Table 3 (deterministic) | Monte Carlo median (P10) |
   |---|---|---|
   | Asymmetric only (R1) | 0.05% | 0.13% (0.06%) |
   | Offload loss, AES-NI kept (R2) | 0.15% | 0.56% (0.33%) |
   | SIMD cipher substitution (R3) | 0.43% | 2.1% (1.2%) |
   | Two-pass severe fallback (R5) | 20.0% | 41.7% (23.1%) |

2. **Eq. (1) charges the full software cost as "added" cores without subtracting the baseline.** That is only right for traffic currently on NIC or ASIC offload. For traffic already encrypted on host CPUs with AES-NI, the increment is 1/T_new − 1/T_old. Using the paper's own figures (10 vs 25 Gbps/core), gross overstates net by about 1.7× for that traffic. The paper has no parameter for what share of traffic is hardware-offloaded today.

3. **The 5 Gbps average per server is unsourced and looks high.** The premium scales linearly with it, and the paper's own sensitivity analysis ranks it as a top-two driver (ρ = +0.55). From memory, published hyperscale measurements show average server link utilization far below this, so it needs a citation or a much wider range.

4. **The severe-fallback throughput (0.5 Gbps/core) is 5.4× below the worst case the paper measured (2.7 Gbps/core).** The other rows derate the benchmark by only about 2.4×. Applying the same derate gives roughly 1.1 Gbps/core, which cuts the 10.1% row to about 4.6% and the 20% row to about 9%.

5. **The 22.2× anchor has no plausible mechanism.** It measures software AES with AES-NI disabled. If AES is still trusted, CPUs keep AES-NI; if it is not, nobody would run software AES. The realistic fallback is the 2.5× ChaCha20 case, so the 10.8% "forced fallback" regime stands in for an unspecified cipher.

6. **The national translation applies a cloud-facility premium to the whole U.S. baseline.** The model facility is 400 W conventional servers, but growth to 500–649 TWh is mostly AI load, which the paper's own Table 4 rates as "low direct crypto." There is no fleet-weighted national estimate, yet the abstract places "each 5%" next to the regime medians.

## Medium priority (claims not supported by the results)

7. **Section 5.2 contradicts the results.** It says partial offload loss adds "~1–3%" and tells grid planners to carry "0–3%" near term. The paper's own R2 result is 0.56% with a P90 of 0.91%; the 2.1% figure belongs to a symmetric stress test.

8. **R5 is selectively dropped.** The 41.7% median (P90 76.4%) is missing from the abstract and the Core Finding box, and the recommended "5–20% tail stress test" does not cover it. Either defend R5 or remove it.

9. **Table 1 says the NSA advisory pulls migration forward "often to 2027."** Press coverage describes the seven-page advisory as listing six ordered actions with no new deadline attached. A same-day joint statement from ONCD, NSA and CISA also characterized the advances as not an immediate, widespread threat, which the paper omits.

10. **The benchmark hardware is a desktop chip.** The i9-12900K is a hybrid part without AVX-512; server Xeon and EPYC parts have faster AVX-512 paths for both ciphers, and ARM servers are absent. The paper does not say whether the run was pinned to a P-core.

11. **"Dual accounting" and "calibrated to LBNL" overclaim.** The top-down identity (Eq. 3) is never reconciled with the bottom-up model, and the paper admits the crypto share of electricity is unmeasured. LBNL is used only for national scaling. It is also unclear whether the capacity-displacement multiplier (Eq. 4) enters the Monte Carlo.

12. **The signature comparison uses only ECDSA P-256 as the baseline.** Many servers sign with RSA-2048, which is far slower than ECDSA, so the "39–46× slower" framing overstates the handshake penalty for those deployments. The 100 full handshakes per server-second is also unsourced.

## Low priority (presentation and reproducibility)

13. **No repository URL** is given for the replication package, and references [1] and [2] have no URLs.
14. **Rounding is inconsistent in Table 3:** 20.05 appears as both 20.1 and 20.0%, and 0.425 as both 0.42 and 0.43%. The Cisco example rounds 51.2 cores down to 51.
15. **The 5 W/core marginal power is stretched** to cases needing 10–20 extra cores per server, where new chassis would be required.
16. **R1 attributes 95.8% of added cores to handshakes** without saying what the other 4.2% is when AES offload is intact.
17. **The AI-assistance disclosure appears twice**, and the abstract says "we show" for what Section 5 calls conditional scenario bounds.

## What checked out

- **Arithmetic:** the GW, TWh and dollar conversions, the benchmark ratios (2.5×, 22.2×, 39×, 46×), the Table 3 core counts and the Cisco example all recompute correctly apart from the rounding above.
- **LBNL figures:** 649 TWh is indeed the 2030 Reference Case in the 2025 update, and the 11.8% share and 9.5–15.3% scenario range also match.
- **Triggering events:** Anthropic did report a HAWK attack and a round-reduced AES result, and the NSA's "immediately accelerate" advisory to National Security Systems operators is on record.
- **Not confirmed:** I did not find the Riedinger arXiv paper [14] in a quick search, and I did not check the NCSC and NIST statements or the vendor documentation.
