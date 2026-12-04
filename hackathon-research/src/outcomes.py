"""Award-string classification and event outcome status. Rules are deliberately simple and listed here so they can be audited.

Award tiers (project-level tier = max over its awards):
  3 placement : ranked or overall/main prize  (1st/2nd/3rd, first/second/third, grand, champion, overall, top N, bare 'Winner(s)')
  2 named     : any other prize that is not minor - sponsor prizes ('Best use of X'), track/category winners
  1 minor     : participation, honorable mention, credits/licences/domains/swag, surveys, blog posts, finalist/selected
  0 none      : no winner badge
'prize' outcome = tier >= 2 (primary); 'overall' = ranked/main prize that is NOT sponsor- or track-scoped (strict); 'any' = any badge (loosest; v1 definition).
Sponsor/track prizes and placements stay distinguishable: tier 2 + tier-3 prizes matched by TRACK_SCOPE are sponsor/track-scoped.
"""
import re
MINOR = re.compile(r"participat|honou?rable|credits?\b|licen[sc]e|\.xyz|domain|swag|survey|feedback|blog|raffle|interview ?cake|selected|finalist|consolation|recognition|shout|badge|certificate|goodie", re.I)
RANK = re.compile(r"\b(1st|2nd|3rd|4th|5th)\b|\b(first|second|third|fourth|fifth)[ -]?(place|prize|overall)\b|^(first|second|third)$|runner[- ]?up|\bchampion\b|\bgrand (prize|winner)", re.I)
OVERALL_STRONG = re.compile(r"(top|best|grand)[ -]*(\d+ )?overall|overall (winner|prize|hack)|grand prize|^top \d|^(challenge )?winners?$|challenge winners", re.I)
NAMED_HINT = re.compile(r"best (?:use|usage)|use of|bounty|award|\bbest\b|\bmost\b|track winner", re.I)
TRACK_SCOPE = re.compile(r"\btrack\b|bounty|regional|startup|nontechnical|\btechnical\b|runner-up of|slack agent|^[A-Za-z0-9.&' ]{2,25} - (1st|2nd|3rd|first|second|third)|(1st|2nd|3rd|first|second|third) (place|prize):", re.I)

def split_award(a):
    a = re.sub(r"^\s*Winner,\s*", "", a or "").strip()
    prize, _, event = a.partition(" \u2014 ")
    return prize.strip(), event.strip()

def classify_prize(prize):
    """tier: 3 ranked/overall, 2 named (sponsor/category), 1 minor"""
    p = prize.strip()
    if OVERALL_STRONG.search(p): return 3
    if re.search(r"best (?:use|usage)|use of", p, re.I) and not RANK.search(p): return 2
    if RANK.search(p) and not re.search(r"honou?rable", p, re.I): return 3
    if MINOR.search(p): return 1
    return 2

def is_overall(prize):
    """overall placement (not a sponsor/track-scoped placement)"""
    p = prize.strip()
    if classify_prize(p) != 3: return False
    if OVERALL_STRONG.search(p) and not re.search(r"\btrack\b|bounty", p, re.I): return True
    return not TRACK_SCOPE.search(p)

def sponsor_of(prize):
    m = re.search(r"(?:best|most [a-z]+)\s+(?:use|usage|integration|implementation)\s+of\s+(.+?)(?:['’]s\b|\s+(?:api|apis|platform|sdk|for|in)\b|$)", prize, re.I) \
        or re.search(r"(?:by|from|provided by|presented by)\s+([A-Z][\w.&' -]{2,30})$", prize)
    return m.group(1).strip(" -") if m else None

def project_outcome(item):
    """item: gallery item dict -> outcome fields"""
    awards = [split_award(a)[0] for a in (item.get("awards") or [])]
    if not item.get("winner_badge") and not awards:
        return dict(tier=0, tier_name="none", overall=False, awards=[], sponsor_prizes=[])
    tiers = [classify_prize(a) for a in awards] or [2]
    overall = any(is_overall(a) for a in awards)   # badge but unparsed award text -> treat as named (conservative flag below)
    t = max(tiers)
    sp = [s for s in (sponsor_of(a) for a, tt in zip(awards, tiers) if tt == 2) if s]
    return dict(tier=t, tier_name={1: "minor", 2: "named", 3: "placement"}[t], overall=overall, awards=awards, sponsor_prizes=sp,
                award_text_missing=not awards)

def event_status(n_listed, n_badges, n_prize, api_announced):
    if n_listed == 0: return "no_projects"
    if n_badges == 0: return "unknown_not_announced" if api_announced is False else "unknown_unmarked"
    if n_prize == 0: return "only_minor_marks"
    return "results_marked"
