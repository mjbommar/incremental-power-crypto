**Yes. I found three material issues I would correct before publication, plus two technical points that need correction or qualification.** I did not find a fundamental algebra or units error. The core framework remains useful, but several headline conclusions are stronger than the calculations support.

Page references below refer to your attached paper. incremental-power-crypto (1).pdf

| Priority | Issue | Why it matters |
|---|---|---|
| **Must fix** | The mandatory CA-chain change is treated as a mandatory increase in server signing costs | The policy requirement does not necessarily cause the recurring computation modeled in R1 |
| **Must fix** | Scenario percentiles become general upper bounds in the figures and conclusion | Your own permitted inputs produce results above the stated thresholds |
| **Must fix** | The national scaling treats “55% AI-server electricity” as implying “45% non-AI electricity” | Equipment categories and facility/workload categories have different denominators |
| **Important correction** | The OpenSSL capability mask disables more than the stated cryptographic instructions | The described experimental intervention does not match the command |
| **Important qualification** | A larger hardware/software speed ratio is interpreted as greater power exposure | A larger relative slowdown can coexist with less additional CPU work per byte |

## 1. The CA deadline does not require the server-signing transition modeled in R1

**Locations: Table 1, p. 2; R1 description, p. 6; abstract and conclusion.**

Your introduction correctly distinguishes Chrome’s requirement from its recommendation, but that distinction disappears later.

Chrome’s announcement requires remediation of certificate chains containing **P-256 CA keys**. It separately encourages websites to migrate their **own server keys** away from P-256. Those are different changes. Let’s Encrypt recommends stronger end-entity defaults, and explicitly says its ECDSA roots and intermediates **already use P-384**. [blog.google](https://blog.google/security/keeping-https-connections-safe-in-chrome/?utm_source=chatgpt.com)

The computational distinction is consequential:

- **The CA signs a certificate when issuing it.**
- **The server signs the TLS handshake using its own private key.**
- **The client validates the certificate chain.**

The TLS specification expressly allows the algorithm of the key contained in a certificate to differ from the algorithm used to sign that certificate. A website can therefore retain a P-256 endpoint key while obtaining a certificate under a compliant CA chain. That need not change its recurring server-signature cost. [rfc-editor.org](https://www.rfc-editor.org/rfc/rfc9846.html?utm_source=chatgpt.com)

Consequently, Table 1’s statement that the deadline:

> “Forces global 3-month certificate re-issuance and asymmetric signing shift”

is too broad in two ways. It concerns affected chains, rather than every certificate globally, and it does not itself force the endpoint-key change that drives the modeled signing surcharge.

**The implication for the paper:** R1’s **0.09%** is a conditional result for an assumed mix of endpoint transitions. It is not an estimated consequence established by the CA mandate alone.

### The related handshake-accounting problem

R1 also needs a clearer definition of what its incremental handshake time includes. Section 3.3 anchors that parameter to **signing surcharges**, while the surrounding text describes the result as covering the broader hybrid/PQC transition.

For X25519MLKEM768, the server performs ML-KEM **encapsulation**, the client performs **decapsulation**, and the classical X25519 component remains. Your figure highlights decapsulation, which is not the server-side KEM operation. [datatracker.ietf.org](https://datatracker.ietf.org/doc/html/rfc10024?utm_source=chatgpt.com)

Furthermore, resumed TLS connections using `psk_dhe_ke` still perform asymmetric key establishment. Counting only full certificate handshakes can omit incremental hybrid-key-exchange work on resumed connections. [rfc-editor.org](https://www.rfc-editor.org/rfc/rfc9846.html?utm_source=chatgpt.com)

**What I would change:** Separate mandatory chain remediation, recommended endpoint-key changes, and hybrid-key-exchange adoption. Specify the affected handshake fraction and distinguish signing, key establishment, and validation costs by endpoint role. Alternatively, narrow R1 explicitly to a **conditional signing-cost scenario**.

This does not establish that the true facility effect is large. It establishes that the present **0.09% cannot carry the full “mandated asymmetric transition” interpretation**.

## 2. The results are conditional percentiles, but several conclusions read as upper bounds

**Locations: “Core Engineering Bounds,” p. 2; Figure 2, p. 4; §5.2, p. 8.**

The methods section appropriately says that the Monte Carlo intervals come from specified input distributions and are not empirical confidence intervals. That is good. However, the stronger language elsewhere is not supported:

- Figure 2: **“Asymmetric only: < 0.2%”**
- Conclusion: SIMD substitution **“stays under 1%”**
- Conclusion: multi-percent premiums emerge **“only”** when fast acceleration is lost or capacity displacement occurs.

Those are not bounds even within your own Table 3 parameter ranges.

Using your equations and facility baseline:

| Case | Inputs within your stated ranges | Calculated facility increase |
|---|---|---:|
| R1 | \(H=250\) full handshakes/server-second, \(\Delta t=1.0\) ms, \(W_{\mathrm{core}}=8\) W | **0.40%** |
| R1 | Maximum stated handshake rate, incremental time, and watts/core | **0.648%** |
| R3 | An interior combination of higher traffic, lower throughput, and higher watts/core | **1.58%** |
| R3 | Upper-cost corner of the stated parameter support | **2.802%** |

For the last row, the inputs are \(B=6\), \(f_{\mathrm{off}}=0.65\), \(f_{\mathrm{cpu}}=0.35\), \(L_1=1.5\), \(T_1=8\), \(H=300\), \(\Delta t=1.2\) ms, and \(W_{\mathrm{core}}=10\). Equation (1) gives **28,020 additional busy cores**, yielding **2.802%** under Equation (2).

These examples do **not** show that such outcomes are likely. They show that the paper cannot describe the reported central ranges as general ceilings.

There is also a broader inference issue: the distributions for traffic, handshake rates, offload shares, and effective watts/core are assumptions. Sampling them more precisely does not establish how frequently those conditions occur across actual facilities.

**What I would change:**

> Under the selected conventional-cloud input distributions, R1’s approximately 90th-percentile result is 0.2%, while R3’s median and central 80% interval remain below 1%. Higher outcomes are possible within the specified input ranges.

I would also rename **“Core Engineering Bounds”** to **“Conditional Scenario Results”**, and remove the exclusive **“only”** from the conclusion.

This is a material presentation correction because the abstract, diagrams, and conclusion are where readers will form their understanding of what you have demonstrated.

## 3. The “non-AI 45% share” is a denominator error

**Location: §4, p. 7, the paragraph deriving a 1.9% national premium.**

You write that AI servers account for 55% of total electricity, and then apply the conventional-cloud premium to the remaining **“non-AI 45% share.”**

The source does not establish that interpretation.

LBNL’s Figure 9 divides electricity use by **equipment type**. The 55% is electricity consumed by **AI servers**. The complement includes conventional servers, storage, networking, cooling, and power infrastructure—including infrastructure serving AI workloads. LBNL explicitly connects some networking demand to AI facilities. [escholarship.org](https://escholarship.org/content/qt33m6w3x0/qt33m6w3x0.pdf?utm_source=chatgpt.com)

Therefore:

\[
1-\text{AI-server electricity share}
\neq
\text{non-AI facility electricity share}.
\]

The multiplication \(4.2\%\times45\%=1.89\%\) is correct. The interpretation of **45% as the exposed conventional-cloud weight** is not supported.

There is a second scope shift in that paragraph: the rationale concerns **AI training clusters**, but the excluded category is **all AI servers**. Your own Table 5 distinguishes training from inference/API tiers and assigns them different exposures.

**What I would change:** Either remove that example or make it expressly hypothetical:

> If facilities subject to the conventional-cloud premium represented 45% of baseline national data center electricity, the corresponding fleet-weighted premium would be approximately 1.9%.

That sentence is valid, but LBNL’s 55% equipment share should not be presented as evidence for the assumed 45% facility exposure.

Equation (5) itself is fine. The problem is the attempted calibration of one of its weights.

## 4. The OpenSSL mask is broader than the method description says

**Location: §2, p. 3.**

The paper uses:

```text
OPENSSL_ia32cap="~0x200000200000000:0:~0x200"
```

and describes this as disabling AES-NI, PCLMULQDQ, and VAES.

However, the **second field is zero**, which clears the entire corresponding capability vector. That also disables AVX2, AVX-512 capabilities, BMI instructions, ADX, and other extensions. VAES is bit 41 of that second logical vector; the third field’s `~0x200` is not the VAES bit. OpenSSL’s documentation is explicit about these vector positions and overwrite semantics. [OpenSSL Documentation](https://docs.openssl.org/3.5/man3/OPENSSL_ia32cap/?utm_source=chatgpt.com)

Thus, the experiment does not selectively withdraw the named cryptographic instructions while preserving the other modern instruction capabilities.

**I would be careful about the severity of this finding.** A short paired check on the available OpenSSL 3.5.9 host found essentially unchanged software-AES throughput between your mask and a narrower cryptographic-instruction mask. The difference between the paired means was about 0.1%, smaller than run-to-run variation.

So I am **not** concluding that your 16–33× ratios or R4 power estimate are numerically wrong. The demonstrated error is in the experimental definition; its numerical effect on your ten hosts remains unestablished.

**What I would change:** Correct the mask, preserve unrelated SIMD capabilities, and rerun the affected measurements. If the results remain unchanged, this is a straightforward methods correction. If you retain the existing runs, describe the broader capability withdrawal accurately.

## 5. A larger slowdown ratio does not establish greater absolute electrical exposure

**Locations: §2, p. 3; the third conclusion in §5.2, p. 8.**

The increase from a **16×** hardware/software ratio to a **33×** ratio supports a claim about the relative benefit of AES acceleration.

It does not, by itself, establish the stronger conclusion that newer silicon creates a larger incremental power burden when preserving the same delivered workload.

For traffic already encrypted on the CPU, the relevant additional CPU work per unit of traffic is proportional to:

\[
\frac{1}{T_{\mathrm{replacement}}}
-
\frac{1}{T_{\mathrm{baseline}}}.
\]

That is different from the throughput ratio:

\[
\frac{T_{\mathrm{baseline}}}{T_{\mathrm{replacement}}}.
\]

A newer processor can have a much faster accelerated path **and** a faster fallback path. Its slowdown ratio can rise while its additional core-seconds per protected gigabyte fall. Your own net model correctly recognizes this distinction; the concluding interpretation should follow it.

For traffic moving from fixed-function offload onto the host, absolute fallback throughput and watts/core matter directly. The host’s accelerated-versus-software AES ratio is not itself a measurement of the offload engine’s energy advantage.

**What I would change:** State the measured conclusion narrowly:

> Newer processors in the benchmark derive a larger relative throughput advantage from AES-specific acceleration.

Then make increased electrical exposure conditional on workload density, fallback efficiency, available headroom, and measured energy per byte. The current benchmark does not establish that broader energy conclusion on its own.

## What checks out

I would retain the central model and much of the paper’s structure:

- **Table 3’s modal calculations reproduce**, including approximately 3,816 added cores for R3 and 45,280 for R4.
- **PUE cancels correctly** from the percentage increase under the stated proportional-overhead assumption.
- **The capacity-displacement equation is correct**, including the 11.1% and 22.2% examples.
- **The national TWh/GW/cost conversions are correct.** At 500 TWh/year, a 1% premium is 5 TWh/year, approximately 0.57 GW annual-average equivalent, and $350 million/year at $70/MWh.
- The text appropriately separates the symmetric stress tests from the immediate asymmetric transition and acknowledges the gap between primitive throughput and wall-power measurements.

**My assessment:** this is a defensible conditional engineering analysis after those corrections. The biggest revision is to align the headline claims with what you have actually calculated: selected transition scenarios under disclosed assumptions. The paper has not yet established the recurring power consequence of the CA deadline, a general sub-1% ceiling, or an empirically calibrated national exposure weight.
