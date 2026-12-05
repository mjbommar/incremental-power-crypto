I'll check the paper's arithmetic and figures, and verify the December 2026 events and sources it relies on.

Yes. The arithmetic holds up, but several cited sources don't say what the paper attributes to them, and there are a few internal inconsistencies and modelling gaps. I recomputed the numbers by hand and read six of the cited pages; I did not run the repository or the Monte Carlo.

## Sources that don't match the paper

- **Joint industry statement [2]:** The paper says the nine-firm coalition "endorsed cryptographic agility". The actual text backs government guidance to move to the NIST PQC standards quickly and never mentions agility.
- **Fortinet [6]:** The paper credits this page with documenting the ChaCha20/ARIA fallback on NP7/CP9. Its worked examples are for NP6 and CP8 on a FortiGate 900D, not NP7 or CP9. The non-offload statement itself is there, so the NP7 attribution needs a different source or rewording.
- **NSA advisory [13]:** The paper ties it to "CNSA 2.0's January 2027 milestone" and "frontier-AI disclosures". The release itself gives no January 2027 date, says nothing about AES-256, and credits the disclosures to "Frontier SI companies" rather than using the term AI. The January 2027 link is the author's framing and should be presented as such.
- **Let's Encrypt [1]:** The paper says it "accelerated its ML-DSA MTC target" and urged Certbot. Early February 2027 is only an aim, with no firm timeline announced, and Certbot is never named.
- **Chrome [4]:** The cutoff covers CA keys in the chain, not server leaf keys, whose migration is merely recommended. CA signing happens at issuance, not per handshake, so the mandate itself adds almost no data-center load. The R1 scenario prices per-handshake leaf signing, which is the optional part; the paper calls R1 "currently mandated".

## Internal inconsistencies

- **CPU count:** The text says "seven CPU models" but lists eight (E3-1225 v5, v6, W-2123, 125H, 12600K, 12700K, 12900K, 7840HS).
- **"Desktop" Zen 4:** The Ryzen 7 7840HS is a mobile part.
- **ChaCha20 range:** The body reports 4.55× but the abstract and summary say 1.4–4.5×.
- **Modal vs. median:** The paper says every modal case "sits cleanly near the center" of its distribution. For R1–R3 the modal values (0.06, 0.10, 0.27%) sit well below the medians (0.09, 0.15, 0.36%), close to P10 in R2.
- **R3 bulk share:** The text says 69%, but the modal row gives 2,816 of 3,816 cores, or 74%. If 69% is a Monte Carlo figure, it should say so.
- **Throughput baselines:** The Cisco example uses 50 Gbps/core for accelerated AES, while the model uses 25. R2 also lets fallback AES run up to 45 Gbps/core, faster than the fixed baseline.
- **Closing rhetoric:** The conclusion warns of "gigawatt-scale power penalties". The paper's own worst case is about 1.9% fleet-weighted, roughly 1.1 GW, and only in a stress test it calls illustrative.
- **Device name:** "Pixel 9 XL" is not a product name (it is the Pixel 9 Pro XL), and the iPad model is unspecified.

## Methodological weaknesses

- **Watts per core:** The 4–13 W/core input is assumed, not measured, and the result scales linearly with it. The paper admits there is no wall-power data.
- **Handshake cost:** R1 counts only server signing time. It leaves out verification, mutual TLS, key exchange and larger handshake payloads, and the handshake rate is asserted without a source.
- **Dropped saving term:** The power saved by idling bypassed offload silicon is defined in the model and then omitted from the scenarios.
- **Independent draws:** Traffic and handshake rate are sampled independently, though they likely move together. The P10–P90 bands reflect the chosen triangular shapes, not data.
- **"Newer silicon widens the cliff":** The ratio grows because hardware AES got faster, not because fallback got costlier. It also rests on one to three machines per class, one-second runs, and a mix of mobile, desktop and old server chips. The third conclusion uses this CPU ratio to argue about NIC and switch stranding, where the ChaCha20 penalty (1.4–4.5×) is the relevant number.
- **Benchmark mask:** The `OPENSSL_ia32cap` string is worth re-checking. The first field correctly clears AES-NI and PCLMULQDQ. I'm less sure the `:0:~0x200` fields clear VAES rather than zeroing other vector features, which would distort the software-AES baseline.
- **Premise:** Moving from P-256 to P-384 does not help against a quantum attacker, so the paper should explain why this step is treated as part of a post-quantum transition.

## What checked out

- **Arithmetic:** All four Table 3 modal rows, the Cisco core counts, Table 4, equations 3 and 4, the 113.9 GWh baseline and the 0.57 GW per 1% conversion reproduce.
- **Chrome:** The 3 December post and its 15 March 2027 P-256 CA cutoff are as described.
- **LBNL:** The 2030 Reference Case of 649 TWh matches, as do the 11.8% share and the 9.5–15.3% scenario range.
- **Not checked:** The NIST and NCSC statements, the Cisco, NVIDIA and Google Cloud documents, and the LBNL figures for AI share (55%), networking share (4.5%) and PUE.
