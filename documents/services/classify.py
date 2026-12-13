"""Upangaji wa kundi kiotomatiki kwa kutumia maneno muhimu ya kila kundi."""
import re

TITLE_WEIGHT = 5
MIN_SCORE = 2


def _count(term, text):
    # neno zima kwa maneno mafupi; mfuatano wa herufi kwa vifungu vya maneno
    pattern = r"(?<!\w)" + re.escape(term) + r"(?!\w)"
    return len(re.findall(pattern, text, flags=re.IGNORECASE | re.UNICODE))


def suggest_category(title, text, categories, sample_chars=60_000):
    """Hurudisha (kundi, alama) lenye alama kubwa zaidi, au (None, 0)."""
    sample = (text or "")[:sample_chars]
    best, best_score = None, 0
    for category in categories:
        score = 0
        for kw in category.keyword_list:
            score += TITLE_WEIGHT * _count(kw, title or "") + min(_count(kw, sample), 25)
        if score > best_score:
            best, best_score = category, score
    if best_score < MIN_SCORE:
        return None, 0
    return best, best_score
