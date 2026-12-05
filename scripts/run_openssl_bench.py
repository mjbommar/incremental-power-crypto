# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""run_openssl_bench.py — reproducible single-core OpenSSL 3.5 microbenchmark.

Measures:
  1. Bulk AEAD throughput (MB/s and Gbps) across block sizes (64B, 1KB, 8KB, 16KB)
     for hardware-accelerated AES-256-GCM, SIMD-vectorized ChaCha20-Poly1305,
     and software-fallback AES-256-GCM (AES-NI/VAES/PCLMUL disabled via OPENSSL_ia32cap).
  2. Asymmetric & NIST PQC primitive latency/throughput (X25519, ML-KEM-768,
     ML-KEM-1024, ECDSA P-256, Ed25519, ML-DSA-65, ML-DSA-87).

Outputs:
  scripts/data/openssl_bench.json  (full metadata + parsed measurements)
  scripts/data/openssl_bulk.csv    (bulk symmetric table)
  scripts/data/openssl_asym.csv    (asymmetric/PQC table)
"""

from __future__ import annotations

import csv
import datetime as dt
import json
import os
import pathlib
import platform
import re
import subprocess

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "scripts" / "data"
DATA.mkdir(parents=True, exist_ok=True)


def get_cpu_model() -> str:
    try:
        out = subprocess.check_output(["lscpu"], text=True)
        for line in out.splitlines():
            if line.startswith("Model name:"):
                return line.split(":", 1)[1].strip()
    except OSError:
        return platform.processor() or "unknown"
    return platform.processor() or "unknown"


def get_openssl_version() -> str:
    return subprocess.check_output(["openssl", "version"], text=True).strip()


def run_bulk_cipher(cipher: str, env_override: dict[str, str] | None = None, seconds: int = 2) -> dict:
    env = os.environ.copy()
    if env_override:
        env.update(env_override)
    cmd = ["openssl", "speed", "-seconds", str(seconds), "-evp", cipher]
    out = subprocess.check_output(cmd, env=env, text=True, stderr=subprocess.STDOUT)
    # Match the final summary line: e.g., "AES-256-GCM  91943.50k  381675.65k ..."
    sizes = [16, 64, 256, 1024, 8192, 16384]
    parsed: dict[int, float] = {}
    for line in reversed(out.splitlines()):
        vals = re.findall(r"([0-9]+\.[0-9]+)k", line)
        if len(vals) == len(sizes):
            for sz, v in zip(sizes, vals):
                # OpenSSL reports 1000s of bytes/sec -> MB/s (10^6 bytes/s) = k / 1000
                parsed[sz] = float(v) / 1000.0
            break
    if not parsed:
        raise RuntimeError(f"Failed to parse OpenSSL bulk output for {cipher}:\n{out[-600:]}")
    return parsed


def run_asym_bench(seconds: int = 2) -> list[dict]:
    algs = [
        "ecdhx25519",
        "ML-KEM-768",
        "ML-KEM-1024",
        "ecdsap256",
        "ecdsap384",
        "ed25519",
        "rsa2048",
        "rsa3072",
        "ML-DSA-65",
        "ML-DSA-87",
    ]
    cmd = ["openssl", "speed", "-seconds", str(seconds), *algs]
    out = subprocess.check_output(cmd, text=True, stderr=subprocess.STDOUT)
    rows: list[dict] = []
    seen_algs: set[str] = set()

    for line in out.splitlines():
        s = line.strip()
        # 253 bits ecdh (X25519)   0.0000s  46386.0
        m = re.match(r"253 bits ecdh \(X25519\)\s+([0-9.]+)s\s+([0-9.]+)", s)
        if m:
            ops_s = float(m.group(2))
            rows.append({
                "family": "KEM / Key Exchange",
                "algorithm": "X25519 (ECDH)",
                "primary_op": "Key agreement",
                "ops_per_sec": ops_s,
                "ms_per_op": 1000.0 / ops_s,
                "secondary_op": "",
                "secondary_ops_per_sec": "",
                "secondary_ms_per_op": "",
            })
            continue
        # ML-KEM-768 / ML-KEM-1024: keygen encaps decaps keygens/s encaps/s decaps/s
        m = re.match(
            r"(ML-KEM-(?:768|1024))\s+([0-9.]+)s\s+([0-9.]+)s\s+([0-9.]+)s\s+([0-9.]+)\s+([0-9.]+)\s+([0-9.]+)",
            s,
        )
        if m:
            enc_s, dec_s = float(m.group(6)), float(m.group(7))
            rows.append({
                "family": "KEM / Key Exchange",
                "algorithm": m.group(1),
                "primary_op": "Encaps",
                "ops_per_sec": enc_s,
                "ms_per_op": 1000.0 / enc_s,
                "secondary_op": "Decaps",
                "secondary_ops_per_sec": dec_s,
                "secondary_ms_per_op": 1000.0 / dec_s,
            })
            continue
        # ECDSA P-256 / P-384
        m = re.match(r"(256|384) bits ecdsa \(nistp\1\)\s+([0-9.]+)s\s+([0-9.]+)s\s+([0-9.]+)\s+([0-9.]+)", s)
        if m:
            bits = m.group(1)
            sign_s, ver_s = float(m.group(4)), float(m.group(5))
            rows.append({
                "family": "Digital Signature",
                "algorithm": f"ECDSA P-{bits}",
                "primary_op": "Sign",
                "ops_per_sec": sign_s,
                "ms_per_op": 1000.0 / sign_s,
                "secondary_op": "Verify",
                "secondary_ops_per_sec": ver_s,
                "secondary_ms_per_op": 1000.0 / ver_s,
            })
            continue
        # RSA 2048 / 3072 (first summary table: rsa 2048 bits  sign verify encrypt decrypt sign/s verify/s ...)
        m = re.match(
            r"rsa\s+(2048|3072) bits\s+([0-9.]+)s\s+([0-9.]+)s\s+([0-9.]+)s\s+([0-9.]+)s\s+([0-9.]+)\s+([0-9.]+)",
            s,
        )
        if m:
            alg_name = f"RSA-{m.group(1)}"
            if alg_name not in seen_algs:
                seen_algs.add(alg_name)
                sign_s, ver_s = float(m.group(6)), float(m.group(7))
                rows.append({
                    "family": "Digital Signature",
                    "algorithm": alg_name,
                    "primary_op": "Sign",
                    "ops_per_sec": sign_s,
                    "ms_per_op": 1000.0 / sign_s,
                    "secondary_op": "Verify",
                    "secondary_ops_per_sec": ver_s,
                    "secondary_ms_per_op": 1000.0 / ver_s,
                })
            continue
        # Ed25519
        m = re.match(r"253 bits EdDSA \(Ed25519\)\s+([0-9.]+)s\s+([0-9.]+)s\s+([0-9.]+)\s+([0-9.]+)", s)
        if m:
            sign_s, ver_s = float(m.group(3)), float(m.group(4))
            rows.append({
                "family": "Digital Signature",
                "algorithm": "Ed25519",
                "primary_op": "Sign",
                "ops_per_sec": sign_s,
                "ms_per_op": 1000.0 / sign_s,
                "secondary_op": "Verify",
                "secondary_ops_per_sec": ver_s,
                "secondary_ms_per_op": 1000.0 / ver_s,
            })
            continue
        # ML-DSA-65 / ML-DSA-87: keygen signs verify keygens/s sign/s verify/s
        m = re.match(
            r"(ML-DSA-(?:65|87))\s+([0-9.]+)s\s+([0-9.]+)s\s+([0-9.]+)s\s+([0-9.]+)\s+([0-9.]+)\s+([0-9.]+)",
            s,
        )
        if m:
            sign_s, ver_s = float(m.group(6)), float(m.group(7))
            rows.append({
                "family": "Digital Signature",
                "algorithm": m.group(1),
                "primary_op": "Sign",
                "ops_per_sec": sign_s,
                "ms_per_op": 1000.0 / sign_s,
                "secondary_op": "Verify",
                "secondary_ops_per_sec": ver_s,
                "secondary_ms_per_op": 1000.0 / ver_s,
            })
            continue
    return rows


def main() -> None:
    print("Running reproducible OpenSSL single-core microbenchmark...")
    meta = {
        "timestamp_utc": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"),
        "cpu_model": get_cpu_model(),
        "openssl_version": get_openssl_version(),
        "os": f"{platform.system()} {platform.release()} ({platform.machine()})",
        "ia32cap_disable_aes": "~0x200000200000000:0:~0x200",
    }

    aes_hw = run_bulk_cipher("aes-256-gcm", seconds=2)
    chacha_simd = run_bulk_cipher("chacha20-poly1305", seconds=2)
    aes_sw = run_bulk_cipher(
        "aes-256-gcm",
        env_override={"OPENSSL_ia32cap": meta["ia32cap_disable_aes"]},
        seconds=2,
    )
    asym_rows = run_asym_bench(seconds=2)

    bulk_rows = []
    for key, label, mode, parsed in [
        ("aes_256_gcm_hw", "AES-256-GCM", "Hardware (AES-NI + VAES)", aes_hw),
        ("chacha20_poly1305_simd", "ChaCha20-Poly1305", "Vectorized software (AVX2)", chacha_simd),
        ("aes_256_gcm_sw", "AES-256-GCM", "Software fallback (AES-NI off)", aes_sw),
    ]:
        mb_16k = parsed[16384]
        gbps_16k = (mb_16k * 8.0) / 1000.0
        slowdown_16k = aes_hw[16384] / mb_16k
        bulk_rows.append({
            "key": key,
            "cipher": label,
            "mode": mode,
            "mb_s_64b": round(parsed[64], 2),
            "mb_s_256b": round(parsed[256], 2),
            "mb_s_1024b": round(parsed[1024], 2),
            "mb_s_8192b": round(parsed[8192], 2),
            "mb_s_16384b": round(mb_16k, 2),
            "gbps_16384b": round(gbps_16k, 2),
            "time_multiplier_vs_aes_hw": round(slowdown_16k, 2),
        })

    with open(DATA / "openssl_bulk.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(bulk_rows[0].keys()))
        w.writeheader()
        w.writerows(bulk_rows)

    with open(DATA / "openssl_asym.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(asym_rows[0].keys()))
        w.writeheader()
        w.writerows(asym_rows)

    payload = {
        "metadata": meta,
        "bulk": bulk_rows,
        "asymmetric": asym_rows,
    }
    (DATA / "openssl_bench.json").write_text(json.dumps(payload, indent=2) + "\n")
    print("Wrote scripts/data/openssl_{bench.json,bulk.csv,asym.csv}")
    for r in bulk_rows:
        print(
            f"  {r['cipher']:18s} ({r['mode']:30s}): "
            f"{r['mb_s_16384b']:7.1f} MB/s ({r['gbps_16384b']:5.2f} Gbps) "
            f"[{r['time_multiplier_vs_aes_hw']:.2f}x]"
        )


if __name__ == "__main__":
    main()
