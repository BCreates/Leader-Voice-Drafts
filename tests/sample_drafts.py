"""Hand written drafts used by the tests. GOOD passes every rule."""

GOOD = """In 2009, I walked into our bakery in Iloilo and started working beside the bakers who light the ovens every morning at 4 a.m.

That discipline is still the real secret of our pandesal. Since then we have grown from 4 branches to 62 branches across 9 provinces, and today 1,200 people make this family business work.

My father taught me a lesson I will keep. Growth means nothing if the bread is not fresh. We would rather open fewer branches than serve stale bread. That single rule has guided every decision about where we go next, from our export line to Guam to the newest branch on the corner of a busy street.

I am grateful to our bakers, our riders and our suki who line up every morning. We grow because Iloilo trusts us, and we work hard to keep that trust each day, one fresh batch at a time.

What is the rule your family business will never break?

#FamilyBusiness #Iloilo"""

GOOD_CLAIMS = [
    {"claim": "I joined in 2009", "sources": ["F3"]},
    {"claim": "Ovens lit every morning at 4 a.m.", "sources": ["Q1"]},
    {"claim": "4 branches to 62 branches across 9 provinces", "sources": ["F3"]},
    {"claim": "1,200 people", "sources": ["F4"]},
    {"claim": "Export line to Guam", "sources": ["F4"]},
    {"claim": "Fresh bread lesson from my father", "sources": ["Q3", "Q4"]},
    {"claim": "Grateful to bakers, riders and suki", "sources": ["Q2"]},
]
