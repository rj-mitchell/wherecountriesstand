"""Reading a speech's opening: who spoke, in what language, and on whose behalf.

A verbatim record opens each speech with the speaker's attribution, for example
``Mr. Delattre (France) (spoke in French):``. Statements made on behalf of a group ("I have the honour to speak on
behalf of the Group of 77 and China") are the group's, not the speaker's country's alone (docs/DECISIONS.md, 7), so
the group is recorded with the speech and briefings attribute it to the group.
"""

from __future__ import annotations

import re

# "(spoke in French)"; records of the early 1990s write "(interpretation from French)"
LANGUAGE = re.compile(r"\((?:spoke in|interpretation from) ([A-Z][a-z]+)\)")
# The attribution ends at the first colon in the opening, before the speech itself begins.
_ATTRIBUTION_MAX = 250

# "on behalf of the X": X is a group when it names one (not "my delegation" or "the Government of X"). A group's
# name may run on in lower case ("the Nordic countries", "the States parties to the Treaty ...").
# The record sometimes leaves out the "on" ("I have the honour to speak behalf of the three Baltic States": S/PV.9660),
# and a number may come before the name ("the three Baltic States").
_BEHALF = re.compile(r"(?:\b[Oo]n\s+|(?<=\bspeak\s)|(?<=\bspeaking\s))behalf of\s+(?:the\s+)?"
                     r"(?:(?:two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|\d{1,3})\s+)?"
                     r"(?P<group>[A-Z][\w’'-]*(?:[\s\-](?:and|of|the|for|on|in|to|members|"
                     r"member|countries|parties|states|associated|group|friends|[A-Z0-9][\w’'-]*)){0,12})")
_GROUP_WORDS = re.compile(r"\b(Group|Groups|Union|Movement|countries|Countries|States|Community|Organization|"
                          r"Organisation|Council|Alliance|League|Forum|members|Members|Caucus|Friends|Coalition|"
                          r"Network|Nations|CARICOM|ASEAN|SICA|MERCOSUR|CELAC|BRICS|LDCs|SIDS|G-?77|"
                          r"Benelux|Nordic|Baltic|Visegrad|Pacific)\b")
_NOT_GROUP = re.compile(r"^(Government|Governments|people|peoples|Secretary|President|Prime|Minister|delegation|"
                        r"my|our|his|her|their|country|Republic|Kingdom|State of|Mr|Mrs|Ms|Ambassador|Chair|Chairperson|Chairman|"
                        r"Special|Under|Head|Office|Department|Mission|United Nations)\b")
# A group referred to by a bare word ("on behalf of the Group") was named earlier in the meeting, not here.
_BARE = {"Group", "Movement", "Organization", "Organisation", "States", "Union", "Forum", "Members", "Coalition",
         "Alliance", "Community", "Countries"}
UNNAMED_GROUP = "a group not named in this statement"
# The speaker is speaking for the group: "I have the honour to speak on behalf of ...", "We deliver this statement
# on behalf of ...", or a sentence that opens "On behalf of the X, ...". Not a mention of someone else's statement
# ("the statement he delivered on behalf of the Group").
_SPEAKING = re.compile(r"\b(?:speak|speaking|deliver|delivering|make|making|read|reading|address|addressing|"
                       r"take the floor|taking the floor|present|presenting|statement|honour|pleasure|privilege)\b",
                       re.I)
_FIRST_PERSON = re.compile(r"\b(?:I|we|We|me|my delegation|My delegation)\b")
_THIRD_PARTY = re.compile(r"\b(?:he|she|they|his|her|was|were|delivered by|made by|by the representative)\b", re.I)
# A statement the speaker aligns with is another's: "We align ourselves with the statement to be delivered on behalf
# of the European Union" follows "I have the honour to speak on behalf of the three Baltic States" (S/PV.9660,
# S/PV.9767, S/PV.9816, found by an outside review on 3 December 2026).
_ANOTHERS = re.compile(r"\b(?:align|associate|subscribe|support|endorse|concur)\w*\b[^.;]*\bstatements?\b|"
                       r"\bthe statements?\s+(?:(?:to be|that will be|just|already|that (?:was|has been))\s+)?"
                       r"(?:made|delivered|given|read(?: out)?|presented)\s*$", re.I)
_SENTENCES = re.compile(r"(?<=[.!?])\s+")
_OPENING = 700


# The typographic ligatures of some delegations' PDFs ("signiﬁcant", "Paciﬁc"), as their letters: with them, a word
# is not found by a search for it, and a quotation of it is not found word for word (found in the audit run of
# 2 December 2026: two quotations from the Marshall Islands' statement of 2024 were marked as not found).
LIGATURES = str.maketrans({"\ufb00": "ff", "\ufb01": "fi", "\ufb02": "fl", "\ufb03": "ffi", "\ufb04": "ffl",
                           "\ufb05": "st", "\ufb06": "st"})


def untie(text: str) -> str:
    """``text`` with its typographic ligatures written as their letters."""
    return text.translate(LIGATURES)


def normalise_text(text: str) -> str:
    """Paragraphs separated by one blank line, each on one line: the corpora keep the printed records' line wraps
    (and Windows line endings), which break sentences and names in two. Ligatures are written as their letters. The
    byte order mark some of the General Debate corpus's files start with (U+FEFF, which prints as nothing) is
    dropped: it is not part of what was said."""
    text = untie(text).replace("\ufeff", "").replace("\r\n", "\n").replace("\r", "\n")
    paras = []
    for para in re.split(r"\n[ \t]*\n", text):
        lines = [ln.strip() for ln in para.split("\n") if ln.strip()]
        if not lines:
            continue
        joined = lines[0]
        for ln in lines[1:]:
            # a word broken at the end of a line ("Secretary-" / "General") joins without a space
            joined += ln if joined.endswith("-") and not joined.endswith(" -") else " " + ln
        paras.append(joined)
    return "\n\n".join(paras)


def split_attribution(text: str) -> tuple[str | None, str]:
    """(attribution, speech) for a speech that opens with "Name (Country) (spoke in X): ...", else (None, text)."""
    head = text[:_ATTRIBUTION_MAX]
    i = head.find(":")
    if i <= 0 or len(head[:i].split()) > 25 or "\n" in head[:i].strip():
        return None, text
    return head[:i].strip(), text[i + 1:].strip()


def language(attribution: str | None) -> str | None:
    """The language spoken, when the record notes it ("spoke in French"); English is not noted as a translation."""
    m = LANGUAGE.search(attribution or "")
    if not m:
        return None
    name = _known_language(m.group(1))
    return None if name in (None, "English") else name


OFFICIAL_LANGUAGES = ("Arabic", "Chinese", "English", "French", "Russian", "Spanish")
OTHER_LANGUAGES = ("German", "Italian", "Japanese", "Portuguese", "Turkish", "Ukrainian", "Persian", "Hebrew",
                   "Indonesian", "Korean", "Dutch", "Swedish", "Greek", "Polish")


def _known_language(word: str) -> str | None:
    """The language a (possibly mis-recognised) word names: scanned records give "Prench" or "Snaniah"."""
    from difflib import get_close_matches

    if word in OFFICIAL_LANGUAGES or word in OTHER_LANGUAGES:
        return word
    found = get_close_matches(word, OFFICIAL_LANGUAGES, n=1, cutoff=0.6) or \
        get_close_matches(word, OTHER_LANGUAGES, n=1, cutoff=0.8)
    return found[0] if found else None


def _clean_group(g: str) -> str:
    g = re.sub(r"\s+", " ", g).strip(" .,'’")
    # trailing words that only start the next clause ("the League of Arab States on the ...")
    while (shorter := re.sub(r"\s+(?:and|of|the|for|on|in|to|I|We)$", "", g)) != g:
        g = shorter
    return g


# In the General Debate each statement is a country's own: "on behalf of" there is often a greeting ("On behalf of the
# African Union, the United Republic of Tanzania and in my own name, I congratulate you") or the speaker's own State
# or government ("the Council of Ministers of Bosnia and Herzegovina", "the State Union of Serbia and Montenegro").
_OWN_NAME = re.compile(r"\b(?:in my own name|on my own behalf|(?:my|our) (?:country|Government|delegation|people),? and|"
                       r"and (?:of |on behalf of )?(?:my|our) (?:country|Government|delegation|people))\b", re.I)
_OWN_STATE = re.compile(r"\b(?:State Union|Council of Ministers|Presidency|Chairman|Chairperson)\b", re.I)


def general_debate_behalf(speech: str) -> str | None:
    """``on_behalf_of`` for a General Debate statement: a greeting, or the speaker's own State or government, is no
    group statement."""
    group = on_behalf_of(speech)
    if group is None or _OWN_STATE.search(group):
        return None
    at = speech.find(group)
    sentence = next((s for s in _SENTENCES.split(speech[:_OPENING]) if group in s), speech[max(0, at - 200):at + 200])
    return None if _OWN_NAME.search(sentence) else group


def on_behalf_of(speech: str, chair: bool = False) -> str | None:
    """The group a statement is made on behalf of, read from its opening; None for a national statement.

    ``chair``: the speaker is presiding, so "on behalf of the Council" (a presidential statement, or remarks for the
    members) is the Security Council's.
    """
    for sentence in _SENTENCES.split(speech[:_OPENING]):
        after_last = 0
        for m in _BEHALF.finditer(sentence):
            before = sentence[:m.start()]
            clause, after_last = sentence[after_last:m.start()], m.end()
            opens = not before.strip()
            g = _clean_group(m.group("group"))
            if _ANOTHERS.search(clause):
                continue
            if re.fullmatch(r"(?:members of )?(?:the )?(?:Security )?Council(?: members)?", g, re.I):
                # the presiding chair speaking for the Council, in any words
                if chair and (opens or _FIRST_PERSON.search(before)):
                    return "Security Council"
                continue
            if not opens and not (_FIRST_PERSON.search(before) and _SPEAKING.search(before)):
                continue
            if not opens and _THIRD_PARTY.search(before) and not re.search(r"\b(?:I|me)\b", before):
                continue
            if _NOT_GROUP.match(g):
                continue
            if g in _BARE:
                return UNNAMED_GROUP
            if _GROUP_WORDS.search(g):
                return canonical_group(g)
    return None


# One name for each group, whatever the wording ("Arab Group", "Group of Arab States"), with names that run on cut
# back ("Nordic countries Denmark") and short ones completed ("Pacific"), found in the Security Council's records,
# 1992-2026. The first pattern that matches the whole name gives it. None: not a group of States after all (a
# government's own body, a UN official's principal).
_CANONICAL = [(re.compile(p, re.I), name) for p, name in (
    (r"(?:the )?(?:council of ministers|government|presidency) of [A-Z][\w ,'-]*", None),
    (r"administrator of .*|(?:under-)?secretary-general.*|high commissioner.*", None),
    (r"\w+ presidency of the council of the european union|european union and (?:the|its) (?:countries|states|"
     r"member states|associated countries)\b.*|european union", "European Union"),
    (r"(?:movement of )?non-aligned (?:movement|countries)", "Non-Aligned Movement"),
    (r"(?:(?:states )?members of )?(?:the )?organi[sz]ation of (?:the )?islamic (?:cooperation|conference)",
     "Organisation of Islamic Cooperation"),
    (r"(?:(?:states )?members of )?(?:the )?(?:group of arab states|arab group(?: in the united nations)?|arab states)",
     "Group of Arab States"),
    (r"(?:group of african states|african group)(?! in the security council)", "Group of African States"),
    (r"african (?:members|group)(?: of| in)?(?: the)?(?: security)?(?: council(?:'s)?)?", "African members of the Security Council"),
    (r"nordic countries(?: of)?(?: [A-Z]\w+)*", "Nordic countries"),
    (r"baltic (?:states|countries)(?: of [A-Z][\w ,-]*)?", "Baltic States"),
    (r"pacific(?: island(?:s)? forum)?(?: (?:member )?(?:states|countries|members))?(?: [A-Z][\w-]*)*(?: small island "
     r"developing states.*)?", "Pacific Islands Forum"),
    (r"(?:(?:states )?members of )?(?:the )?association of south-?east asian nations", "Association of Southeast Asian Nations"),
    (r"(?:commission of the african union|african union commission)(?: .*)?", "African Union Commission"),
)]


def canonical_group(name: str | None) -> str | None:
    """The one name used for a group statement's group (see _CANONICAL); other names are kept as written."""
    if not name:
        return name
    for pattern, canonical in _CANONICAL:
        if pattern.fullmatch(name.strip()):
            return canonical
    return name


def in_national_capacity(speech: str) -> bool:
    """Whether a presiding speaker says they now speak for their own country."""
    return bool(re.search(r"in (?:my|its) (?:national )?capacity as (?:the )?(?:representative|President) of|"
                          r"in my national capacity", speech[:1500], re.I))
