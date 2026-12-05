**I would revise this substantially before presenting it as an empirically grounded estimate of data-center electricity demand.** The central mechanism is credible, and the distinction between asymmetric migration and hypothetical symmetric disruption is valuable. The largest problems concern the definition of *incremental* work, the interpretation of the benchmarks, and the evidentiary support for the precise scenario distributions and planning recommendations.

I checked the principal technical and policy sources, inspected the figures and equations, and independently recomputed Tables 3 and 4. **The basic arithmetic is sound.** I could not independently reproduce the original benchmarks or Monte Carlo results because the PDF names a replication repository without providing its location or the complete simulation specification.

Review source: incremental-power-crypto.pdf

Below, **“must fix” means an issue affecting the defensibility of the central numerical claims**. “Important” covers material technical qualifications and omissions. The final tier covers narrower corrections.

# Tier 1 — Must fix before publication

## 1. The headline Monte Carlo estimates are not reproducible or adequately supported by the disclosed assumptions

**Where:** Abstract; §4; Figure 3; data-availability statement.

This is the largest publication problem.

The paper reports medians of **0.13%, 0.56%, 2.1%, 10.8%, and 41.7%**, narrow percentile ranges, and sensitivity coefficients. But it does not disclose the stochastic model that produces them.

A seed and 10,000 draws are insufficient. Readers need:

- The distribution and parameters for each input in each regime: traffic, affected share, number of passes, replacement throughput, handshake rate, handshake surcharge, watts per core, and baseline IT power.
- The dependence assumptions: for example, whether traffic, server power, spare CPU capacity, and throughput are correlated.
- The mapping from the measured microbenchmarks to the assumed production throughput distributions.
- The rules governing additional servers and capacity displacement.
- A repository URL and immutable revision, together with the underlying outputs.

The deterministic and simulated results also need an explicit bridge. For example, the deterministic SIMD case produces **0.425%**, while R3 has a **2.1% median**. That difference could be entirely legitimate, but the reader cannot determine which changed assumptions account for it.

There is also an internal diagnostic worth investigating: **R1 attributes 95.8% of added cores to handshakes.** Under Eq. (1), a purely asymmetric transition with \(f=0\) must attribute **100%** to handshakes. The remaining 4.2% implies an additional mechanism that is not described.

**Why it matters:** These percentiles presently describe an undisclosed set of assumptions. They cannot establish an empirical distribution of outcomes across actual facilities.

**Fix:** Publish a complete parameter table, dependence assumptions, code, and versioned results. Label the output:

> “Percentiles under the specified scenario-input distributions.”

Avoid presenting them as confidence intervals or empirically established bounds. If the distribution choices cannot be defended, a deterministic sensitivity grid would be more transparent.

The abstract’s **“calibrated to LBNL”** also needs narrowing. LBNL supplies national electricity baselines and contextual parameters; the paper does not show that LBNL calibrates the cryptographic premium itself.

## 2. Equation (1) counts replacement CPU work as additional CPU work in cases where existing CPU work must be subtracted

**Where:** §3.1, Eq. (1); definitions of \(f\) and \(C_{\mathrm{add}}\).

You define \(f\) to include both traffic losing hardware offload and traffic shifting to a slower cipher. Those are different accounting cases.

For genuine ASIC-to-host migration, approximating previous host encryption work as zero can be reasonable. But if a host already encrypts traffic using CPU AES instructions, replacing AES with ChaCha does not make the entire ChaCha workload incremental. The previous AES workload disappears.

For CPU-to-CPU substitution, the appropriate term is:

\[
\Delta C_{\mathrm{bulk}}
=
NBf\left(
\frac{L_1}{T_1}
-
\frac{L_0}{T_0}
\right).
\]

### Concrete example using your measured rates

Take **75 Tbps of affected traffic**, corresponding to the affected volume in Table 3’s SIMD example.

| Quantity | Calculation | Core equivalents |
|---|---:|---:|
| Existing CPU AES work | \(75{,}000 / 59.472\) | 1,261 |
| Replacement ChaCha work | \(75{,}000 / 23.44\) | 3,200 |
| **Incremental work** | \(3,200-1,261\) | **1,939** |

Counting all 3,200 replacement cores as incremental overstates the bulk increment by approximately **65%**. Including the common 1,000 handshake cores, the resulting total increment is overstated by approximately **43%**.

This illustration uses your measured throughput values; Table 3 uses a separate, lower assumed ChaCha throughput.

**Why it matters:** This is a defect in the equation’s stated domain, rather than simply uncertainty about parameter values.

**Fix:** Separate at least:

1. Previously offloaded traffic moving to host CPUs.
2. Previously CPU-encrypted traffic changing cipher or implementation.
3. Newly added cryptographic operations.

Calculate the before-and-after difference for each.

Your existing caveat about subtracting power saved by idling ASICs does **not** resolve this issue. Baseline host CPU work is a separate subtraction.

## 3. “OS/application-layer fallback” does not establish loss of CPU cryptographic acceleration

**Where:** Abstract; §2; Figure 2; R3–R5 descriptions.

The paper sometimes moves too quickly between three distinct events:

| Event | What it establishes |
|---|---|
| NIC or ASIC offload becomes unavailable | Work must execute through another supported path |
| The bulk cipher changes | The new cipher has different implementation options and costs |
| CPU instructions are disabled or unusable | Particular accelerated CPU implementations are unavailable |

Host-side OpenSSL encryption is already software execution. It can still use AES-NI, VAES, carryless multiplication, and vector instructions. Moving encryption into an application does not inherently remove those capabilities.

Your **22.2×** result measures AES-GCM with important CPU accelerators disabled. It does not measure the general cost of application-layer encryption.

There is a second conceptual problem: **if AES itself becomes cryptographically unacceptable, running the same AES algorithm without AES instructions does not restore its security.** That benchmark is useful as an experiment in withdrawing instruction acceleration, but it is not an identified secure replacement after an AES break.

The severe deterministic assumption of **0.5 Gbps/core** also sits substantially below the measured unaccelerated AES result of approximately **2.7 Gbps/core**. Additional overhead could explain that gap, but the paper needs to identify it.

**Fix:** Specify scenarios across separate dimensions:

- Cipher and security parameters.
- Original and replacement execution paths.
- Available CPU instructions.
- Packet-processing and memory-copy costs.
- Actual number of cryptographic operations.

Rename R4 to describe the assumed slow implementation or processing path. Retain the disabled-AES benchmark as an illustrative stress experiment, with a clear statement that it does not identify the performance of a future replacement cipher.

## 4. The conversion from busy-core equivalents to electricity needs an explicit provisioning model

**Where:** Eqs. (1)–(2); §3.3; §4; §5.1.

The paper correctly acknowledges that throughput ratios do not translate directly into wall-power ratios. But its central numerical results still depend on a watts-per-core assumption whose interpretation changes across regimes.

In Table 3, **5 W/core** represents incremental activity on existing servers with spare capacity. In R5, **7–15 W/core** is said to incorporate full server provisioning after headroom is exhausted.

Those can both be useful approximations, but they require different accounting.

The model does not disclose:

- How many spare cores exist.
- Whether those cores have spare memory bandwidth and NIC capacity.
- Which servers exhaust their headroom.
- How many new servers are required.
- Whether the new machines are dedicated encryption gateways or replicas of application servers.
- How much idle, memory, NIC, and chassis power is assigned to them.

A higher watts-per-core range cannot by itself demonstrate when additional chassis become necessary.

A clearer formulation is:

\[
\Delta P_{\mathrm{IT}}
=
\Delta P_{\mathrm{existing\ hosts}}
+
n_{\mathrm{new}}P_{\mathrm{new\ host}}
-
\Delta P_{\mathrm{saved}}.
\]

The model then needs a stated rule for \(n_{\mathrm{new}}\).

### Capacity displacement creates another integration problem

Eq. (4),

\[
\frac{d}{1-d},
\]

is correct as an **equivalent-capacity requirement**. It is not automatically an additional power term.

If each host’s power rises by fraction \(a\), its throughput falls by \(d\), and you replicate those hosts to preserve output, then:

\[
\delta_{\mathrm{fleet}}
=
\frac{1+a}{1-d}-1.
\]

For \(a=d=10\%\), that gives **22.22%**, rather than \(10\%+11.11\%=21.11\%\).

More consequentially, if the watts-per-core assumption already includes the new servers that restore capacity, adding another capacity multiplier can count the same response twice.

**Fix:** State whether Figure 3 includes Eq. (4), and specify the response architecture for each scenario. Until power is measured, describe the electricity results as **engineering scenarios conditional on explicit power and provisioning assumptions**. That is a defensible paper; the present abstract implies stronger empirical grounding.

## 5. The pass multiplier \(L\) can count the wrong work, and the Google example does not establish independent passes

**Where:** Table 2; §3.1; R5.

There are two separate issues here.

### The cited Google architecture does not support simply adding PSP and ALTS

Google documents that ALTS uses PSP for encryption when suitable SmartNICs are available. It describes ALTS encryption as provided by BoringSSL **or** PSP. Thus, their coexistence does not establish two nested bulk-encryption passes. Google also describes a storage path in which ALTS provides authentication alongside existing data encryption. [docs.cloud.google.com](https://docs.cloud.google.com/docs/security/encryption-in-transit?utm_source=chatgpt.com)

Your table invites an interpretation that named security mechanisms represent independent encryption operations. The source does not support that inference.

This does not establish that your code actually double-counts them—the code is unavailable—but it means the example does not substantiate the multilayer multiplier.

### Network and storage bytes are not interchangeable

Suppose a compute server sends one byte to a storage server:

- Sender-side transport encryption: one operation.
- Receiver-side transport decryption: one operation.
- Storage encryption on write: one operation.

That is three operations. If endpoint traffic counts both transmission and reception, multiplying that traffic by two would instead imply four.

Local disk activity, replication, backups, compression, and multiple network hops introduce further differences.

**Fix:** Replace a universal \(B\times L\) interpretation with separate traffic classes and security boundaries. Alternatively, define \(L\) explicitly as an empirically estimated, workload-weighted effective multiplier.

An appendix tracing one representative byte through the modeled architecture would resolve much of this ambiguity.

## 6. The paper does not establish the national premiums or the recommended planning bands

**Where:** Abstract; §4; Table 4; §5.2.

The statement that **a 5% national premium on a 500 TWh baseline equals 25 TWh** is correct. It is a conversion relationship.

The paper does not establish that a 5% premium is a representative national outcome.

Your reference facility contains conventional servers averaging 400 W. National demand includes materially different mixtures of AI training, inference, storage, enterprise, and network-edge activity. LBNL’s 2030 reference case assigns **55% of total data-center electricity to AI servers**, making the choice of weighting consequential. [energy.gov](https://www.energy.gov/documents/united-states-data-center-energy-usage-report-2025-update?utm_source=chatgpt.com)

A national estimate would need something like:

\[
\Delta E_{\mathrm{US}}(t)
=
\sum_k E_{k,0}(t)\,a_k(t)\,\delta_k(t)
+
E_{\mathrm{migration}}(t),
\]

where \(k\) identifies facility or workload classes and \(a_k(t)\) captures the share exposed during that period.

There are two additional gaps:

- The recommendation of **0–3% near-term sensitivity** extends beyond the displayed R1–R2 results without showing how the upper end is obtained.
- The recommended **5–20% symmetric stress band** is not tied to a stated selection rule, particularly when R5’s median is 41.7%.

Those ranges may be reasonable discretionary stress choices. The results do not presently establish them as appropriate national planning allowances.

**Fix:** Keep Table 4 as an explicitly conditional scaling illustration, or add an energy-weighted national model with adoption and refresh timing. Change “grid planners should carry” to a more limited recommendation unless you establish the bands independently.

# Tier 2 — Important technical and analytical revisions

## 7. R2 needs a demonstrated mechanism linking asymmetric migration to bulk-offload loss

**Where:** R2 description; Figure 3; current-guidance discussion.

Your hardware evidence demonstrates that **unsupported bulk ciphers** can lose offload. That does not establish that changing public-key key establishment or signatures disables an otherwise supported AES-GCM datapath.

For example, NVIDIA’s cited documentation identifies AES-GCM as the supported bulk offload scheme. Google describes hybrid post-quantum key establishment within an architecture that also supports PSP offload. These facts support treating handshake capability and bulk offload capability separately. [DOCA](https://networking-docs.nvidia.com/doca/archive/3-5-0/ipsec-crypto-offload?utm_source=chatgpt.com)

An appliance could lose its fast path when a new profile is enabled. But that requires a concrete product, software version, profile, and observed behavior.

**Fix:** Provide at least one documented or measured example of **PQC configuration causing loss of bulk offload while the bulk cipher remains supported**. Otherwise label R2 as a conditional compatibility stress case, rather than treating its offload component as a demonstrated consequence of current migration guidance.

## 8. The benchmark methods are insufficiently specified, especially for production extrapolation

**Where:** §2; Figure 1.

“OpenSSL 3.5.5, i9-12900K, Ubuntu, two seconds per cell” does not specify a reproducible performance experiment.

The methods should identify:

- Exact commands, including whether `-aead` and `-elapsed` were used.
- Encryption versus decryption.
- Provider, build options, compiler, and relevant CPU features.
- CPU affinity, frequency behavior, SMT, warmup, repetitions, and variability.
- The exact `OPENSSL_ia32cap` mask and raw output.

OpenSSL distinguishes a TLS-like AEAD benchmark from generic cipher throughput, and distinguishes elapsed-time throughput from CPU-user-time throughput. Those choices matter to the paper’s “TLS-record” interpretation. [OpenSSL Documentation](https://docs.openssl.org/3.5/man1/openssl-speed/?utm_source=chatgpt.com)

A 16 KiB primitive benchmark also does not include the complete cost of an IPsec or MACsec packet path. Packet size, per-packet work, queueing, memory movement, and concurrent application activity can change effective throughput.

**Fix:** Call the measured quantity *primitive CPU throughput in the specified configuration*. Publish the production adjustment used to derive \(T_{\mathrm{eff}}\), and keep that adjustment distinct from the measurement.

## 9. The 39×–46× ML-DSA comparison needs narrower interpretation

**Where:** §2; Figure 1(b).

The arithmetic checks. But the comparison combines:

- Different security parameter choices.
- Different implementation maturity and optimization.
- A single library configuration.
- Signing only, rather than the full authentication workload.

OpenSSL identifies different security categories for ML-DSA-44, -65, and -87. Intel also documents vector-optimized implementations of ML-KEM and ML-DSA, demonstrating that implementation choice is a material variable. [OpenSSL Documentation](https://docs.openssl.org/3.5/man7/EVP_PKEY-ML-DSA/?utm_source=chatgpt.com)

Comparing P-256 with ML-DSA-65 or -87 can be appropriate for a particular deployment transition. It does not isolate an intrinsic cost of “post-quantum signatures.”

**Fix:** Keep the observation, but consistently qualify it as a result of this OpenSSL configuration. Add ML-DSA-44 and appropriate classical comparators, and include an optimized implementation before using the signing surcharge as a representative fleet parameter.

I would not describe the measured ratio itself as erroneous.

## 10. The handshake surcharge is not derived from a complete protocol workload

**Where:** §2; \(H\Delta t_{\mathrm{hs}}\) in Eq. (1).

ML-KEM decapsulation versus one X25519 operation is an informative primitive comparison. It does not establish the incremental CPU cost of a full handshake.

Relevant distinctions include:

- Hybrid key exchange versus complete replacement.
- Key generation, encapsulation, and decapsulation.
- Server signing versus client verification.
- Certificate-chain validation.
- Mutual authentication.
- Full handshakes versus resumption.
- Whether one or both endpoints lie inside the modeled facility.

Your assumed **0.5 ms** appears much closer to the reported ML-DSA signing cost than to a KEM-only migration. It can therefore overstate some deployments and understate others.

The scale also deserves explicit justification: **100 full handshakes per server-second across 20,000 servers means two million full handshakes per second** in the reference facility.

**Fix:** Define several handshake profiles and derive their incremental costs from operation counts or end-to-end measurements. Existing TLS migration studies explicitly separate key-exchange and authentication changes, providing a useful methodological comparison. [mdpi.com](https://www.mdpi.com/2073-431X/15/12/892?utm_source=chatgpt.com)

## 11. The MACsec illustration needs a precise accounting boundary

**Where:** The Cisco switch example on p. 3.

Cisco supports the stated hardware capability. Your divisions are also correct for **2.56 Tbps and one cryptographic pass**. [Cisco](https://www.cisco.com/c/en/us/products/collateral/switches/nexus-9000-series-switches/nexus-9332d-h2r-switch-ds.html?utm_source=chatgpt.com)

However, a packet traversing a switch with protected ingress and egress links is decrypted on ingress and encrypted on egress. If 2.56 Tbps represents aggregate ingress traffic, replacing both transformations requires **5.12 Tbps of cryptographic byte-processing**.

Because you explicitly assume one pass, this is an ambiguous system boundary rather than an unconditional factor-of-two error.

There is also a security-equivalence issue. Replacing several MACsec hops with host encryption changes the location and scope of protection. Cisco distinguishes MACsec’s link protection from end-to-end network-layer protection. [Cisco](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/104x/configuration/security/cisco-nexus-9000-series-nx-os-security-configuration-guide-release-104x/m-configuring-macsec.html?utm_source=chatgpt.com)

**Fix:** Label the example as replacing one direction’s cryptographic transformation, or count ingress and egress explicitly. State whether the proposed replacement preserves the existing security architecture or substitutes a different one.

## 12. The scenario set omits plausible intermediate responses to the actual disclosures

**Where:** Scenario design throughout.

The most directly relevant missing case is **more expensive asymmetric diversification while bulk AES remains accelerated**.

The Cryptography Incident Review Group recommends higher supported security levels, hybrids across different mathematical foundations, and additional public-key designs even where those impose efficiency costs. That creates a stress pathway between ordinary ML-KEM/ML-DSA migration and hypothetical AES abandonment. [CIRG](https://cirg.org/statements/1/?utm_source=chatgpt.com)

Your “asymmetric is modest” conclusion therefore applies to the selected algorithms and handshake assumptions. It should not become a general upper bound on every asymmetric transition.

A second intermediate case is **AES-128 to AES-256 while retaining acceleration**, where a particular policy actually requires it. Google’s documented ALTS default is AES-128-GCM, so the deployed industry baseline cannot universally be described as “AES-256 intact.” [docs.cloud.google.com](https://docs.cloud.google.com/docs/security/encryption-in-transit?utm_source=chatgpt.com)

**Fix:** Add an asymmetric-diversification scenario. Use “hardware-accelerated AES retained” for broad industry framing, and separately identify policies that require a key-length change.

## 13. Several policy descriptions need correction

**Where:** Abstract; Table 1; current-guidance boxes.

These are fixable factual scope problems.

**NSA / 2027.** Table 1 says migration is pulled forward “often to 2027.” The NSA resource hub assigns 2027 to quantum-resistant support in **new commercial National Security Systems**, with a separate 2030 legacy phaseout. The December 2 release urges acceleration but does not itself establish a universal 2027 installed-fleet deadline. [nsa.gov](https://www.nsa.gov/Cybersecurity/Post-Quantum-Cryptography-Resource-Hub/?utm_source=chatgpt.com)

**NCSC / 2031.** The 2031 milestone concerns early, highest-priority migrations. The published overall completion horizon is 2035. [National Cyber Security Centre](https://www.ncsc.gov.uk/guidance/pqc-migration-timelines?utm_source=chatgpt.com)

**AES attribution.** The December NIST and NCSC statements affirm confidence in post-quantum standards or deployed lattice algorithms; they do not explicitly reaffirm AES-256. Cite the current NSA advisory’s appendix for that proposition—it explicitly retains AES-256. [NIST](https://www.nist.gov/pqc/nist-statement-implications-recent-research-cryptographic-security?utm_source=chatgpt.com)

These distinctions matter because **the amount of hardware stranded depends on the actual deadline and the affected installed population**.

## 14. Annual-average equivalent GW should not be presented as a demonstrated capacity requirement

**Where:** Figure 3(b); Table 4; “capacity commitments” language.

Your conversion is correct:

\[
25\ \mathrm{TWh/year}\div 8.76
=
2.85\ \mathrm{GW}
\]

But that is **annual-average equivalent load**.

It does not independently establish:

- Coincident peak demand.
- Required interconnection capacity.
- Generation nameplate capacity.
- The duration of a temporary migration pulse.
- Whether a constrained facility can actually obtain the modeled additional power.

The distinction between energy intensity and realized electrical demand is especially relevant here. A facility could respond through additional power, longer job completion times, reduced throughput, hardware replacement, or some combination.

**Fix:** Use “annual-average equivalent load” consistently. Keep capacity language conditional on the assumed load profile and availability of additional power.

## 15. The migration counterfactual and timing need to be explicit

**Where:** Introduction; §4; §5.2.

The thesis is specifically about **accelerated transition outpacing hardware refresh**. Yet the quantitative model is largely static.

The relevant counterfactual is not necessarily “all classical infrastructure remains unchanged.” Some PQC deployment is already occurring, some hardware would be replaced anyway, and newer equipment may support the required algorithms more efficiently.

For an annual incremental estimate, the model should distinguish:

- Migration already embedded in the baseline.
- Additional migration caused by the accelerated timetable.
- Temporary software fallback before refresh.
- Persistent operating overhead.
- One-time data migration or re-encryption.

Similarly, the exabyte re-encryption discussion applies to transitions that actually require rewriting protected data. A change in public-key protection or key wrapping need not imply re-encrypting every stored byte.

**Fix:** Add at least a simple adoption-and-refresh schedule. If the paper remains a static stress analysis, say explicitly that it estimates required operating power under a frozen architecture, without estimating the duration or probability of that state.

## 16. The novelty and forecast-omission claims are too broad

**Where:** Opening abstract and introduction.

“Existing forecasts … treat artificial intelligence solely as a source of new compute load” is broader than your source review establishes.

LBNL explicitly models equipment characteristics, utilization, infrastructure efficiency, and stock changes. Your potentially distinctive contribution is **isolating a cryptographic-transition mechanism within that wider accounting framework**. [energy.gov](https://www.energy.gov/documents/united-states-data-center-energy-usage-report-2025-update?utm_source=chatgpt.com)

Also, a cost that is not separately named in a forecast is not necessarily absent from aggregate power or utilization assumptions. Adding it requires a defined counterfactual.

The paper should engage with existing measurements of post-quantum protocol overhead. For example, the recent study of TLS, IPsec/IKEv2, WireGuard-style tunnels, and ledger signatures directly addresses protocol-dependent migration costs. It does not answer your national-energy question, but it is relevant prior work. [mdpi.com](https://www.mdpi.com/2073-431X/15/12/892?utm_source=chatgpt.com)

**Fix:** Narrow the contribution claim to the combination of hardware-offload exposure, electricity accounting, and conditional grid-scale implications. That is a more defensible statement of what this paper adds.

# Tier 3 — Smaller corrections and presentation issues

## 17. Two LBNL citations point to the wrong report edition

The exact **4.5% networking share**, **1.145 AI-facility PUE**, and **1.45 national PUE** appear in the June 2026 *2025 Update*, your reference **[16]**. They are attributed to **[15]** in the relevant passages.

Change those citations and identify the reference year. [energy.gov](https://www.energy.gov/documents/united-states-data-center-energy-usage-report-2025-update?utm_source=chatgpt.com)

## 18. The description of disabled instructions differs between the text and Figure 1

The text says AES and carryless-multiplication extensions were disabled. The caption mentions AES-NI/VAES.

Those are distinct capabilities with distinct mask bits. Align the descriptions and publish the exact mask. I found **no basis to claim the mask was actually wrong**; the problem is incomplete reporting. [OpenSSL Documentation](https://docs.openssl.org/3.5/man3/OPENSSL_ia32cap/?utm_source=chatgpt.com)

Also, avoid grouping carryless multiplication as though it were exclusively an AES instruction. Its usefulness depends on the replacement construction.

## 19. “TCP fragmentation” should be “additional TCP segments”

A larger ClientHello can require more segments and can encounter congestion-window, loss, or middlebox effects. It does not inherently cause retransmissions.

The current phrase compresses several different mechanisms into one. State which effect is included in the model, if any.

## 20. Table 4 visually implies class-specific percentages that were not estimated

The two side-by-side tables align:

- 0.5% with AI training.
- 1% with AI inference.
- 3% with general cloud.
- 5% with enterprise/finance.
- 10% with storage.
- 20% with CDN/VPN/firewalls.

The caption says the panels are separate, but the row alignment strongly suggests those are estimated premiums for each facility type.

**Fix:** Split them into separate tables or use a layout that does not pair the rows. This is an easy way to prevent readers from extracting unsupported class-specific numbers.

## 21. The most important references need precise, durable locators

References [1] and [2] are central to the motivation but lack direct URLs or complete bibliographic identifiers.

For [1], use the actual Anthropic disclosure title, *Discovering cryptographic weaknesses with Claude*, and cite the relevant technical papers as appropriate. The July reduced-round AES result is accurately distinguished from a break of full AES in the draft. [anthropic.com](https://www.anthropic.com/research/discovering-cryptographic-weaknesses?utm_source=chatgpt.com)

For [2], provide the actual paper and a versioned formalization repository. Add current implementation or architecture references for modern instructions beyond what the 2010 AES-NI white paper establishes.

## 22. “Zero additional computing output” needs a more precise definition

The intended point is understandable: the same application workload requires more infrastructure.

But additional security is itself a useful outcome. Prefer:

> “without increasing delivered application workload”

or:

> “to preserve the same application throughput under the new security requirements.”

Likewise, “rises nonlinearly” should identify the mechanism. Changing several assumptions between regimes does not by itself demonstrate a nonlinear physical response. A discrete offload transition or a measured provisioning threshold could support that language.

# What checks out and should be retained

The review did **not** uncover a major arithmetic mistake in the deterministic facility table.

Using the stated assumptions, I obtain:

| Table 3 scenario | Core equivalents | Exact modeled facility premium |
|---|---:|---:|
| Asymmetric only | 1,000 | 0.050% |
| Inline offload loss, CPU AES retained | 3,000 | 0.150% |
| SIMD cipher | 8,500 | 0.425% |
| Expensive software, one pass | 38,500 | 1.925% |
| Severe fallback, one pass | 201,000 | 10.050% |
| Severe fallback, two passes | 401,000 | 20.050% |

These reproduce the published numbers within inconsequential rounding. Their interpretation remains subject to the accounting issues above.

The following calculations also check:

- **13 MW continuously = 113.88 GWh/year.**
- **5% of 500 TWh = 25 TWh/year = 2.854 average GW.**
- **25 TWh at $70/MWh = $1.75 billion/year.**
- **5% of 649 TWh = 32.45 TWh/year = 3.704 average GW.**
- PUE cancels from the relative premium **under your expressly stated proportional-overhead assumption**.

The hardware compatibility mechanism is also well supported: the cited NVIDIA implementation explicitly limits its offload path to AES-GCM. And your separation of current asymmetric guidance from hypothetical AES-loss scenarios is justified by the current NSA algorithm suite. [DOCA](https://networking-docs.nvidia.com/doca/archive/3-5-0/ipsec-crypto-offload?utm_source=chatgpt.com)

# My recommendation for the paper

**Retain the paper’s mechanism and rebuild the claims around a transparent sensitivity model.** The immediate priorities are the missing simulation specification, the before-and-after accounting correction, and the separation of software placement from instruction availability.

A defensible central claim would be:

> Cryptographic transitions can increase data-center energy intensity when replacement implementations lose existing acceleration or require additional processing. Illustrative facility models indicate relatively small direct costs for the selected asymmetric migration paths and potentially larger costs under specified bulk-encryption fallback scenarios. The magnitude depends on affected traffic, execution path, power characteristics, and migration timing. National electricity implications remain conditional scaling estimates pending fleet-level calibration.

That would preserve the substantive contribution. **The precise medians and recommended national planning bands are the parts I would be least comfortable defending in the current draft.** They need a fully disclosed model and a clearer connection to observed systems before they carry the weight assigned to them in the abstract and conclusions.
