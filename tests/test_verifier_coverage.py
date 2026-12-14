"""The offline coverage scan flags the case that motivated it and leaves a faithful sentence alone."""

from scripts.verifier_coverage import check

SOURCE = ("Primary KRAS mutations generally lead to a self-limiting hyperplastic or borderline lesion, but if they occur after "
          "a previous APC mutation it often progresses to cancer.")


def test_dropped_rank_word_is_flagged():
    answer = "KRAS mutation gives a self-limiting hyperplastic or borderline lesion if it occurs after a previous APC mutation. [6]"
    assert check(answer, {6: SOURCE})[0] == ["rank"]


def test_faithful_sentence_is_not_flagged():
    assert check(f"{SOURCE[:-1]} [6].", {6: SOURCE}) is None
