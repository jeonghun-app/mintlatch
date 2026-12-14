"""Reproduce a three-row review from the pinned, archived Solana token list."""
import argparse
import hashlib
import json
import sys
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.proof import replay

REV = "70844e3f4fa1c0e359ebefcd73fb6cc142b33476"
URL = f"https://raw.githubusercontent.com/solana-labs/token-list/{REV}/src/tokens/solana.tokenlist.json"
DIGEST = "93205218598ff7ff729555c96d4ed7e050641e686c3987817a1cf80b7c495454"
SELECTION = (("USDC", "usd-coin"), ("RAY", "raydium"), ("ORCA", "orca"))
PATH = ROOT / "examples" / "registry-review.json"


def source_rows():
    with urlopen(Request(URL, headers={"User-Agent": "MintLatch registry sample"}), timeout=20) as response:
        raw = response.read(8_000_001)
    if hashlib.sha256(raw).hexdigest() != DIGEST:
        raise ValueError("Pinned upstream file did not match its recorded SHA-256")
    tokens = json.loads(raw)["tokens"]
    rows = []
    for symbol, coin_id in SELECTION:
        matches = [row for row in tokens if row.get("chainId") == 101 and row.get("symbol") == symbol
                   and (row.get("extensions") or {}).get("coingeckoId") == coin_id]
        if len(matches) != 1:
            raise ValueError(f"Expected exactly one Solana row for {symbol}; found {len(matches)}")
        rows.append({"coinId": coin_id, "mint": matches[0]["address"]})
    return rows


def verify(bundle, check_source=False):
    if bundle["registry"] != {"url": URL, "sha256": DIGEST}:
        raise ValueError("Registry identity mismatch")
    cases = bundle["cases"]
    if [c["claim"]["coinId"] for c in cases] != [coin_id for _, coin_id in SELECTION]:
        raise ValueError("The three chosen registry IDs or their order changed")
    if check_source and [c["claim"] for c in cases] != source_rows():
        raise ValueError("Reviewed mints differ from the pinned upstream rows")
    return replay(cases, bundle["evidence"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-source", action="store_true",
                        help="Also download the pinned public registry and verify all three input pairs")
    args = parser.parse_args()
    data = json.loads(PATH.read_text())
    count = verify(data, args.verify_source)
    for case in data["cases"]:
        print(case["claim"]["coinId"], case["verdict"], case["reasonCode"])
    print(f"Replayed {count} recorded decisions." + (" Verified upstream registry rows." if args.verify_source else " No network used."))
