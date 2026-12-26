import pytest

from leader_voice_drafts.rules import Claim, check_draft
from tests.sample_drafts import GOOD

CORPUS = (
    "Lucia Dizon joined the company in 2009 and led its expansion from 4 branches to 62 branches across 9 provinces. "
    "The company opened its first export line to Guam in 2024 and now employs 1,200 people. "
    "Every morning at 4 a.m., our bakers light the ovens."
)


def has(problems, prefix):
    return any(p.startswith(prefix) for p in problems)


def test_good_draft_passes():
    assert check_draft(GOOD) == []
    assert check_draft(GOOD, corpus=CORPUS) == []


@pytest.mark.parametrize(
    "old,new",
    [
        ("Since then we", "Since then \u2014 we"),        # em dash
        ("Since then we", "Since then \u2013 we"),        # en dash
        ("Since then we", "Since then - we"),             # spaced hyphen as dash
        ("Since then we", "Since then--we"),              # double hyphen
        ("In 2009, I", "In 2009-2010, I"),                # numeric range
        ("Since then we", "Since then \u2212 we"),        # minus sign
    ],
)
def test_dashes_rejected(old, new):
    assert has(check_draft(GOOD.replace(old, new)), "dash")


def test_compound_hyphen_allowed():
    assert not has(check_draft(GOOD.replace("this family business", "this family-owned business")), "dash")


def test_emoji_rejected():
    assert has(check_draft(GOOD.replace("Iloilo trusts us,", "Iloilo trusts us \U0001F64F,")), "emoji")
    assert has(check_draft(GOOD.replace("Iloilo trusts us,", "Iloilo trusts us \u2764\ufe0f,")), "emoji")


def test_hashtag_limit():
    assert has(check_draft(GOOD + " #Bakery"), "hashtags")


@pytest.mark.parametrize("phrase", ["a game changer", "a game-changer", "Let's dive in.", "Let\u2019s dive in."])
def test_banned_phrases(phrase):
    assert has(check_draft(GOOD.replace("That discipline", phrase + " That discipline")), "banned phrase")


def test_number_words_rejected():
    p = check_draft(GOOD.replace("from 4 branches", "from four branches"))
    assert has(p, "numbers")


def test_opening_needs_moment_or_number():
    first = GOOD.split("\n\n", 1)[0]
    bad = GOOD.replace(first, "Family businesses are built on trust and hard work.")
    assert has(check_draft(bad), "opening")
    morning = GOOD.replace(first, "Yesterday I walked into our bakery before sunrise.")
    assert not has(check_draft(morning), "opening")


def test_must_end_with_question():
    bad = GOOD.replace("will never break?", "will never break.")
    assert has(check_draft(bad), "ending")
    no_tags = GOOD.rsplit("\n\n", 1)[0]
    assert not has(check_draft(no_tags), "ending")


def test_length_bounds():
    assert has(check_draft("In 2009 I started. Why?"), "length")
    assert has(check_draft(GOOD.replace("#FamilyBusiness", "word " * 80 + "#FamilyBusiness")), "length")


def test_numbers_must_come_from_sources():
    p = check_draft(GOOD.replace("62 branches", "75 branches"), corpus=CORPUS)
    assert any(x.startswith("facts: numbers") and "75" in x for x in p)


def test_number_words_in_sources_count_as_digits():
    draft = GOOD.replace("In 2009, I walked", "In 2009, 40 years ago, I walked")
    assert not has(check_draft(draft, corpus=CORPUS + " Forty years ago we started."), "facts")


def test_claims_must_cite_known_sources():
    ok = [Claim("joined in 2009", ["F3"])]
    assert check_draft(GOOD, claims=ok, valid_ids=["F3"]) == []
    assert has(check_draft(GOOD, claims=[], valid_ids=["F3"]), "facts")
    assert has(check_draft(GOOD, claims=[Claim("x", [])], valid_ids=["F3"]), "facts")
    assert has(check_draft(GOOD, claims=[Claim("x", ["F99"])], valid_ids=["F3"]), "facts")
