# Detailed report: OpenTelemetry for AI observability, December 2026

*Version 1.0 · Prepared 3 December 2026 · Status of all GenAI conventions: **Development** (not stable).*
A PDF copy of this report is at [`docs/artifacts/otel-updates-report.pdf`](../artifacts/otel-updates-report.pdf).

## 1. Executive summary

* The OpenTelemetry GenAI semantic conventions now have their **own repository**, `semantic-conventions-genai`, with a first release (**v0.1.0**) built on core semantic conventions **v1.45.0**. They were removed from the main repository in v1.42.0.
* v0.1.0 **restructures metrics**: per-operation duration histograms and per-kind token metrics replace the single `gen_ai.client.token.usage` histogram. Any dashboard, alert or cost query keyed on the old name needs a migration.
* **Agentic coverage is now broad**: `invoke_agent`, `plan`, `execute_tool`, retrieval and memory operations, agent-run metrics, MCP and A2A spans and metrics, and the `gen_ai.evaluation.result` event.
* **Weaver** (v0.28.0 tested) can check a registry, diff versions and, most usefully, **live-check real telemetry** against the conventions. The `semantic-conventions-conformance` project uses it to validate real instrumentation libraries.
* We ran Weaver live-check against this repository's three demo apps. It found a small number of fixable span problems (fixed in this change set) and a large, deliberate gap: our metrics use un-namespaced attributes and custom names that no registry declares.
* **Recommendation:** adopt in the order of the [adoption playbook](adoption-playbook.md): pin versions, measure, fix spans, dual-emit standard metrics, migrate dashboards, then namespace custom attributes. Do not change names and dashboards in the same release.

## 2. Scope and method

| Item | Detail |
|---|---|
| Question | What changed in OpenTelemetry for GenAI and agentic telemetry, what else should we adopt, and does our telemetry conform? |
| Sources | Repositories and release notes of `semantic-conventions-genai`, `semantic-conventions`, `semantic-conventions-conformance`, `weaver`, `opentelemetry-python-genai`, the specification and Collector changelogs; the opentelemetry.io blog for declarative configuration, OBI and profiles. |
| Verification | Weaver v0.28.0 binary run against `conformance/registry` and the three demo apps over OTLP; Collector, spec and semconv release notes read directly. |
| Limits | All GenAI items are Development stability. Release numbers move monthly. Items marked "verify" were taken from changelogs and not re-tested. Cloud cost and review figures in the diagrams are indicative and advisory. |

## 3. GenAI semantic conventions (v0.1.0)

### 3.1 Repository and versioning

The registry declares a dependency on core semconv v1.45.0 and uses Weaver's `definition/2` format. Version the GenAI conventions separately from HTTP, database and messaging conventions, and pin both. Release notes measure changes against core v1.41.0, the last release that still contained GenAI.

### 3.2 Spans

| Operation | Span type | Kind | Name |
|---|---|---|---|
| Model call | `gen_ai.client.inference` | client | `{operation} {request.model}` |
| Embeddings | `gen_ai.client.embeddings` | client | `{operation} {request.model}` |
| Agent invocation | `gen_ai.client.invoke_agent` / `gen_ai.invoke_agent.internal` | client / internal | `invoke_agent {agent.name}` |
| Planning | `gen_ai.plan.internal` | internal | `plan {agent.name}` |
| Tool execution | `gen_ai.execute_tool` | internal | `execute_tool {tool.name}` |
| Retrieval | `gen_ai.retrieval`, `gen_ai.retrieval.client` | internal / client | `{operation}` / `{operation} {data_source.id}` |
| Memory, fetch response, create agent, realtime | `gen_ai.memory.client`, `gen_ai.fetch_response.client`, `gen_ai.create_agent.client`, `gen_ai.realtime_inference.client` | client | operation-specific |
| MCP and A2A | `mcp.client`, `mcp.server`, `a2a.client`, `a2a.server` | client / server | `{mcp.method.name} {target}`, `{a2a.method.name}` |

### 3.3 Metrics

| Group | Metrics |
|---|---|
| Duration | `gen_ai.client.operation.duration`, `gen_ai.client.inference.duration`, `gen_ai.client.embeddings.duration`, `gen_ai.client.invoke_agent.duration`, `gen_ai.execute_tool.duration`, `gen_ai.retrieval.duration` |
| Streaming | `gen_ai.client.inference.time_to_first_chunk`, `gen_ai.client.inference.time_per_output_chunk` |
| Server side | `gen_ai.server.request.duration`, `gen_ai.server.time_to_first_token`, `gen_ai.server.time_per_output_token` |
| Agent run | `gen_ai.invoke_agent.duration`, `gen_ai.invoke_agent.inference_calls`, `gen_ai.invoke_agent.tool_calls` |
| Tokens, counters | `gen_ai.client.inference.usage.input_tokens`, `…output_tokens`, `…cache_read.input_tokens`, `…cache_write.input_tokens`, `…reasoning.output_tokens` |
| Tokens, histograms | `gen_ai.client.inference.operation.input_tokens`, `…operation.output_tokens`, `gen_ai.client.embeddings.operation.input_tokens` |
| MCP | `mcp.client.operation.duration`, `mcp.server.operation.duration`, `mcp.client.session.duration`, `mcp.server.session.duration` |

### 3.4 Events and entities

Events: `gen_ai.client.inference.operation.details` (content), `gen_ai.evaluation.result`, per-operation `*.exception`, realtime session started and ended. Entity: `gen_ai.main_agent` (its `gen_ai.main_agent.id` attribute is required).

### 3.5 Content capture

| `OTEL_INSTRUMENTATION_GENAI_CAPTURE_CONTENT` | Behaviour |
|---|---|
| `NO_CONTENT` (default) | Nothing recorded |
| `SPAN_ONLY` | Content as span attributes |
| `EVENT_ONLY` | Content in the details event |
| `SPAN_AND_EVENT` | Both |

!!! warning "Variable-name mismatch"
    The specification uses `…_CAPTURE_CONTENT`. When researched, the Python `opentelemetry-util-genai` package still read `…_CAPTURE_MESSAGE_CONTENT`. Set the name your instrumentation version reads and verify with a canary prompt.

## 4. Agentic conventions in practice

```text
invoke_agent  (agent run)
 ├─ plan                 (optional planning step)
 ├─ chat {model}         (inference, client)
 ├─ execute_tool {tool}  (internal)
 ├─ retrieval            (internal or client)
 └─ invoke_agent {sub}   (sub-agent, internal)
```

| Handbook concern | Standard signal |
|---|---|
| Steps and tool calls per run, loop detection | `gen_ai.invoke_agent.inference_calls`, `gen_ai.invoke_agent.tool_calls` |
| Tool latency and errors | `gen_ai.execute_tool.duration` with `error.type` |
| Tool servers | MCP client and server spans and durations |
| Agent-to-agent calls | A2A spans |
| Online scores | `gen_ai.evaluation.result` event |
| Conversation continuity | `gen_ai.conversation.id`, plus a conversation-compacted attribute for context compaction |

## 5. Weaver

| Command | Purpose |
|---|---|
| `registry check` | Lint a registry and policies; CI gate for your conventions |
| `registry generate` | Render docs, code or dashboards from the registry |
| `registry diff` | Breaking-change report between registry versions |
| `registry stats` | Counts by signal and stability |
| `registry live-check` | Score real telemetry (OTLP, file, stdin) against the registry |
| `registry infer` | Draft a registry from observed telemetry |
| `registry emit` | Emit sample telemetry from a registry |
| `registry package`, `registry mcp` | Package a registry; expose it to AI tools |

**Live-check essentials.** Findings are `violation`, `improvement` or `information`. Spans must be bound to signals with `[[live-check.matchers]]`; dependency signals need `--include-unreferenced`; configuration is loaded with `--config`; custom checks are Rego in package `live_check_advice`; stop the receiver with an inactivity timeout or `POST localhost:4320/stop`.

## 6. Conformance project

`semantic-conventions-conformance` runs scenario programs per language and library (GenAI, HTTP, database, browser) and validates the output with Weaver live-check. For GenAI it provides a mock LLM server, Rego policies (span-name format, required attributes per operation, content checks) and a per-tool `conformance.yaml`. The GenAI repository carries Python reference implementations and a compliance matrix.

Use it to choose and pin instrumentation libraries: check which operations and attributes a library really emits before standardising on it.

## 7. Results for the demo apps

`conformance/run.sh` starts live-check, runs the three apps for 20 seconds and summarises findings.

| Finding class | Status |
|---|---|
| Embeddings span missing required `gen_ai.provider.name` | **Fixed** |
| `execute_tool` spans of kind `client` (convention: `internal`) | **Fixed** |
| Unknown span attributes (`app.*`, `rag.*`, `tool.*`) | **Declared** in `conformance/registry` (`app.common`) |
| Embedding step span kind `internal` (convention: `client`) | Open, small change |
| Root spans of kind `server` carrying `invoke_agent` | Kept: Omni-style dashboards key on server-side roots |
| Resource `deployment.environment` | Open: rename to `deployment.environment.name` with the dashboards |
| `gen_ai.main_agent` entity attribute `gen_ai.main_agent.id` missing | Open: set when adopting the entity |
| Metric attributes without a namespace (`model`, `agent`, `tenant`, `status`, …) | Open by design: renaming changes every label, dashboard and alert |
| App metrics (`rag.*`, `agent.*`, `chat.*`) not in any registry | Open: declare them if you want them checked |

Finding counts scale with sample volume, so compare classes of finding between runs, not totals.

## 8. Other changes to adopt

| Area | Change | Action |
|---|---|---|
| Semconv | `deployment.environment` → `deployment.environment.name` | Roll out with dashboard label changes |
| Semconv | `enduser.id` deprecation | Do not put user identifiers on spans |
| Spec | Entities in the resource data model; env-var context propagation; Prometheus compatibility work | Adopt entities with `gen_ai.main_agent`; use env-var propagation for subprocess agents |
| Spec | Profiles in public alpha | Evaluate only; not for critical production |
| Spec | Declarative configuration stable (`opentelemetry-configuration` 1.0.0) | Use for new services; Java agent support still experimental |
| Collector | `queue_batch` replaces older batching settings; keepalive defaults changed | Review before moving off 0.120.0; re-run `otelcol validate` |
| Instrumentation | GenAI instrumentation for Python in `opentelemetry-python-genai` | Check each library against conformance results |
| OBI | eBPF instrumentation 1.0 | Zero-code telemetry for gateways and vector databases you cannot modify |

## 9. Reference architectures

The diagrams were produced with the archify-aws and archify-azure skills. Cost and Well-Architected figures are indicative and advisory, inferred from the drawing and not from deployed configuration; each diagram has one High finding that has not been analysed.

### 9.1 AWS

![AI observability on AWS](../diagrams/ai-observability-aws.png)

Interactive version: [`ai-observability-aws.html`](https://github.com/akashtalole/ai-observability/blob/main/docs/diagrams/ai-observability-aws.html). Indicative cost about USD 15.50 per month (us-east-1) with 3 of 9 nodes priced.

### 9.2 Azure

![AI observability on Azure](../diagrams/ai-observability-azure.png)

Interactive version: [`ai-observability-azure.html`](https://github.com/akashtalole/ai-observability/blob/main/docs/diagrams/ai-observability-azure.html). Indicative cost about USD 45.18 per month (eastus) with 3 of 9 nodes priced.

## 10. Adoption plan

| Step | Do | Verify |
|---|---|---|
| 1. Pin and inventory | Record semconv core, GenAI conventions, Collector, SDK and Weaver versions | One page listing each pin |
| 2. Measure | Run `conformance/run.sh` or point live-check at a staging Collector fan-out | Baseline `live_check.json` per release |
| 3. Fix spans | Correct kinds and required attributes | Span `violation` findings reach zero |
| 4. Content capture | Set the variable your instrumentation reads; keep `NO_CONTENT` default and Collector redaction | Canary prompt absent or present as intended |
| 5. Dual-emit metrics | Emit standard `gen_ai.*` metrics beside your own for one release cycle | Series agree on rates and percentiles |
| 6. Migrate dashboards and alerts | Switch queries to standard metrics or recording-rule aliases | `scripts/verify_dashboards.py` passes |
| 7. Namespace attributes | Move `model`, `agent`, `tenant` to `app.*` or GenAI names, one metric family at a time | Cardinality unchanged; no empty panels |
| 8. Resource rename | `deployment.environment` → `deployment.environment.name` | Environment variable in dashboards still lists values |
| 9. Gate in CI | Weaver `registry check`; live-check for new violations | CI fails on a deliberately wrong attribute |
| 10. Re-check quarterly | Read release notes; `registry diff` pinned against latest | Dated entry in the pins page |

## 11. Risks and open items

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| GenAI names change again before stability | High | Dashboard and alert rework | Pin versions; use recording-rule aliases; quarterly diff |
| Content-capture variable mismatch leaks or drops content | Medium | Privacy or debugging gap | Canary test per environment; Collector redaction |
| Renaming metric attributes breaks panels | Medium | Empty dashboards, silent alerts | Dual-emit window; verify script; one family at a time |
| Library emits conventions incompletely | Medium | False confidence in conformance | Choose libraries from conformance results |
| Details taken from changelogs are stale | Medium | Wrong pin or setting | Re-verify items marked "verify" before pinning |

Open items: the embedding span kind, `gen_ai.main_agent.id`, the `deployment.environment` rename, declaring app metrics in a registry, and analysing the High finding on each cloud diagram.

## 12. Sources

* [semantic-conventions-genai v0.1.0](https://github.com/open-telemetry/semantic-conventions-genai/releases/tag/v0.1.0)
* [OpenTelemetry Weaver](https://github.com/open-telemetry/weaver)
* [semantic-conventions-conformance](https://github.com/open-telemetry/semantic-conventions-conformance)
* [opentelemetry-python-genai](https://github.com/open-telemetry/opentelemetry-python-genai)
* [Declarative configuration is stable](https://opentelemetry.io/blog/2026/stable-declarative-config/)
* [OBI v1.0.0](https://opentelemetry.io/blog/2026/obi-v1-release/)
* [Profiles public alpha](https://opentelemetry.io/blog/2026/profiles-alpha/)
