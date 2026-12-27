"""Offline checks; synthetic PCM is used only for byte/identity validation."""
import json
import unittest
from hashlib import sha256
from unittest.mock import patch
import usc_author_holdout as holdout

class USCAuthorHoldoutTests(unittest.TestCase):
    def test_frozen_manifest_validation(self):
        rows = [{"parquet": holdout.PARQUET, "row": i, "split": "test", "source": "usc"} for i in holdout.PCM_HASHES]
        raw = b"\n".join(json.dumps(r).encode() for r in rows)
        with patch.object(holdout, "TEST_MANIFEST_SHA", sha256(raw).hexdigest()):
            self.assertEqual(set(holdout.get_test_rows(raw)), set(holdout.PCM_HASHES))
            with self.assertRaises(ValueError):
                holdout.get_test_rows(raw + b"\n")
    def test_reference_and_pcm_mismatch_fail_closed(self):
        pcm = b"\0" * (32000 * 3)
        author = {"text": "Oʻzbekcha", "duration": 3}
        viewer = {"row_idx": 27, "row": {"sentence": "O‘zbekcha"}}
        with patch.dict(holdout.PCM_HASHES, {27: sha256(pcm).hexdigest()}):
            wav, text, duration = holdout.verify_sample(27, author, viewer, pcm)
            self.assertEqual(wav[:4], b"RIFF")
            self.assertEqual(duration, 3)
            with self.assertRaisesRegex(ValueError, "hash"):
                holdout.verify_sample(27, author, viewer, b"\1" + pcm[1:])
            with self.assertRaisesRegex(ValueError, "Reference"):
                holdout.verify_sample(27, author, {"row_idx": 27, "row": {"sentence": "other"}}, pcm)
            with self.assertRaisesRegex(ValueError, "offset"):
                holdout.verify_sample(27, author, {"row_idx": 28, "row": viewer["row"]}, pcm)

if __name__ == "__main__":
    unittest.main()
