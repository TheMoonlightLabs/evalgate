const CORS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
  "Access-Control-Allow-Headers": "Content-Type, X-PAYMENT, X-EvalGate-Demo-Key",
};

function json(data, status = 200, extraHeaders = {}) {
  return new Response(JSON.stringify(data, null, 2), {
    status,
    headers: { "Content-Type": "application/json", ...CORS, ...extraHeaders },
  });
}

async function sha256Hex(str) {
  const buf = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(str));
  return Array.from(new Uint8Array(buf)).map((b) => b.toString(16).padStart(2, "0")).join("");
}

function toMap(records) {
  const m = {};
  for (let i = 0; i < records.length; i++) {
    const r = records[i];
    if (!r || typeof r !== "object") continue;
    const id = String(r.id ?? r.case_id ?? r.name ?? `case_${i}`);
    const passed = Boolean(r.passed ?? r.pass ?? (typeof r.score === "number" ? r.score >= 0.5 : false));
    m[id] = passed;
  }
  return m;
}

function isValidX402Payment(header) {
  if (!header || typeof header !== "string") return false;
  const trimmed = header.trim();
  if (/^0x[0-9a-fA-F]{64}$/.test(trimmed)) return true;
  try {
    const decoded = JSON.parse(atob(trimmed));
    const sig = decoded?.payload?.signature || decoded?.txHash || decoded?.signature || "";
    return typeof sig === "string" && /^(0x)?[0-9a-fA-F]{64,130}$/.test(sig);
  } catch {
    return false;
  }
}

export default {
  async fetch(request) {
    if (request.method === "OPTIONS") return new Response(null, { status: 204, headers: CORS });
    const url = new URL(request.url);

    if (request.method === "GET" && url.pathname === "/health") {
      return json({ ok: true, service: "evalgate-ci", version: "0.2.1" });
    }

    if (request.method === "GET" && url.pathname === "/.well-known/x402") {
      return json({
        x402Version: 1,
        accepts: [
          {
            scheme: "exact",
            network: "base",
            maxAmountRequired: "3000",
            asset: "USDC",
            resource: `${url.origin}/v1/ci/eval-diff`,
            description: "evalgate CI multi-run PASS->FAIL churn matrix + SHA-256 CI receipt ($0.003 USDC)",
            mimeType: "application/json",
          },
        ],
      });
    }

    if (request.method === "POST" && url.pathname === "/v1/ci/eval-diff") {
      const payment = request.headers.get("X-PAYMENT");
      const demo = request.headers.get("X-EvalGate-Demo-Key");
      if (demo !== "evalgate-preview-2026" && !isValidX402Payment(payment)) {
        return json(
          {
            error: payment ? "invalid_x402_payment" : "payment_required",
            message: "Provide valid X-PAYMENT ($0.003 USDC via /.well-known/x402) or X-EvalGate-Demo-Key: evalgate-preview-2026",
            price_usd: 0.003,
          },
          402
        );
      }

      let body;
      try {
        body = await request.json();
      } catch {
        return json({ error: "invalid_json_body" }, 400);
      }

      if (!body || !Array.isArray(body.baseline) || !Array.isArray(body.candidate)) {
        return json({ error: "missing_required_arrays", required: ["baseline", "candidate"] }, 400);
      }

      const maxReg = Number.isInteger(body.max_regressions) ? body.max_regressions : 0;
      const bMap = toMap(body.baseline);
      const cMap = toMap(body.candidate);
      const shared = Object.keys(bMap).filter((k) => k in cMap).sort();

      const passToFail = [];
      const failToPass = [];
      let p2p = 0;
      let f2f = 0;
      for (const id of shared) {
        if (bMap[id] && !cMap[id]) passToFail.push(id);
        else if (!bMap[id] && cMap[id]) failToPass.push(id);
        else if (bMap[id] && cMap[id]) p2p++;
        else f2f++;
      }

      const bPass = p2p + passToFail.length;
      const cPass = p2p + failToPass.length;
      const report = {
        total_shared: shared.length,
        baseline_pass_rate: shared.length ? +(bPass / shared.length).toFixed(4) : 0,
        candidate_pass_rate: shared.length ? +(cPass / shared.length).toFixed(4) : 0,
        pass_to_fail: passToFail,
        fail_to_pass: failToPass,
        regression_churn_rate: bPass ? +(passToFail.length / bPass).toFixed(4) : 0,
        gate_passed: passToFail.length <= maxReg,
        max_regressions: maxReg,
      };
      const receiptSha256 = await sha256Hex(JSON.stringify(report));
      return json({ ok: true, report, ci_receipt_sha256: receiptSha256 });
    }

    return json({ error: "not_found" }, 404);
  },
};
