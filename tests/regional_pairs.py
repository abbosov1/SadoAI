"""Privacy-preserving aggregate for two runs over the same ordered clips."""


def paired_edits(neutral, hinted):
    """Compare (word edits, reference words) pairs; negative net means fewer edits.

    The caller must supply scores in identical clip order. Reference-word
    counts are checked as a guard, not a substitute for that requirement.
    The result contains aggregate counts only, never the input scores.
    """
    if len(neutral) != len(hinted) or not neutral:
        raise ValueError("Paired runs must contain the same nonzero number of clips")
    result = dict(clips=len(neutral), improved=0, harmed=0, unchanged=0, net_edits=0)
    for (before, words), (after, hinted_words) in zip(neutral, hinted):
        if type(words) is not int or type(hinted_words) is not int or words <= 0 or words != hinted_words:
            raise ValueError("Paired reference-word counts must be equal and positive")
        if type(before) is not int or type(after) is not int or min(before, after) < 0:
            raise ValueError("Paired edit counts must be nonnegative integers")
        delta = after - before
        category = "improved" if delta < 0 else "harmed" if delta > 0 else "unchanged"
        result[category] += 1
        result["net_edits"] += delta
    return result
