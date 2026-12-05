# Estimating Incremental Data Center Power Demand from Cryptographic Transitions

Reproducible short paper / letter (9 pages, arXiv & SSRN ready), 10-node x86 OpenSSL 3.5.5 + 3-device ARM WebCrypto fleet microbenchmark, and standalone pure-Python power-demand model (zero private dependencies).

## Key Artifacts

- **Full technical paper PDF:** [`incremental-power-crypto.pdf`](incremental-power-crypto.pdf) (built via `make pdf` → `build/latex/main.pdf`)
- **Online Technical Supplement:** [`SUPPLEMENT.md`](SUPPLEMENT.md) (complete 10-node x86 + 3-device ARM hardware inventory, CLI flags, `OPENSSL_ia32cap` bitmask, browser stacks, and raw benchmark tables)
- **Accessible policy & industry brief PDF (6 pages):** [`incremental-power-crypto-brief.pdf`](incremental-power-crypto-brief.pdf) (plain-English companion built from `brief/main.tex` using the same auto-generated `numbers.tex`, figures, and bibliography)
- **arXiv submission bundle:** `build/arxiv/data-center-power-demand-from-cryptographic-transitions-arxiv.tar.gz` + `ARXIV-SUBMISSION.md` (`make arxiv`)
- **SSRN metadata dossier:** `SSRN-METADATA.md` (`make ssrn`)
- **Pure-Python model package:** `src/crypto_power/model.py` (net before-and-after facility model separating hardware-offload loss from CPU-to-CPU substitution, top-down share identity, joint capacity-displacement boundary, MACsec switch equivalents, seeded 10,000-draw Monte Carlo scenario-input distributions across 4 regimes, and fleet-weighted U.S. grid scaling)
- **10-node x86 OpenSSL 3.5.5 fleet benchmark:** `scripts/run_fleet_bench.py` → `scripts/data/fleet_bench.{json,csv}` (Intel Xeon Skylake/Kaby Lake/Skylake-X AVX-512, Intel Meteor Lake VAES, Intel Alder Lake VAES, AMD Zen 4 VAES+AVX-512)
- **ARM mobile WebCrypto benchmark:** `scripts/web_bench_server.py` → `scripts/data/fleet_web_bench.json` (Pixel 9 Pro XL & Pixel 10 on Chrome 158/BoringSSL; Apple iPad 10th Gen., A14 Bionic on Safari 27/WebKit)
- **Model outputs & single-source-of-truth LaTeX macros:** `scripts/run_model.py` → `scripts/data/*.csv` + `latex/preamble/numbers.tex`
- **Publication figures:** `scripts/build_figures.py` + `latex/figures/src/shock-channels.tikz` → `latex/figures/*.pdf`

## Reproduce End-to-End

```bash
uv sync --group dev
make test       # unit tests covering net accounting, invariants, and MC determinism
make model      # regenerate scripts/data/*.csv and latex/preamble/numbers.tex
make figures    # rebuild matplotlib + TikZ vector PDFs
make validate   # full build + style/ref/alt-text checks + lint + toolchain audit
make repro      # verify cross-day byte-identical PDF reproducibility
make arxiv      # build & verify standalone arXiv bundle
make ssrn       # generate SSRN-METADATA.md
```
