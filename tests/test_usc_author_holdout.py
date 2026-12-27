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
        self.assertFalse(holdout.requested({"GITHUB_EVENT_NAME": "pull_request", "SADO_USC_WORKFLOW_INPUT": "true"}))
        self.assertFalse(holdout.requested({"GITHUB_EVENT_NAME": "push", "GITHUB_REF": "refs/heads/dot/usc-author-holdout-20261227",
                                            "SADO_USC_BRANCH_OPT_IN": "true", "SADO_USC_WORKFLOW_INPUT": "true"}))
        self.assertFalse(holdout.requested({"GITHUB_EVENT_NAME": "workflow_dispatch"}))
        self.assertTrue(holdout.requested({"GITHUB_EVENT_NAME": "workflow_dispatch", "SADO_USC_WORKFLOW_INPUT": "true"}))

    def test_missing_ffmpeg_stops_before_public_source_download(self):
        with patch.object(holdout.shutil, "which", return_value=None), patch.object(holdout, "get_bytes") as get:
            with self.assertRaisesRegex(holdout.MissingFFmpeg, "FFmpeg executable required"):
                holdout.load_samples()
            get.assert_not_called()

    def live_page(self, model="ovoz", region="", active=True):
        class Context:
            def __init__(self): self.blocked = {}
            def route(self, asset, handler): self.blocked[asset] = handler
            def unroute(self, asset, handler):
                assert self.blocked[asset] is handler
                del self.blocked[asset]
        class Page:
            def __init__(self): self.context = Context()
            def input_value(self, selector):
                return {"#audioLang": "uz", "#uzModel": model, "#region": region,
                        "#context": "", "#terms": ""}[selector]
            def is_checked(self, _selector): return False
            def inner_text(self, _selector):
                return f"Asl natija · {holdout.MODEL_KEYS[model]} · 1 ta bo‘lak" if active else ""
        return Page()

    def test_live_probe_requires_active_general_worker_before_inference(self):
        def fail(*args, **kwargs):
            self.fail("Inference started without a confirmed general worker")
        for page in (self.live_page(active=False), self.live_page(region="tashkent")):
            with self.assertRaisesRegex(RuntimeError, "confirmed active general model"):
                holdout.run_live_model(page, "ovoz", [None]*3, evaluator=fail)
            self.assertFalse(page.context.blocked)

    def test_live_probe_blocks_all_model_urls_and_never_navigates_or_reselects(self):
        # Mock provides no goto(), select_option() or cache APIs at all.
        seen = []
        for model in holdout.MODEL_KEYS:
            page = self.live_page(model=model)
            def eval_mock(p, selected, samples, **kwargs):
                self.assertEqual(set(p.context.blocked), set(holdout.MODEL_ASSET_URLS))
                self.assertTrue(kwargs["aggregate_only"])
                self.assertEqual(kwargs["timeout_ms"], 90000)
                self.assertEqual(len(samples), 3)
                seen.append(selected)
            holdout.run_live_model(page, model, [None]*3, evaluator=eval_mock)
            self.assertFalse(page.context.blocked)
        self.assertEqual(seen, ["ovoz", "large"])

    def test_live_probe_reports_unexpected_model_network_attempt(self):
        from unittest.mock import Mock
        page = self.live_page()
        route = Mock()
        def eval_attempt(p, *_a, **_k):
            p.context.blocked[holdout.MODEL_ASSET_URLS[0]](route)
        with self.assertRaisesRegex(RuntimeError, "network request was blocked"):
            holdout.run_live_model(page, "ovoz", [None]*3, evaluator=eval_attempt)
        route.abort.assert_called_once()
        self.assertFalse(page.context.blocked)

    def test_live_probe_failure_still_unroutes_models(self):
        page = self.live_page()
        with self.assertRaisesRegex(RuntimeError, "expected failure"):
            holdout.run_live_model(page, "ovoz", [None]*3,
               evaluator=lambda *_a, **_k: (_ for _ in ()).throw(RuntimeError("expected failure")))
        self.assertFalse(page.context.blocked)

if __name__ == "__main__":
    unittest.main()
