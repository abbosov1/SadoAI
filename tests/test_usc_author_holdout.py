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

    def test_optional_diagnostic_never_runs_regular_push_or_pr(self):
        self.assertFalse(holdout.requested({}))
        self.assertFalse(holdout.requested({"GITHUB_EVENT_NAME": "push", "GITHUB_REF": "refs/heads/main",
                                            "SADO_USC_BRANCH_OPT_IN": "true"}))
        self.assertFalse(holdout.requested({"GITHUB_EVENT_NAME": "pull_request", "GITHUB_REF": holdout.ONE_TIME_BRANCH,
                                            "SADO_USC_BRANCH_OPT_IN": "true"}))
        self.assertFalse(holdout.requested({"GITHUB_EVENT_NAME": "push", "GITHUB_REF": holdout.ONE_TIME_BRANCH}))
        self.assertTrue(holdout.requested({"GITHUB_EVENT_NAME": "push", "GITHUB_REF": holdout.ONE_TIME_BRANCH,
                                           "SADO_USC_BRANCH_OPT_IN": "true"}))
        self.assertFalse(holdout.requested({"GITHUB_EVENT_NAME": "workflow_dispatch"}))
        self.assertTrue(holdout.requested({"GITHUB_EVENT_NAME": "workflow_dispatch", "SADO_USC_WORKFLOW_INPUT": "true"}))

    def test_cached_probe_missing_cache_stops_before_source_and_inference(self):
        class MissingPage:
            def evaluate(self, _js, _args): return False
        def fail(*args, **kwargs):
            self.fail("Work started with missing cache")
        with self.assertRaisesRegex(RuntimeError, "cache incomplete"):
            holdout.run_cached_pair(MissingPage(), "http://127.0.0.1", loader=fail, evaluator=fail)

    def test_cached_probe_blocks_all_model_urls_and_cleans_routes(self):
        class Context:
            def __init__(self): self.blocked = {}
            def route(self, asset, handler): self.blocked[asset] = handler
            def unroute(self, asset, handler):
                assert self.blocked[asset] is handler
                del self.blocked[asset]
        class Page:
            def __init__(self): self.context = Context()
            def evaluate(self, _js, args):
                assert args["name"] == holdout.CACHE_NAME
                assert set(args["urls"]) == set(holdout.MODEL_CACHE_URLS)
                return True
        page = Page()
        seen = []
        def eval_mock(p, url, model, samples, **kwargs):
            self.assertEqual(set(p.context.blocked), set(holdout.MODEL_CACHE_URLS))
            self.assertTrue(kwargs["aggregate_only"])
            self.assertEqual(kwargs["timeout_ms"], 90000)
            seen.append(model)
        holdout.run_cached_pair(page, "http://127.0.0.1", loader=lambda: [None]*3, evaluator=eval_mock)
        self.assertEqual(seen, ["ovoz", "large"])
        self.assertFalse(page.context.blocked)

    def test_cached_probe_failure_still_unroutes_models(self):
        from types import SimpleNamespace
        from unittest.mock import Mock
        ctx = SimpleNamespace(route=Mock(), unroute=Mock())
        page = SimpleNamespace(context=ctx, evaluate=lambda *_: True)
        with self.assertRaisesRegex(RuntimeError, "expected failure"):
            holdout.run_cached_pair(page, "http://127.0.0.1", loader=lambda: [None]*3,
                evaluator=lambda *_a, **_k: (_ for _ in ()).throw(RuntimeError("expected failure")))
        self.assertEqual(ctx.route.call_count, len(holdout.MODEL_CACHE_URLS))
        self.assertEqual(ctx.unroute.call_count, len(holdout.MODEL_CACHE_URLS))

if __name__ == "__main__":
    unittest.main()
