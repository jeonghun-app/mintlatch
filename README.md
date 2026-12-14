# MintLatch

MintLatch is a read-only reviewer for proposed Solana token-list identity mappings. Give it an exact CoinGecko coin ID and a proposed Solana mint address. It returns a source-linked `MATCH`, `MISMATCH`, or `INCONCLUSIVE` case, with a reason code, check trail, facts, and reviewer actions. It does not change a token list or sign transactions; no wallet is needed.

[Open the review console](https://main.df1xoo16ammtf.amplifyapp.com/) · [Watch the 76-second walkthrough](https://main.df1xoo16ammtf.amplifyapp.com/demo.mp4)
The static viewer displays captured cases. Run the CLI or MCP tool for current evidence.

Built on December 4, 2026 as a new project for the Long Tail AI Agents track.

## Quick start

Requirements: Python 3.9 or newer; no third-party Python packages. From the repository root:

```sh
python3 mintlatch.py check --coin-id jupiter-exchange-solana --mint JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN
python3 mintlatch.py check --coin-id jupiter-exchange-solana --mint 4k3Dyjzvzp8eMZWUXbBCjEvwSkkk59S5iCNLY3QrkX6R
python3 mintlatch.py check --coin-id bitcoin --mint 4k3Dyjzvzp8eMZWUXbBCjEvwSkkk59S5iCNLY3QrkX6R
```

These are the three captured case inputs. The first is a reference example: the Jupiter ID and its listed mint matched at capture. The second deliberately substitutes a Raydium mint for the Jupiter claim. The third deliberately pairs the native Bitcoin ID with a Solana mint to demonstrate a missing Solana mapping. They are review examples, not claims that either substituted token is fraudulent. In the saved evidence, the respective first output lines and exit codes were:

```text
MATCH · jupiter-exchange-solana · ADDRESS_AND_DECIMALS_AGREE   # exit 0
MISMATCH · jupiter-exchange-solana · DIFFERENT_MINT             # exit 1
INCONCLUSIVE · bitcoin · NO_SOLANA_MAPPING                      # exit 2
```

Each actual CLI report continues with a summary, source-labelled check trail, source URLs and capture times, and CoinGecko attribution. Add `--json` to `check` or `audit` for structured output. Exit code 0 means all checked mappings matched (or there were no changed mappings), 1 means at least one mismatch, and 2 means at least one inconclusive result or invalid input. When both mismatch and inconclusive reports occur, exit 1 takes precedence. A `MATCH` covers these identity checks only; it is not a token-list approval or security endorsement.

## Audit a token-list change in CI

```sh
python3 mintlatch.py audit --manifest examples/proposed.json --base examples/base.json --json > mintlatch-report.json
status=$?
cat mintlatch-report.json
exit "$status"
```

The bundled base manifest contains the Jupiter reference pair. The proposed manifest adds the two deliberately substituted pairs above, so this audit checks two changed mappings; the saved, fully available capture produces `MISMATCH` and `INCONCLUSIVE` and exits 1. The input is a JSON object with a `tokens` array. Each row must declare an integer chain ID. For Solana rows (`chainId: 101`), the code reads `address` or `mint` and `coinId` or `extensions.coingeckoId`. With `--base`, it checks only proposed `(coin ID, mint)` pairs absent from the base; it does not assess removals, display metadata, or changes to a manifest’s own decimals field. The precision check compares CoinGecko against the on-chain account. Duplicate pairs are checked once, and a run is limited to 25 changed mappings. Preserve the CLI exit code in CI and review the JSON report before merging.

Live calls can produce a different result from the capture. In particular, CoinGecko HTTP 429, an unavailable response, or a failed finalized Solana RPC observation can cause `INCONCLUSIVE` and exit 2. The program does not silently treat unavailable evidence as a match. A CoinGecko demo key is optional via `COINGECKO_DEMO_API_KEY`; it does not eliminate rate limits. See [`.env.example`](.env.example). No model or API key is required for the core logic.

## Inspect the saved evidence without network access

```sh
python3 tools/proof.py
# Verified 3 case decisions against recorded inputs; no network used.
python3 -m unittest discover -s tests -v
```

[`site/data/cases.json`](site/data/cases.json) contains the three case records captured at 2026-12-04T09:05:59Z. [`site/data/evidence.json`](site/data/evidence.json) stores the normalized fields used by the decision plus response and projection digests. `tools/proof.py` verifies projection hashes and replays the claim, verdict, reason, reviewer actions, trace, facts and source records with no API request. Projection hashes make accidental changes detectable. They are not signatures; the minimized bundle does not authenticate the provider or an editor who replaces both data and digests. The saved viewer is a snapshot, not a live check.

Four frames from the CLI walkthrough, rendered from real command output:

![Matched reference case](media/01-match.png)
![Deliberately substituted mint and mismatch](media/02-mismatch.png)
![Reverse-lookup evidence](media/03-reverse-evidence.png)
![Manifest audit view](media/04-audit.png)

## A review of three upstream registry rows

The [archived Solana token list](https://github.com/solana-labs/token-list/blob/70844e3f4fa1c0e359ebefcd73fb6cc142b33476/src/tokens/solana.tokenlist.json) is a real manifest, not a live pull request. We selected three chain-101 rows by symbol and exact CoinGecko ID before calling the providers. We checked those historical input mappings against CoinGecko and finalized Solana responses on December 14, 2026 (UTC):

| Registry row | Result at capture | Reason |
| --- | --- | --- |
| USDC / `usd-coin` | MATCH | The listed mint and decimals agreed with the finalized account. |
| RAY / `raydium` | MATCH | The listed mint and decimals agreed with the finalized account. |
| ORCA / `orca` | INCONCLUSIVE | CoinGecko returned HTTP 429. No Solana call was made for this row and no identity conclusion was drawn. |

From the repository root, run `python3 tools/registry_sample.py` to replay the recorded responses without a network connection. Add `--verify-source` to download the pinned registry, check its SHA-256, and verify that the three input pairs match the upstream rows. This optional check does not query live CoinGecko or Solana. To make a fresh identity check, use the normal `check` command with the pair in [the capture](examples/registry-review.json). Source: [Solana token list, Apache-2.0](https://github.com/solana-labs/token-list/tree/70844e3f4fa1c0e359ebefcd73fb6cc142b33476). [Data provided by CoinGecko](https://www.coingecko.com/en/api).

These three rows are a small worked example, not a survey of registry accuracy, an audit of a maintainer, or evidence of current token safety. The saved service responses are minimized to the fields used in the decision. Hashes are integrity checks, not provider signatures.

## Data sources and decision scope

### How CoinGecko API is used

MintLatch requests the exact [CoinGecko coin ID record](https://docs.coingecko.com/reference/coins-id) and reads its Solana platform contract address and listed decimals. If the proposed mint differs, it also calls the [Solana contract-address lookup](https://docs.coingecko.com/reference/coins-contract-address) to see whether the proposed mint has another explicit asset identity. It never equates a ticker symbol or a valid on-chain token with a claimed coin ID. A missing or conflicting reference yields `INCONCLUSIVE`; an exact address mismatch yields `MISMATCH`. [Data provided by CoinGecko](https://www.coingecko.com/en/api). API availability, coverage, and rate limits apply.

### How Solana is used

For a usable mapping, MintLatch calls `getAccountInfo` with `jsonParsed` encoding and `finalized` commitment, then checks for an initialized mint owned by either the SPL Token or Token-2022 program. It records the finalized slot, program, decimals, and available mint and freeze authorities. A matching address still needs a supported initialized mint and matching listed decimals before `MATCH`. See Solana's [getAccountInfo RPC reference](https://solana.com/docs/rpc/http/getaccountinfo), [commitment definitions](https://solana.com/docs/rpc#configuring-state-commitment), and [token account and mint documentation](https://solana.com/docs/tokens/basics/create-mint). A finalized account observation is a point-in-time check, not a broader assessment of token safety.

## MCP and optional local reasoning

Run `python3 mcp_server.py` as a local stdio MCP server. It exposes `check_mint_mapping` (`coin_id`, `mint`) for the same live check and `explain_case` (`case_id`: `jup-match`, `swapped-mint`, or `native-btc`) to return the bundled evidence. Both tools attach an `evidenceBrief` with source IDs; use `--brief --json` to get the same field in either CLI command. See [`docs/ai.md`](docs/ai.md) for protocol and integration details.

The optional `model_brief.rank_evidence` helper can ask a locally running OpenAI-compatible model to order at most three evidence IDs already in a verified case. Only HTTP loopback model endpoints are accepted. Its output cannot supply or change a verdict, facts, or sources; unavailable or invalid model output falls back to deterministic order. The core CLI and MCP check do not require a model. [`qa/ai-run.json`](qa/ai-run.json) records one actual constrained local CPU inference with llama.cpp and Qwen2.5-0.5B-Instruct-GGUF, where the model selected only existing evidence IDs for a `MISMATCH` case. Model runtime and weights are not bundled.

## Limitations

MintLatch checks an identity claim against the referenced public data and a finalized mint account. It does not determine whether a token is safe, authorized by a project, liquid, or suitable for listing. A wrapped or bridged token may have its own CoinGecko ID. Keep unresolved cases pending and inspect the linked source records before changing a manifest.
