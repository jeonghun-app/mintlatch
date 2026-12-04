import json
import unittest
from unittest.mock import patch

import model_brief


CASE = {
    "claim": {"coinId": "x", "mint": "y"},
    "verdict": "mismatch",
    "facts": [{"id": "F1", "label": "Verified fact"}, {"id": "F2", "label": "Other fact"}],
    "sources": [{"id": "S1", "title": "Verified source"}],
}


class _Response:
    def __init__(self, ids):
        self.payload = json.dumps({"choices": [{"message": {
            "content": json.dumps({"evidenceIds": ids})
        }}]}).encode()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass

    def read(self, *_):
        return self.payload


class _Opener:
    def __init__(self, ids):
        self.ids = ids

    def open(self, request, timeout):
        self.request = request
        return _Response(self.ids)


class ModelBriefTests(unittest.TestCase):
    def test_off_by_default(self):
        with patch.dict("os.environ", {}, clear=True):
            self.assertEqual(model_brief.rank_evidence(CASE), {
                "evidenceIds": ["F1", "F2", "S1"], "modelUsed": False
            })

    def test_valid_local_ranking_only_changes_ids(self):
        opener = _Opener(["S1", "F1"])
        with patch.object(model_brief, "build_opener", return_value=opener):
            result = model_brief.rank_evidence(CASE, model="local", base_url="http://127.0.0.1:11434")
        self.assertEqual(result, {"evidenceIds": ["S1", "F1"], "modelUsed": True})
        self.assertEqual(CASE["verdict"], "mismatch")
        self.assertEqual(opener.request.full_url, "http://127.0.0.1:11434/v1/chat/completions")

    def test_out_of_set_and_duplicate_ids_fail_closed(self):
        for ids in ([], ["fabricated"], ["F1", "F1"], ["F1", "F2", "S1", "extra"]):
            with self.subTest(ids=ids), patch.object(model_brief, "build_opener", return_value=_Opener(ids)):
                result = model_brief.rank_evidence(CASE, model="local")
                self.assertFalse(result["modelUsed"])
                self.assertEqual(result["evidenceIds"], ["F1", "F2", "S1"])

    def test_localhost_is_pinned_and_redirects_are_rejected(self):
        self.assertEqual(model_brief._local_endpoint("http://localhost:8080"), "http://127.0.0.1:8080/v1/chat/completions")
        self.assertIsNone(model_brief.NoRedirect().redirect_request(None, None, 307, "", {}, "https://example.com"))

    def test_nonlocal_url_never_connects(self):
        with patch.object(model_brief, "build_opener") as opener:
            result = model_brief.rank_evidence(CASE, model="local", base_url="http://example.com:11434")
        opener.assert_not_called()
        self.assertFalse(result["modelUsed"])


if __name__ == "__main__":
    unittest.main()
