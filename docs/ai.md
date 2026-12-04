# MintLatch agent integration

## Direct Python use

From this directory, call mintlatch.check(coin_id, mint). The returned
dictionary is the verified case record. A review agent can use its verdict,
trace, facts, sources, reasonCode, and actions without any model service.

## MCP stdio

Run python3 mcp_server.py as a local stdio MCP server. It supports JSON-RPC
initialize (protocol 2024-11-05 and 2025-03-26), ping, tools/list, and
tools/call. The tools are:

- check_mint_mapping: required string arguments coin_id and mint.
- explain_case: required string argument case_id, for a verified offline
  case: jup-match, swapped-mint, or native-btc. Each returns the actual saved
  record, including capture time by source, trace, facts and source digests.

One JSON message per line goes in and one JSON response per request comes out.
Both tools attach an evidenceBrief containing ranked source IDs. The CLI also
exposes it with check --brief --json or audit --brief --json.
Notifications have no response. Standard output contains protocol JSON only.

## Optional local model

model_brief.rank_evidence(verified_case) returns up to three evidence IDs
for reviewer display. Without MINTLATCH_MODEL, it returns the first verified
IDs in their original order. To opt in, set MINTLATCH_MODEL to a model
installed in a local Ollama or llama.cpp server. Set MINTLATCH_MODEL_URL if
the OpenAI-compatible endpoint is not http://127.0.0.1:11434. Only HTTP
loopback endpoints are accepted; localhost is pinned to 127.0.0.1 and redirects are refused. A timeout, invalid response, duplicate ID,
or invented ID returns the deterministic order.

The model receives the verified claim, verdict, and evidence ID/label pairs.
Its response is accepted only as a list of IDs present in the verified case.
The core remains the source of the verdict, numeric facts, and evidence.
Model weights and runtime are optional and must stay outside this repository.

## Recorded validation

qa/ai-run.json records one real CPU inference using the official ggml-org
llama.cpp b12977 release and Qwen's Qwen2.5-0.5B-Instruct-GGUF at the
recorded revision. The runtime was bound to 127.0.0.1. The core returned
MISMATCH for the curated Jupiter claim, and the model selected only the
core's CG, REV, and SOL evidence IDs. The downloaded runtime and weights were
removed after the check.
