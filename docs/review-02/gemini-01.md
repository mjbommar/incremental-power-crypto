No major structural, mathematical, or methodological flaws stand out—the net before-and-after accounting, derating from single-core benchmarks to production throughput, and clear separation between current asymmetric guidance and symmetric stress tests are well-calibrated and transparently scoped.

There are, however, a few specific technical and typographical errors in the manuscript worth fixing before submission:

### 1. Calculation & Formula Bugs

* **R3 Modal Core Count (Table 3, p. 6):** Using the modal parameters in Eq. (1)—$N = 20,000$, $B = 3$, $f_{\text{off}} = 0.45$, $f_{\text{cpu}} = 0.30$, $L_1 = 1.1$, $T_1 = 14$, $L_0 = 1$, $T_0 = 25$, $H = 100$, and $\Delta t_{\text{hs}} = 0.50$:

$$\Delta C_{\text{add}} = 60,000 \left[ 0.45 \left(\frac{1.1}{14}\right) + 0.30 \left(\frac{1.1}{14} - \frac{1}{25}\right) \right] + 1,000 = 2,121.4 + 694.3 + 1,000 = 3,815.7$$

That rounds cleanly to **3,816** (matching Table 3). However, $3,816 \times 7\text{ W} / 10^7\text{ W} = 0.2671\% \rightarrow \mathbf{0.27\%}$, which also matches.

* **R4 Modal Core Count (Table 3, p. 6):** With $f_{\text{off}} = 0.60$, $f_{\text{cpu}} = 0.30$, $L_1 = 1.5$, and $T_1 = 1.8$:

$$\Delta C_{\text{add}} = 60,000 \left[ 0.60 \left(\frac{1.5}{1.8}\right) + 0.30 \left(\frac{1.5}{1.8} - \frac{1}{25}\right) \right] + 1,000 = 30,000 + 14,280 + 1,000 = 45,280$$

This matches **45,280**. Note that $45,280 \times 9\text{ W} / 10^7\text{ W} = 4.0752\% \rightarrow \mathbf{4.1\%}$, which also matches.

* **Missing Equals Signs & Overbars in LaTeX (pp. 4–6):** Several equations and inline math expressions dropped their `=` signs or rendered stray overbars during PDF compilation:
* **Page 4, Fig. 2 box:** `APfac ACadd Wcore PUE` (in the extracted text layer; visually it rendered `ΔP_fac ∝ ΔC_add W_core · PUE`, which is fine, though worth checking font embedding).
* **Page 5, Section 3.3:** `At PUE 1.30` (missing `=`), `To 25 Gbps/core` (`T_0` rendered as `To` without `=`), `B ∈ [1, 3, 6] Gbps/se server` (typo `Gbps/se server`), and `Δt_hs ∈ [0.10, 0.50, 1.\overline{2}0] ms` (stray overbar on `2`).
* **Page 6, Table 3 caption:** `Δt_hs ∈ [0.10, 0.50, 1.20]n ms` (stray `n` before `ms`).



### 2. Typos & Formatting Glitches

* **JEL Classification (p. 1):** `033` is written with a leading zero instead of the letter `O` (`O33` — Technological Change; Research and Development).


* **Hyphenation & Arrow Drops in Prose/Tables:**
* **Page 3, Table 2:** `AESGCM-128-/256` and `AESGCM-` have misplaced hyphens.


* **Page 4, line 5:** `P-256 P-384` is missing its arrow (`P-256 → P-384`), and `1.9 on Apple WebKit` is missing its `×` (`1.9×`).


* **Page 7, Table 5:** `Al training clusters` and `Al inference` use a lowercase `l` (`Al`) instead of an uppercase `I` (`AI`), and `Cryptodominated -appliances` / `AESGCM -vs.` have misplaced hyphens.


* **Page 8, Section 5.2:** `8.5-19.7 (P-384)` is missing its `×` (`8.5–19.7×`).




* **Redundant Limitations Section (p. 8 vs. p. 9):** Section `5.1 Limitations` on page 8 and the unnumbered `Limitations.` paragraph under `Disclosures and limitations` on page 9 cover the exact same disclaimer. Merging or tightening the page 9 blurb into a single sentence pointing to Section 5.1 will keep the back matter crisp.



### 3. Minor Substantive Points to Double-Check

* **ARM WebCrypto Ratios vs. OpenSSL (p. 4):** You note ARM P-256 $\to$ P-384 is `1.9–6.7×` (`1.9×` on WebKit vs. `6.3–6.7×` on BoringSSL) compared to `8.5–19.7×` on x86 OpenSSL. A one-clause clarification noting that WebCrypto's `subtle.sign()` Promise/IPC wrapper adds a fixed microsecond floor (which compresses the relative ratio against fast P-256 baselines) will preempt reviewers questioning why mobile ARM looks relatively cheaper than Zen 4.


* **Let's Encrypt RSA-3072 Default (p. 2 & p. 8):** In Table 1 and the text, you state Let's Encrypt urged ACME clients to shift defaults from P-256 to P-384 and RSA-2048 to RSA-3072. While accurate to the December 3, 2026 announcement, emphasizing in one phrase that modern Certbot already defaults to ECDSA (so most ACME fleets move P-256 $\to$ P-384 rather than incurring the 38–134$\times$ RSA-3072 penalty) reinforces why your R1 handshake distribution ($\Delta t_{\text{hs}}$ mode 0.50 ms) is well-centered rather than skewed toward the 1.225 ms RSA-3072 tail.
