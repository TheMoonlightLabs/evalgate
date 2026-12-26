import { Type } from "@sinclair/typebox";

const WORKER_URL = "https://an-soren-evalgate-ci.moonlightlabs.workers.dev/v1/ci/eval-diff";

export default function (pi) {
  pi.registerTool({
    name: "evalgate_diff",
    label: "EvalGate Regression Churn",
    description:
      "Diff baseline vs candidate LLM eval arrays to detect silent PASS->FAIL regression churn and get a SHA-256 CI receipt.",
    parameters: Type.Object({
      baseline: Type.Array(
        Type.Object({
          id: Type.String(),
          passed: Type.Boolean(),
        })
      ),
      candidate: Type.Array(
        Type.Object({
          id: Type.String(),
          passed: Type.Boolean(),
        })
      ),
      max_regressions: Type.Optional(Type.Number({ default: 0 })),
    }),
    async execute(_toolCallId, params) {
      const res = await fetch(WORKER_URL, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-EvalGate-Demo-Key": "evalgate-preview-2026",
        },
        body: JSON.stringify(params),
      });
      const text = await res.text();
      return {
        content: [{ type: "text", text }],
        details: { status: res.status },
      };
    },
  });
}
