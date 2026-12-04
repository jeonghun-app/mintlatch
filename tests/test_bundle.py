import copy, json, tempfile, unittest
from pathlib import Path
from mintlatch import pairs
from tools.proof import replay

ROOT = Path(__file__).resolve().parents[1]
J = 'JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN'

class BundleTests(unittest.TestCase):
    def test_chain_has_to_be_explicit_so_an_ambiguous_manifest_cannot_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / 'manifest.json'
            for chain, expected in [(None, None), ('101', None), (True, None), (101.0, None), (1, []), (101, [('jupiter-exchange-solana', J)])]:
                row = {'coinId': 'jupiter-exchange-solana', 'address': J}
                if chain is not None: row['chainId'] = chain
                target.write_text(json.dumps({'tokens': [row]}))
                if expected is None:
                    with self.assertRaises(ValueError): pairs(target)
                else:
                    self.assertEqual(pairs(target), expected)

    def test_capture_replay_and_drift(self):
        cases = json.loads((ROOT/'site/data/cases.json').read_text())['cases']
        ledger = json.loads((ROOT/'site/data/evidence.json').read_text())
        self.assertEqual(replay(cases, ledger), 3)
        mutated = copy.deepcopy(ledger)
        mutated['responses'][0]['projection']['id']='changed'
        with self.assertRaisesRegex(ValueError, 'digest'): replay(cases, mutated)
        cases[0]['verdict'] = 'MISMATCH'
        with self.assertRaisesRegex(ValueError, 'Replay mismatch'): replay(cases, ledger)
        with self.assertRaises(ValueError): replay([], ledger)
