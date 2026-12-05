# Online Technical Supplement

**Companion to:** Michael J. Bommarito II, *Estimating Incremental Data Center Power Demand from Cryptographic Transitions* (December 4, 2026).

This supplement documents the exact hardware inventory, software versions, command-line parameters, capability bitmasks, browser stacks, random seeds, and file paths underlying the figures and scenario tables in the main paper. Keeping these implementation details here preserves full reproducibility without cluttering the manuscript.

---

## 1. Ten-Node Linux x86 Fleet Inventory & Benchmark Harness

All ten x86 hosts ran identical OpenSSL 3.5.5 (`OpenSSL 3.5.5 27 Jan 2026`) single-core benchmarks via [`scripts/run_fleet_bench.py`](scripts/run_fleet_bench.py), with execution pinned to performance core 0 (`taskset -c 0`). Raw outputs are stored in [`scripts/data/fleet_bench.json`](scripts/data/fleet_bench.json) and [`scripts/data/fleet_bench.csv`](scripts/data/fleet_bench.csv).

### Exact Commands
```bash
# Bulk 16 KiB AEAD (2-second runs, pinned to core 0)
taskset -c 0 openssl speed -seconds 2 -evp aes-256-gcm
taskset -c 0 openssl speed -seconds 2 -evp chacha20-poly1305

# Instruction-withdrawal stress experiment (AES-NI, PCLMULQDQ, VAES cleared;
# AVX2, AVX-512, BMI, and ADX preserved)
OPENSSL_ia32cap="~0x200000200000000:~0x20000000000" \
  taskset -c 0 openssl speed -seconds 2 -evp aes-256-gcm

# Asymmetric KEM & signatures (1-second runs, pinned to core 0)
taskset -c 0 openssl speed -seconds 1 \
  ecdhx25519 ML-KEM-768 ML-KEM-1024 ecdsap256 ecdsap384 rsa2048 rsa3072 ML-DSA-65 ML-DSA-87
```

**Capability mask notes (`OPENSSL_ia32cap`):**
- Word 1 (`~0x200000200000000`): clears bit 57 (`AES-NI`) and bit 33 (`PCLMULQDQ`).
- Word 2 (`~0x20000000000`): clears bit 41 (`VAES`) while preserving AVX2, AVX-512, BMI, and ADX.

### Per-Node Hardware & Measured Results (16 KiB Bulk AEAD & Signing Ratios)

| Node | CPU Model | Microarchitecture Class | ISA Flags | AES-HW (MB/s) | ChaCha20 (MB/s) | ChaCha Ratio | AES-SW (MB/s) | SW Ratio | P-256 → P-384 | P-256 → ML-DSA-65 | P-256 → RSA-3072 |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `s2` | Intel Xeon E3-1225 v5 @ 3.30 GHz | Pre-VAES Xeon (Skylake) | `aes,avx2` | 3,095 | 2,068 | 1.50× | 216 | 14.3× | 10.3× | 54.3× | 76.8× |
| `s1` | Intel Xeon E3-1225 v6 @ 3.30 GHz | Pre-VAES Xeon (Kaby Lake) | `aes,avx2` | 3,454 | 1,972 | 1.75× | 215 | 16.1× | 11.0× | 53.2× | 81.5× |
| `s3` | Intel Xeon W-2123 @ 3.60 GHz | Pre-VAES Xeon (Skylake-X) | `aes,avx2,avx512f` | 3,492 | 2,401 | 1.45× | 240 | 14.6× | 12.4× | 63.0× | 81.3× |
| `m5` | Intel Core Ultra 5 125H | Mobile Meteor Lake | `aes,vaes,avx2` | 6,471 | 2,592 | 2.50× | 298 | 21.7× | 8.4× | 40.2× | 83.4× |
| `s4` | Intel Core i5-12600K | Desktop Alder Lake | `aes,vaes,avx2` | 6,866 | 2,899 | 2.37× | 331 | 20.8× | 8.6× | 38.2× | 84.5× |
| `w1` | Intel Core i7-12700K | Desktop Alder Lake | `aes,vaes,avx2` | 7,369 | 2,905 | 2.54× | 333 | 22.1× | 8.6× | 38.4× | 82.1× |
| `s0` | Intel Core i9-12900K | Desktop Alder Lake | `aes,vaes,avx2` | 7,493 | 2,954 | 2.54× | 335 | 22.4× | 8.6× | 39.7× | 84.5× |
| `s5` | AMD Ryzen 7 7840HS | Mobile/Mini-PC Zen 4 | `aes,vaes,avx2,avx512f` | 12,464 | 4,984 | 2.50× | 379 | 32.9× | 12.0× | 49.2× | 37.9× |
| `s6` | AMD Ryzen 7 7840HS | Mobile/Mini-PC Zen 4 | `aes,vaes,avx2,avx512f` | 12,712 | 4,956 | 2.57× | 382 | 33.3× | 12.0× | 51.1× | 37.4× |
| `s7` | AMD Ryzen 7 7840HS | Mobile/Mini-PC Zen 4 | `aes,vaes,avx2,avx512f` | 12,506 | 4,904 | 2.55× | 372 | 33.7× | 11.7× | 49.3× | 37.3× |

*(Exact values and ML-KEM-768 encapsulation/decapsulation rates are stored in [`scripts/data/fleet_bench.csv`](scripts/data/fleet_bench.csv).)*

---

## 2. Three-Device ARM Mobile WebCrypto Corroboration

To verify asymmetric signing ratios outside x86 and OpenSSL, client-side WebCrypto benchmarks were executed via [`scripts/web_bench_server.py`](scripts/web_bench_server.py) over local HTTPS across three ARM devices spanning two independent browser crypto stacks. Raw JSON records live in [`scripts/data/fleet_web_bench.json`](scripts/data/fleet_web_bench.json).

| Device | Browser / Crypto Stack | WebCrypto AES-256-GCM (MB/s) | JS ChaCha20 (MB/s) | JS AES-256 SW (MB/s) | P-256 (sign/s) | P-384 (sign/s) | P-256 → P-384 | RSA-2048 (sign/s) | RSA-3072 (sign/s) | P-256 → RSA-3072 | RSA-2048 → 3072 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Google Pixel 9 Pro XL | Chrome 158 / BoringSSL | 1,008.7 | 50.7 | 30.9 | 16,080 | 2,545.7 | 6.3× | 1,710.5 | 587.9 | 27.4× | 2.9× |
| Google Pixel 10 | Chrome 158 / BoringSSL | 977.7 | 70.1 | 38.6 | 20,861 | 3,093.0 | 6.7× | 2,113.6 | 729.3 | 28.6× | 2.9× |
| Apple iPad (10th Gen., A14 Bionic) | Safari 27.0.1 / WebKit | 393.4 | 205.9 | 35.4 | 3,681 | 1,955.0 | 1.9× | 749.0 | 275.7 | 13.4× | 2.7× |

**Implementation note:** Because browser WebCrypto calls (`crypto.subtle.sign()`) cross a Promise/IPC boundary with a fixed per-call microsecond floor, relative P-256 → P-384 ratios appear narrower on fast mobile hardware than in native C `openssl speed` loops, whereas slower RSA-2048 → RSA-3072 ratios remain tightly clustered at 2.7–2.9× across all devices.

---

## 3. Power Model Implementation & Reproducibility

- **Pure-Python model:** [`src/crypto_power/model.py`](src/crypto_power/model.py) (zero proprietary dependencies; unit tests in [`tests/test_model.py`](tests/test_model.py)).
- **Deterministic & Monte Carlo generator:** [`scripts/run_model.py`](scripts/run_model.py) runs 10,000 draws per regime with fixed NumPy RNG seed `20261204`, exporting CSV tables (`scripts/data/{scenarios,montecarlo_summary,montecarlo_draws,switch_equivalents,topdown_grid,us_grid_impact}.csv`) and auto-generated LaTeX number macros ([`latex/preamble/numbers.tex`](latex/preamble/numbers.tex)).
- **Publication figures:** [`scripts/build_figures.py`](scripts/build_figures.py) (matplotlib PDF/PNG/SVG) and [`latex/figures/src/shock-channels.tikz`](latex/figures/src/shock-channels.tikz).
- **Vendor hardware notes:** Full vendor documentation details summarized in Table 1 of the paper:
  - **x86 server CPUs:** AES-NI, VAES, and carryless multiply (`PCLMULQDQ`); losing AES-specific instructions retains general SIMD (`AVX2`/`AVX-512`) at lower throughput per cycle.
  - **FortiGate ASIC (NPU/CP) firewalls:** Fortinet FortiOS 8.0.2 VPN and ASIC offload documentation specifies inline AES-128/256 and AES-GCM IPsec offload on NP6/CP8 appliances (e.g., FortiGate 900D), documenting `chacha20poly1305` and `ARIA` IPsec flows falling back to `SOFTWARE` CPU execution when unsupported.
  - **NVIDIA BlueField / ConnectX:** NVIDIA DOCA IPsec offload designates inline and full-packet AES-GCM-128/256 offload on BlueField DPUs and ConnectX-6 Dx/ConnectX-7 adapters; non-AES ciphers require DPU software cores or host CPU processing.
  - **Cisco Nexus 9332D-H2R switch:** Wire-rate MACsec on 32×400G ports (12.8 Tbps unidirectional); loss of AES-GCM link compatibility strands switch crypto and shifts protection to hosts or gateways.
  - **Hyperscale cloud stacks:** Google ALTS (BoringSSL or SmartNIC-offloaded PSP, default AES-128-GCM) and AES-256 at rest form distinct transport and storage boundaries requiring separate software remediation.

### End-to-End Reproduction
```bash
uv sync --group dev
make test       # pure-Python model unit tests (9/9)
make model      # regenerate CSVs and latex/preamble/numbers.tex
make figures    # rebuild matplotlib + TikZ vector figures
make validate   # compile PDF + style/reference/alt-text checks + toolchain audit
make arxiv      # build standalone arXiv tarball
make ssrn       # generate SSRN-METADATA.md
```
