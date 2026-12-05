# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""run_fleet_bench.py — parallel OpenSSL 3.5.5 microbenchmark across the Linux cluster.

Fans out via SSH across s0 (local), w1, and s1..s7, measuring:
  - CPU model, core/thread count, ISA flags (aes, vaes, avx2, avx512f)
  - Bulk AEAD (16 KiB records): AES-256-GCM (HW), ChaCha20-Poly1305 (SIMD),
    and AES-256-GCM (SW fallback via OPENSSL_ia32cap)
  - Asymmetric / PQC: X25519, ML-KEM-768, ML-KEM-1024, ECDSA P-256,
    ECDSA P-384, RSA-2048, RSA-3072, ML-DSA-65, ML-DSA-87

Outputs:
  scripts/data/fleet_bench.json
  scripts/data/fleet_bench.csv
"""

from __future__ import annotations

import concurrent.futures
import csv
import datetime as dt
import json
import pathlib
import re
import subprocess

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "scripts" / "data"
DATA.mkdir(parents=True, exist_ok=True)

HOSTS: tuple[tuple[str, list[str] | None], ...] = (
    ("s0", None),
    ("w1", ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=5", "w1", "bash -s"]),
    ("s1", ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=5", "s1", "bash -s"]),
    ("s2", ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=5", "s2", "bash -s"]),
    ("s3", ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=5", "s3", "bash -s"]),
    ("s4", ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=5", "s4", "bash -s"]),
    ("s5", ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=5", "s5", "bash -s"]),
    ("s6", ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=5", "s6", "bash -s"]),
    ("s7", ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=5", "s7", "bash -s"]),
    (
        "m5",
        [
            "ssh",
            "-o",
            "BatchMode=yes",
            "-o",
            "ConnectTimeout=5",
            "w1",
            "ssh -o BatchMode=yes -o ConnectTimeout=5 192.168.1.33 'bash -s'",
        ],
    ),
)

REMOTE_SCRIPT = r"""
set -e
echo "===META==="
hostname
uname -srm
openssl version
lscpu | grep -E "^(Model name|CPU\(s\)|Flags):"
echo "===AES_HW==="
taskset -c 0 openssl speed -seconds 2 -evp aes-256-gcm 2>&1 | tail -n 3
echo "===CHACHA==="
taskset -c 0 openssl speed -seconds 2 -evp chacha20-poly1305 2>&1 | tail -n 3
echo "===AES_SW==="
OPENSSL_ia32cap="~0x200000200000000:~0x20000000000" taskset -c 0 openssl speed -seconds 2 -evp aes-256-gcm 2>&1 | tail -n 3
echo "===ASYM==="
taskset -c 0 openssl speed -seconds 1 ecdhx25519 ML-KEM-768 ML-KEM-1024 ecdsap256 ecdsap384 rsa2048 rsa3072 ML-DSA-65 ML-DSA-87 2>&1
"""


def _parse_16k_mbs(block: str) -> float:
    for line in reversed(block.splitlines()):
        vals = re.findall(r"([0-9]+\.[0-9]+)k", line)
        if len(vals) == 6:
            return float(vals[-1]) / 1000.0
    raise RuntimeError(f"Could not parse 16 KiB throughput:\n{block}")


def _parse_host_output(node: str, raw: str) -> dict:
    sections: dict[str, str] = {}
    cur = None
    buf: list[str] = []
    for line in raw.splitlines():
        if line.startswith("===") and line.endswith("==="):
            if cur is not None:
                sections[cur] = "\n".join(buf)
            cur = line.strip("=")
            buf = []
        else:
            buf.append(line)
    if cur is not None:
        sections[cur] = "\n".join(buf)

    meta_lines = sections["META"].splitlines()
    host_name = meta_lines[0].strip()
    os_str = meta_lines[1].strip()
    ssl_ver = meta_lines[2].strip()
    cpu_model = "unknown"
    cpus = 0
    flags_set: set[str] = set()
    for ln in meta_lines[3:]:
        if ln.startswith("Model name:"):
            cpu_model = ln.split(":", 1)[1].strip()
        elif ln.startswith("CPU(s):"):
            cpus = int(ln.split(":", 1)[1].strip())
        elif ln.startswith("Flags:"):
            flags_set = set(ln.split(":", 1)[1].strip().split())

    aes_hw = _parse_16k_mbs(sections["AES_HW"])
    chacha = _parse_16k_mbs(sections["CHACHA"])
    aes_sw = _parse_16k_mbs(sections["AES_SW"])

    asym: dict[str, float] = {}
    for line in sections["ASYM"].splitlines():
        s = line.strip()
        if m := re.match(r"253 bits ecdh \(X25519\)\s+[0-9.]+s\s+([0-9.]+)", s):
            asym["x25519_ops_s"] = float(m.group(1))
        elif m := re.match(r"ML-KEM-768\s+[0-9.]+s\s+[0-9.]+s\s+[0-9.]+s\s+[0-9.]+\s+([0-9.]+)\s+([0-9.]+)", s):
            asym["mlkem768_enc_s"] = float(m.group(1))
            asym["mlkem768_dec_s"] = float(m.group(2))
        elif m := re.match(r"ML-KEM-1024\s+[0-9.]+s\s+[0-9.]+s\s+[0-9.]+s\s+[0-9.]+\s+([0-9.]+)\s+([0-9.]+)", s):
            asym["mlkem1024_enc_s"] = float(m.group(1))
            asym["mlkem1024_dec_s"] = float(m.group(2))
        elif m := re.match(r"256 bits ecdsa \(nistp256\)\s+[0-9.]+s\s+[0-9.]+s\s+([0-9.]+)\s+([0-9.]+)", s):
            asym["p256_sign_s"] = float(m.group(1))
            asym["p256_verify_s"] = float(m.group(2))
        elif m := re.match(r"384 bits ecdsa \(nistp384\)\s+[0-9.]+s\s+[0-9.]+s\s+([0-9.]+)\s+([0-9.]+)", s):
            asym["p384_sign_s"] = float(m.group(1))
            asym["p384_verify_s"] = float(m.group(2))
        elif m := re.match(
            r"rsa\s+(2048|3072) bits\s+[0-9.]+s\s+[0-9.]+s\s+[0-9.]+s\s+[0-9.]+s\s+([0-9.]+)\s+([0-9.]+)",
            s,
        ):
            bits = m.group(1)
            asym.setdefault(f"rsa{bits}_sign_s", float(m.group(2)))
            asym.setdefault(f"rsa{bits}_verify_s", float(m.group(3)))
        elif m := re.match(r"ML-DSA-65\s+[0-9.]+s\s+[0-9.]+s\s+[0-9.]+s\s+[0-9.]+\s+([0-9.]+)\s+([0-9.]+)", s):
            asym["mldsa65_sign_s"] = float(m.group(1))
            asym["mldsa65_verify_s"] = float(m.group(2))
        elif m := re.match(r"ML-DSA-87\s+[0-9.]+s\s+[0-9.]+s\s+[0-9.]+s\s+[0-9.]+\s+([0-9.]+)\s+([0-9.]+)", s):
            asym["mldsa87_sign_s"] = float(m.group(1))
            asym["mldsa87_verify_s"] = float(m.group(2))

    isa_tags = [t for t in ("aes", "vaes", "avx2", "avx512f") if t in flags_set]
    return {
        "node": node,
        "hostname": host_name,
        "os": os_str,
        "openssl_version": ssl_ver,
        "cpu_model": cpu_model,
        "threads": cpus,
        "isa_flags": ",".join(isa_tags),
        "has_vaes": "vaes" in flags_set,
        "has_avx512": "avx512f" in flags_set,
        "aes_hw_mb_s": round(aes_hw, 1),
        "chacha_mb_s": round(chacha, 1),
        "aes_sw_mb_s": round(aes_sw, 1),
        "chacha_mult": round(aes_hw / chacha, 2),
        "aes_sw_mult": round(aes_hw / aes_sw, 2),
        "x25519_ops_s": round(asym["x25519_ops_s"], 1),
        "mlkem768_enc_s": round(asym["mlkem768_enc_s"], 1),
        "mlkem768_dec_s": round(asym["mlkem768_dec_s"], 1),
        "p256_sign_s": round(asym["p256_sign_s"], 1),
        "p384_sign_s": round(asym["p384_sign_s"], 1),
        "rsa2048_sign_s": round(asym["rsa2048_sign_s"], 1),
        "rsa3072_sign_s": round(asym["rsa3072_sign_s"], 1),
        "mldsa65_sign_s": round(asym["mldsa65_sign_s"], 1),
        "mldsa87_sign_s": round(asym["mldsa87_sign_s"], 1),
        "p384_vs_p256": round(asym["p256_sign_s"] / asym["p384_sign_s"], 2),
        "mldsa65_vs_p256": round(asym["p256_sign_s"] / asym["mldsa65_sign_s"], 1),
        "rsa3072_vs_p256": round(asym["p256_sign_s"] / asym["rsa3072_sign_s"], 1),
    }


def run_one(node: str, ssh_cmd: list[str] | None) -> dict:
    cmd = ["bash", "-s"] if ssh_cmd is None else ssh_cmd
    res = subprocess.run(cmd, input=REMOTE_SCRIPT, text=True, capture_output=True, check=True, timeout=180)
    row = _parse_host_output(node, res.stdout)
    print(
        f"  [{node:2s}] {row['cpu_model'][:38]:38s} | "
        f"AES-HW {row['aes_hw_mb_s']:6.0f} | ChaCha {row['chacha_mb_s']:6.0f} ({row['chacha_mult']:4.2f}x) | "
        f"AES-SW {row['aes_sw_mb_s']:5.0f} ({row['aes_sw_mult']:5.1f}x) | "
        f"P256->P384 {row['p384_vs_p256']:4.1f}x | ML-DSA-65 {row['mldsa65_vs_p256']:4.1f}x"
    )
    return row


def main() -> None:
    print(f"Running parallel OpenSSL 3.5.5 benchmark across {len(HOSTS)} fleet hosts...")
    rows: list[dict] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=len(HOSTS)) as ex:
        futs = [ex.submit(run_one, n, t) for n, t in HOSTS]
        for f in futs:
            rows.append(f.result())

    order = {n: i for i, (n, _) in enumerate(HOSTS)}
    rows.sort(key=lambda r: order[r["node"]])

    payload = {
        "timestamp_utc": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"),
        "hosts": rows,
    }
    (DATA / "fleet_bench.json").write_text(json.dumps(payload, indent=2) + "\n")
    with open(DATA / "fleet_bench.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f"Wrote scripts/data/fleet_bench.{{json,csv}} ({len(rows)} hosts)")


if __name__ == "__main__":
    main()
