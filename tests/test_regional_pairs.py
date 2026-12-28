"""Synthetic paired-count tests; no audio, browser, dataset or model needed."""
import unittest

from regional_pairs import paired_edits


class PairedEditTests(unittest.TestCase):
    def test_equal_net_can_hide_gains_and_harm(self):
        self.assertEqual(
            paired_edits([(3, 5), (0, 4), (2, 3)], [(1, 5), (2, 4), (2, 3)]),
            dict(clips=3, improved=1, harmed=1, unchanged=1, net_edits=0),
        )

    def test_no_op(self):
        self.assertEqual(
            paired_edits([(0, 3), (7, 2)], [(0, 3), (7, 2)]),
            dict(clips=2, improved=0, harmed=0, unchanged=2, net_edits=0),
        )

    def test_net_is_candidate_minus_neutral(self):
        self.assertEqual(paired_edits([(4, 3)], [(1, 3)])["net_edits"], -3)
        self.assertEqual(paired_edits([(1, 3)], [(4, 3)])["net_edits"], 3)

    def test_rejects_missing_clip_or_empty_comparison(self):
        with self.assertRaises(ValueError):
            paired_edits([(1, 3)], [])
        with self.assertRaises(ValueError):
            paired_edits([], [])

    def test_rejects_mismatched_reference_even_if_totals_match(self):
        with self.assertRaises(ValueError):
            paired_edits([(1, 3), (1, 5)], [(1, 5), (1, 3)])

    def test_rejects_invalid_counts(self):
        for neutral, hinted in (
            ([(0, 0)], [(0, 0)]),
            ([(0, 3)], [(-1, 3)]),
            ([(-1, 3)], [(0, 3)]),
            ([(1.5, 3)], [(0, 3)]),
            ([(0, True)], [(0, 1)]),
            ([(True, 3)], [(0, 3)]),
        ):
            with self.subTest(neutral=neutral, hinted=hinted), self.assertRaises(ValueError):
                paired_edits(neutral, hinted)
