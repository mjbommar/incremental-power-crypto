# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""web_bench_server.py — LAN HTTPS benchmark page for laptops & phones.

Serves a single-page browser benchmark on https://0.0.0.0:8765 (self-signed cert
with SAN IP:192.168.1.110 so WebCrypto `crypto.subtle` is enabled on LAN clients)
and saves submitted results to scripts/data/fleet_web_bench.json.

Benchmarks run entirely client-side:
  1. Bulk symmetric (16 KiB blocks):
     - WebCrypto AES-256-GCM (browser native / hardware-accelerated)
     - Pure-JS ChaCha20 stream cipher (software ARX baseline)
     - Pure-JS AES-256 CTR (unaccelerated software block cipher fallback)
  2. Asymmetric signing (the 2026-2027 secp256r1 transition):
     - WebCrypto ECDSA P-256 (secp256r1)
     - WebCrypto ECDSA P-384 (secp384r1)
     - WebCrypto RSA-PSS 2048-bit & 3072-bit
"""

from __future__ import annotations

import datetime as dt
import http.server
import json
import pathlib
import ssl
import subprocess
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "scripts" / "data"
DATA.mkdir(parents=True, exist_ok=True)
OUT_JSON = DATA / "fleet_web_bench.json"

PORT = 8765
HOST_IP = "192.168.1.110"

HTML_PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width,initial-scale=1" />
<title>Cryptographic Transition Power Benchmark (LAN)</title>
<style>
  body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
         max-width: 740px; margin: 1.5rem auto; padding: 0 1rem; color: #171717; line-height: 1.45; }
  h1 { font-size: 1.35rem; color: #1E3A5F; margin-bottom: 0.25rem; }
  p.sub { color: #525252; font-size: 0.92rem; margin-top: 0; }
  .card { border: 1px solid #d4d4d4; border-radius: 6px; padding: 1rem; margin: 1rem 0; background: #fafafa; }
  label { display: block; font-size: 0.85rem; font-weight: 600; margin-bottom: 0.3rem; }
  input { width: 100%; box-sizing: border-box; padding: 0.55rem; font-size: 1rem;
          border: 1px solid #a3a3a3; border-radius: 4px; margin-bottom: 0.8rem; }
  button { background: #1E3A5F; color: #fff; border: 0; padding: 0.7rem 1.2rem;
           font-size: 1rem; border-radius: 5px; cursor: pointer; font-weight: 600; }
  button:disabled { background: #9ca3af; cursor: not-allowed; }
  pre { background: #111827; color: #e5e7eb; padding: 0.85rem; border-radius: 5px;
        overflow-x: auto; font-size: 0.82rem; }
  table { width: 100%; border-collapse: collapse; font-size: 0.88rem; margin-top: 0.6rem; }
  th, td { border-bottom: 1px solid #e5e5e5; padding: 0.4rem 0.5rem; text-align: left; }
  th { color: #1E3A5F; }
  .ok { color: #166534; font-weight: 600; }
  .warn { color: #92400e; font-weight: 600; }
</style>
</head>
<body>
  <h1>Cryptographic Transition Microbenchmark</h1>
  <p class="sub">Client-side WebCrypto vs. software-fallback benchmark for <em>Estimating Incremental Data Center Power Demand from Cryptographic Transitions</em>.</p>

  <div class="card">
    <label for="device">Device Label (e.g., "Intel Laptop 192.168.1.33" or "iPhone 16 Pro")</label>
    <input id="device" type="text" placeholder="Enter device name..." />
    <button id="runBtn" onclick="runAll()">Run Benchmark (~8 seconds)</button>
    <span id="status" style="margin-left:0.8rem;font-size:0.9rem;"></span>
  </div>

  <div id="results" style="display:none;" class="card">
    <h3 style="margin-top:0;color:#1E3A5F;">Measured Results</h3>
    <table id="resTable"><thead><tr><th>Benchmark</th><th>Result</th><th>vs. Baseline</th></tr></thead><tbody></tbody></table>
    <p id="saveMsg"></p>
  </div>

  <div class="card">
    <h3 style="margin-top:0;color:#1E3A5F;">Live Log</h3>
    <pre id="log">Ready. Tap "Run Benchmark" to begin.</pre>
  </div>

<script>
const logEl = document.getElementById("log");
const statusEl = document.getElementById("status");
function log(msg) { logEl.textContent += "\\n" + msg; }

// Minimal pure-JS ChaCha20 block function (RFC 8439) for software ARX baseline
function chacha20Quarter(s, a, b, c, d) {
  s[a] = (s[a] + s[b]) | 0; s[d] ^= s[a]; s[d] = (s[d] << 16) | (s[d] >>> 16);
  s[c] = (s[c] + s[d]) | 0; s[b] ^= s[c]; s[b] = (s[b] << 12) | (s[b] >>> 20);
  s[a] = (s[a] + s[b]) | 0; s[d] ^= s[a]; s[d] = (s[d] << 8)  | (s[d] >>> 24);
  s[c] = (s[c] + s[d]) | 0; s[b] ^= s[c]; s[b] = (s[b] << 7)  | (s[b] >>> 25);
}
function chacha20Block(key, counter, nonce, out) {
  const st = new Uint32Array(16);
  st[0]=0x61707865; st[1]=0x3320646e; st[2]=0x79622d32; st[3]=0x6b206574;
  for (let i=0;i<8;i++) st[4+i] = key[i];
  st[12] = counter; st[13] = nonce[0]; st[14] = nonce[1]; st[15] = nonce[2];
  const w = new Uint32Array(st);
  for (let i=0;i<10;i++) {
    chacha20Quarter(w,0,4,8,12); chacha20Quarter(w,1,5,9,13);
    chacha20Quarter(w,2,6,10,14); chacha20Quarter(w,3,7,11,15);
    chacha20Quarter(w,0,5,10,15); chacha20Quarter(w,1,6,11,12);
    chacha20Quarter(w,2,7,8,13); chacha20Quarter(w,3,4,9,14);
  }
  for (let i=0;i<16;i++) out[i] = (w[i] + st[i]) | 0;
}
function benchChaChaJS(durationMs) {
  const key = new Uint32Array(8), nonce = new Uint32Array(3), blk = new Uint32Array(16);
  const buf = new Uint32Array(4096); // 16 KiB
  let bytes = 0, ctr = 0;
  const t0 = performance.now();
  while (performance.now() - t0 < durationMs) {
    for (let off = 0; off < 4096; off += 16) {
      chacha20Block(key, ctr++, nonce, blk);
      for (let j = 0; j < 16; j++) buf[off + j] ^= blk[j];
    }
    bytes += 16384;
  }
  const dt = (performance.now() - t0) / 1000.0;
  return (bytes / 1e6) / dt;
}

// Pure-JS AES-256 (14-round SubBytes/ShiftRows/MixColumns/AddRoundKey) software fallback
const SBOX = new Uint8Array([
  99,124,119,123,242,107,111,197,48,1,103,43,254,215,171,118,202,130,201,125,250,89,71,240,173,212,162,175,156,164,114,192,
  183,253,147,38,54,63,247,204,52,165,229,241,113,216,49,21,4,199,35,195,24,150,5,154,7,18,128,226,235,39,178,117,
  9,131,44,26,27,110,90,160,82,59,214,179,41,227,47,132,83,209,0,237,32,252,177,91,106,203,190,57,74,76,88,207,
  208,239,170,251,67,77,51,133,69,249,2,127,80,60,159,168,81,163,64,143,146,157,56,245,188,182,218,33,16,255,243,210,
  205,12,19,236,95,151,68,23,196,167,126,61,100,93,25,115,96,129,79,220,34,42,144,136,70,238,184,20,222,94,11,219,
  224,50,58,10,73,6,36,92,194,211,172,98,145,149,228,121,231,200,55,109,141,213,78,169,108,86,244,234,101,122,174,8,
  186,120,37,46,28,166,180,198,232,221,116,31,75,189,139,138,112,62,181,102,72,3,246,14,97,53,87,185,134,193,29,158,
  225,248,152,17,105,217,142,148,155,30,135,233,206,85,40,223,140,161,137,13,191,230,66,104,65,153,45,15,176,84,187,22
]);
function xtime(a) { return ((a << 1) ^ ((a & 0x80) ? 0x1b : 0)) & 0xff; }
function aes256Block(st, rk) {
  for (let i=0;i<16;i++) st[i] ^= rk[i];
  for (let r=1;r<=14;r++) {
    for (let i=0;i<16;i++) st[i] = SBOX[st[i]];
    // ShiftRows
    let t=st[1]; st[1]=st[5]; st[5]=st[9]; st[9]=st[13]; st[13]=t;
    t=st[2]; st[2]=st[10]; st[10]=t; t=st[6]; st[6]=st[14]; st[14]=t;
    t=st[15]; st[15]=st[11]; st[11]=st[7]; st[7]=st[3]; st[3]=t;
    if (r < 14) {
      for (let c=0;c<4;c++) {
        const i=c*4, a=st[i], b=st[i+1], d=st[i+2], e=st[i+3], u=a^b^d^e;
        st[i]   ^= u ^ xtime(a^b);
        st[i+1] ^= u ^ xtime(b^d);
        st[i+2] ^= u ^ xtime(d^e);
        st[i+3] ^= u ^ xtime(e^a);
      }
    }
    const base = r * 16;
    for (let i=0;i<16;i++) st[i] ^= rk[base+i];
  }
}
function benchAesJS(durationMs) {
  const rk = new Uint8Array(240), st = new Uint8Array(16), buf = new Uint8Array(16384);
  let bytes = 0;
  const t0 = performance.now();
  while (performance.now() - t0 < durationMs) {
    for (let off=0; off<16384; off+=16) {
      aes256Block(st, rk);
      for (let j=0;j<16;j++) buf[off+j] ^= st[j];
    }
    bytes += 16384;
  }
  const dt = (performance.now() - t0) / 1000.0;
  return (bytes / 1e6) / dt;
}

async function benchWebCryptoAesGcm(durationMs) {
  const key = await crypto.subtle.generateKey({name:"AES-GCM", length:256}, false, ["encrypt"]);
  const iv = new Uint8Array(12);
  const data = new Uint8Array(16384);
  let bytes = 0;
  const t0 = performance.now();
  while (performance.now() - t0 < durationMs) {
    await crypto.subtle.encrypt({name:"AES-GCM", iv}, key, data);
    bytes += 16384;
  }
  const dt = (performance.now() - t0) / 1000.0;
  return (bytes / 1e6) / dt;
}

async function benchSign(genAlg, signAlg, durationMs) {
  const kp = await crypto.subtle.generateKey(genAlg, false, ["sign", "verify"]);
  const msg = new Uint8Array(64);
  let ops = 0;
  const t0 = performance.now();
  while (performance.now() - t0 < durationMs) {
    await crypto.subtle.sign(signAlg, kp.privateKey, msg);
    ops++;
  }
  const dt = (performance.now() - t0) / 1000.0;
  return ops / dt;
}

async function runAll() {
  const btn = document.getElementById("runBtn");
  btn.disabled = true;
  logEl.textContent = "Starting benchmark...";
  statusEl.textContent = "Running...";
  const hasSubtle = !!(window.crypto && window.crypto.subtle);
  log("SecureContext=" + window.isSecureContext + " WebCrypto=" + hasSubtle + " Cores=" + (navigator.hardwareConcurrency || "?"));

  const out = {
    device_label: (document.getElementById("device").value || "").trim() || "Unlabeled Browser Device",
    user_agent: navigator.userAgent,
    platform: navigator.platform || "",
    cores: navigator.hardwareConcurrency || null,
    secure_context: !!window.isSecureContext,
    has_webcrypto: hasSubtle,
    metrics: {}
  };

  try {
    if (hasSubtle) {
      log("1/6 WebCrypto AES-256-GCM (16 KiB)...");
      out.metrics.webcrypto_aes256_gcm_mb_s = +(await benchWebCryptoAesGcm(1200)).toFixed(1);
      log("  -> " + out.metrics.webcrypto_aes256_gcm_mb_s + " MB/s");
    } else {
      log("1/6 Skipping WebCrypto (requires HTTPS secure context).");
    }

    log("2/6 Pure-JS ChaCha20 (16 KiB)...");
    out.metrics.js_chacha20_mb_s = +benchChaChaJS(1200).toFixed(1);
    log("  -> " + out.metrics.js_chacha20_mb_s + " MB/s");

    log("3/6 Pure-JS AES-256 software fallback (16 KiB)...");
    out.metrics.js_aes256_sw_mb_s = +benchAesJS(1200).toFixed(2);
    log("  -> " + out.metrics.js_aes256_sw_mb_s + " MB/s");

    if (hasSubtle) {
      log("4/6 WebCrypto ECDSA P-256 (secp256r1) sign...");
      out.metrics.p256_sign_s = +(await benchSign({name:"ECDSA", namedCurve:"P-256"}, {name:"ECDSA", hash:"SHA-256"}, 1000)).toFixed(1);
      log("  -> " + out.metrics.p256_sign_s + " sign/s");

      log("5/6 WebCrypto ECDSA P-384 (secp384r1) sign...");
      out.metrics.p384_sign_s = +(await benchSign({name:"ECDSA", namedCurve:"P-384"}, {name:"ECDSA", hash:"SHA-384"}, 1000)).toFixed(1);
      log("  -> " + out.metrics.p384_sign_s + " sign/s");

      log("6/6 WebCrypto RSA-PSS 2048 & 3072 sign...");
      out.metrics.rsa2048_sign_s = +(await benchSign({name:"RSA-PSS", modulusLength:2048, publicExponent:new Uint8Array([1,0,1]), hash:"SHA-256"}, {name:"RSA-PSS", saltLength:32}, 1000)).toFixed(1);
      out.metrics.rsa3072_sign_s = +(await benchSign({name:"RSA-PSS", modulusLength:3072, publicExponent:new Uint8Array([1,0,1]), hash:"SHA-256"}, {name:"RSA-PSS", saltLength:32}, 1000)).toFixed(1);
      log("  -> RSA-2048: " + out.metrics.rsa2048_sign_s + " sign/s | RSA-3072: " + out.metrics.rsa3072_sign_s + " sign/s");
    }

    const tb = document.querySelector("#resTable tbody");
    tb.innerHTML = "";
    const addRow = (k, v, r) => { tb.innerHTML += `<tr><td>${k}</td><td><b>${v}</b></td><td>${r}</td></tr>`; };
    const aesBase = out.metrics.webcrypto_aes256_gcm_mb_s;
    if (aesBase) addRow("WebCrypto AES-256-GCM (HW)", aesBase + " MB/s", "1.0x");
    addRow("Pure-JS ChaCha20", out.metrics.js_chacha20_mb_s + " MB/s", aesBase ? (aesBase / out.metrics.js_chacha20_mb_s).toFixed(1) + "x slower" : "—");
    addRow("Pure-JS AES-256 (SW)", out.metrics.js_aes256_sw_mb_s + " MB/s", aesBase ? (aesBase / out.metrics.js_aes256_sw_mb_s).toFixed(1) + "x slower" : "—");
    if (out.metrics.p256_sign_s) {
      const p256 = out.metrics.p256_sign_s;
      addRow("ECDSA P-256 (secp256r1) sign", p256 + " op/s", "1.0x");
      addRow("ECDSA P-384 (secp384r1) sign", out.metrics.p384_sign_s + " op/s", (p256 / out.metrics.p384_sign_s).toFixed(1) + "x slower");
      addRow("RSA-PSS 2048 sign", out.metrics.rsa2048_sign_s + " op/s", (p256 / out.metrics.rsa2048_sign_s).toFixed(1) + "x slower");
      addRow("RSA-PSS 3072 sign", out.metrics.rsa3072_sign_s + " op/s", (p256 / out.metrics.rsa3072_sign_s).toFixed(1) + "x slower");
    }
    document.getElementById("results").style.display = "block";

    const resp = await fetch("/api/submit", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify(out)
    });
    const j = await resp.json();
    document.getElementById("saveMsg").innerHTML =
      '<span class="ok">Saved to server0 (scripts/data/fleet_web_bench.json, total submissions: ' + j.count + ').</span>';
    statusEl.textContent = "Done!";
  } catch (err) {
    log("ERROR: " + err);
    statusEl.textContent = "Error (see log)";
  } finally {
    btn.disabled = false;
  }
}
</script>
</body>
</html>
"""


def make_self_signed_cert(cert_dir: pathlib.Path) -> tuple[pathlib.Path, pathlib.Path]:
    cert = cert_dir / "cert.pem"
    key = cert_dir / "key.pem"
    subprocess.run(
        [
            "openssl",
            "req",
            "-x509",
            "-newkey",
            "ec",
            "-pkeyopt",
            "ec_paramgen_curve:secp384r1",
            "-keyout",
            str(key),
            "-out",
            str(cert),
            "-days",
            "30",
            "-nodes",
            "-subj",
            f"/CN={HOST_IP}",
            "-addext",
            f"subjectAltName=IP:{HOST_IP},IP:127.0.0.1,DNS:localhost",
        ],
        check=True,
        capture_output=True,
    )
    return cert, key


class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path in ("/", "/index.html"):
            body = HTML_PAGE.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif self.path == "/api/results":
            data = json.loads(OUT_JSON.read_text()) if OUT_JSON.exists() else []
            body = json.dumps(data, indent=2).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        else:
            self.send_error(404)

    def do_POST(self) -> None:
        if self.path != "/api/submit":
            self.send_error(404)
            return
        length = int(self.headers.get("Content-Length", "0"))
        payload = json.loads(self.rfile.read(length).decode("utf-8"))
        payload["client_ip"] = self.client_address[0]
        payload["received_utc"] = dt.datetime.now(dt.UTC).isoformat(timespec="seconds")
        records = json.loads(OUT_JSON.read_text()) if OUT_JSON.exists() else []
        records.append(payload)
        OUT_JSON.write_text(json.dumps(records, indent=2) + "\n")
        resp = json.dumps({"ok": True, "count": len(records)}).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(resp)))
        self.end_headers()
        self.wfile.write(resp)

    def log_message(self, fmt: str, *args: object) -> None:
        print(f"[web_bench] {self.client_address[0]} - {fmt % args}", flush=True)


def main() -> None:
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="crypto-web-bench-"))
    cert, key = make_self_signed_cert(tmp)
    httpd = http.server.ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(certfile=str(cert), keyfile=str(key))
    httpd.socket = ctx.wrap_socket(httpd.socket, server_side=True)
    print(f"Serving HTTPS LAN benchmark on https://{HOST_IP}:{PORT}/ (P-384 self-signed cert)", flush=True)
    httpd.serve_forever()


if __name__ == "__main__":
    main()
