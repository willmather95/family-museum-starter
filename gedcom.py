"""Read a GEDCOM file (5.5.1 or 7) into plain Python dictionaries.

read_tree(path) returns the people the page may show. A person counts as private unless the
file gives good evidence that they are dead or were born over 110 years ago, and the details
of a private person are never copied out of the file. Only the Python standard library is used.
"""
import datetime
import hashlib
import html
import itertools
import re
import unicodedata

AGE_LIMIT = 110


class TreeError(Exception):
    """A problem the person running the build can fix."""


# ---------------------------------------------------------------- text decoding

# ANSEL (ANSI Z39.47): marks come before the letter they sit on.
ANSEL_MARKS = {
    0xE0: 0x309, 0xE1: 0x300, 0xE2: 0x301, 0xE3: 0x302, 0xE4: 0x303, 0xE5: 0x304,
    0xE6: 0x306, 0xE7: 0x307, 0xE8: 0x308, 0xE9: 0x30C, 0xEA: 0x30A, 0xEB: 0xFE20,
    0xEC: 0xFE21, 0xED: 0x315, 0xEE: 0x30B, 0xEF: 0x310, 0xF0: 0x327, 0xF1: 0x328,
    0xF2: 0x323, 0xF3: 0x324, 0xF4: 0x325, 0xF5: 0x333, 0xF6: 0x332, 0xF7: 0x326,
    0xF8: 0x31C, 0xF9: 0x32E, 0xFA: 0xFE22, 0xFB: 0xFE23, 0xFE: 0x313,
}
ANSEL_LETTERS = {
    0xA1: "\u0141", 0xA2: "\u00d8", 0xA3: "\u0110", 0xA4: "\u00de", 0xA5: "\u00c6",
    0xA6: "\u0152", 0xA7: "\u02b9", 0xA8: "\u00b7", 0xA9: "\u266d", 0xAA: "\u00ae",
    0xAB: "\u00b1", 0xAC: "\u01a0", 0xAD: "\u01af", 0xAE: "\u02bc", 0xB0: "\u02bb",
    0xB1: "\u0142", 0xB2: "\u00f8", 0xB3: "\u0111", 0xB4: "\u00fe", 0xB5: "\u00e6",
    0xB6: "\u0153", 0xB7: "\u02ba", 0xB8: "\u0131", 0xB9: "\u00a3", 0xBA: "\u00f0",
    0xBC: "\u01a1", 0xBD: "\u01b0", 0xC0: "\u00b0", 0xC1: "\u2113", 0xC2: "\u2117",
    0xC3: "\u00a9", 0xC4: "\u266f", 0xC5: "\u00bf", 0xC6: "\u00a1", 0xCF: "\u00df",
}


def decode_ansel(raw):
    out, marks = [], []
    for byte in raw:
        if byte in ANSEL_MARKS:
            marks.append(chr(ANSEL_MARKS[byte]))
            continue
        out.append(chr(byte) if byte < 0x80 else ANSEL_LETTERS.get(byte, "\ufffd"))
        out.extend(marks)
        marks = []
    return unicodedata.normalize("NFC", "".join(out))


def decode(raw, warnings):
    """Turn the bytes of a GEDCOM file into text."""
    if raw[:2] == b"PK":
        raise TreeError("This is a zip or .gdz file. Unzip it first, then use the .ged file inside.")
    if raw[:3] == b"\xef\xbb\xbf":
        return raw[3:].decode("utf-8", "replace")
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return raw.decode("utf-16", "replace")
    if raw[:2] == b"0\x00":
        return raw.decode("utf-16-le", "replace")
    if raw[:2] == b"\x000":
        return raw.decode("utf-16-be", "replace")
    found = re.search(rb"[\r\n]\s*1\s+CHAR\s+([^\r\n]+)", raw[:20000])
    label = found.group(1).decode("latin-1").strip().upper() if found else "UTF-8"
    # Some programs write another label in the header and UTF-8 in the file.
    try:
        text = raw.decode("utf-8")
        if label not in ("UTF-8", "ASCII", "UNICODE") and not text.isascii():
            warnings.append("The file says %s but holds UTF-8. It was read as UTF-8." % label)
        return text
    except UnicodeDecodeError:
        pass
    if label == "ANSEL":
        return decode_ansel(raw)
    if label in ("IBMPC", "IBM DOS", "MSDOS"):
        return raw.decode("cp437", "replace")
    if label == "MACINTOSH":
        return raw.decode("mac_roman", "replace")
    if label not in ("ANSI", "WINDOWS", "WINDOWS-1252", "CP1252", "IBM WINDOWS"):
        warnings.append("Some letters are not valid UTF-8. The file was read as Windows text. "
                        "Check names with accents.")
    return raw.decode("cp1252", "replace")


# ---------------------------------------------------------------- lines to records

class Node:
    __slots__ = ("level", "xref", "tag", "value", "kids", "line")

    def __init__(self, level, xref, tag, value, line=0):
        self.level, self.xref, self.tag, self.value, self.kids, self.line = level, xref, tag, value, [], line

    def all(self, *tags):
        return [k for k in self.kids if k.tag in tags]

    def first(self, *tags):
        return next((k for k in self.kids if k.tag in tags), None)

    def text(self, *tags):
        kid = self.first(*tags)
        return kid.value.strip() if kid else ""

    def walk(self, *skip):
        """This line and every line under it, leaving out the tags in skip."""
        yield self
        for kid in self.kids:
            if kid.tag not in skip:
                yield from kid.walk(*skip)


LINE = re.compile(r"^\s*(\d{1,2})\s+(?:(@[^@\s][^@]*@)\s+)?([A-Z0-9_]+|[a-z0-9_]+)(?:[ \t](.*))?$")
POINTER = re.compile(r"\s*@([^@#\s][^@]*)@")
FREE_TEXT = ("NOTE", "SNOTE", "TEXT")
NAME_PARTS = ("NAME", "GIVN", "SURN", "NICK", "NPFX", "NSFX", "SPFX", "_MARNM", "_AKA")


def pointer(node):
    """The id a line points to, or "" when it holds plain text."""
    found = POINTER.match(node.value)
    return "@%s@" % found.group(1) if found and found.group(1) != "VOID" else ""


def parse_records(text, warnings):
    """Return (records, pointers in the lines that were dropped)."""
    records, stack, dropped, loose = [], [], [], set()
    skip = 99  # after a broken line, every line deeper than this belongs to it and goes too

    def drop(line, number):
        dropped.append(number)
        loose.update("@%s@" % found for found in re.findall(r"@([^@#\s][^@]*)@", line))
        # A privacy mark we cannot place covers the whole record.
        if stack and skip and re.search(r"RESN|_PRIV", line, re.I):
            stack[0].kids.append(Node(1, None, "RESN", "confidential"))

    for number, line in enumerate(re.split(r"\r\n|\n\r|\r|\n", text), 1):
        if not line.strip():
            continue
        match = LINE.match(line)
        level = int(match.group(1)) if match else -1
        if match and level > skip:
            drop(line, number)
            continue
        holder = stack[-2] if len(stack) > 1 and stack[-1].tag in ("CONT", "CONC") else stack[-1] if stack else None
        if not match and skip == 99 and holder and holder.tag in FREE_TEXT and not re.match(r"\s*\d{1,2}(\D|$)", line):
            holder.value += "\n" + line  # a note with a raw line break in it
            continue
        tag = match.group(3).upper() if match else ""
        joins = tag in ("CONT", "CONC")
        if not match or level > len(stack) or (joins and (not level or stack[level - 1].tag in NAME_PARTS)):
            start = re.match(r"\s*(\d{1,2})(?!\d)", line)
            skip = int(start.group(1)) if start else 1
            drop(line, number)
            continue
        skip = 99
        value = match.group(4) or ""
        del stack[level:]
        if joins:
            stack[level - 1].value += ("\n" if tag == "CONT" else "") + value
            # Keep the depth right when a CONT is followed by a deeper line.
            stack.append(Node(level, None, tag, ""))
            continue
        node = Node(level, match.group(2), tag, value, number)
        if level == 0:
            records.append(node)
        else:
            stack[level - 1].kids.append(node)
        stack.append(node)
    if dropped:
        warnings.append("Some lines did not follow the GEDCOM format, so they were left out: line %s%s."
                        % (", ".join(map(str, dropped[:20])), " and more" if len(dropped) > 20 else ""))
    for record in records:
        for node in record.walk():
            if not re.match(r"^@[^@#]+@$", node.value.strip()):
                node.value = node.value.replace("@@", "@")
    return records, loose


# ---------------------------------------------------------------- dates

MONTH_NAMES = ["January", "February", "March", "April", "May", "June", "July", "August",
               "September", "October", "November", "December"]
OTHER_CALENDARS = ("HEBREW", "FRENCH R", "FRENCH_R", "ROMAN", "UNKNOWN")
DAYS_IN = [31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]


def real_day(year, month, day):
    """False for 31 February, and for 29 February in a year that had none."""
    # Some countries kept the old calendar, with a leap day in years such as 1900, until 1923.
    if day == 29 and month == 2 and (year % 4 or (year > 1923 and year % 100 == 0 and year % 400)):
        return False
    return 1 <= month <= 12 and 1 <= day <= DAYS_IN[month - 1]


def _simple(part):
    """Read '12 MAR 1871', 'MAR 1871' or '1871'. Returns (text, year, month, day) or None."""
    part = part.strip().strip(".")
    before_christ = bool(re.search(r"\b(B\.?C\.?E?\.?)$", part, re.I))
    part = re.sub(r"\s*\b(B\.?C\.?E?\.?)$", "", part, flags=re.I)
    match = re.match(r"^(?:(?:(\d{1,2})\s+)?([A-Za-z]{3,9})\.?,?\s+)?(\d{3,4})(?:/(\d{2,4}))?$", part)
    if not match:
        return None
    day, month, year, dual = match.groups()
    if not int(year) or (dual and int(dual) != (int(year) + 1) % 10 ** len(dual)):
        return None
    month_number = None
    if month:
        month_number = next((i for i, name in enumerate(MONTH_NAMES, 1) if name.lower().startswith(month.lower())
                             or month.lower() == "sept"), None)
        if not month_number:
            return None
        if month.lower() == "sept":
            month_number = 9
    day = int(day) if day else None
    if day is not None and not real_day(int(year) + bool(dual), month_number, day):
        return None
    words = [str(day)] if day else []
    if month_number:
        words.append(MONTH_NAMES[month_number - 1])
    words.append(str(int(year)) + ("/" + dual if dual else ""))
    if before_christ:
        return " ".join(words) + " BC", -int(year), None, None
    return " ".join(words), int(year), month_number, day


def _digits(part):
    """Read '1871-03-12' or '12/03/1871'. Returns every day it could mean, because 12/03 can mean two."""
    match = re.match(r"^(?:(\d{1,2})([/.-])(\d{1,2})\2(\d{4})|(\d{4})-(\d{1,2})-(\d{1,2}))$", part)
    if not match:
        return []
    if match.group(5):
        days = [tuple(map(int, match.group(5, 6, 7)))]
    else:
        one, two, year = map(int, match.group(1, 3, 4))
        days = sorted({(year, one, two), (year, two, one)})
    return [day for day in days if day[0] and real_day(*day)]


def first_day(date):
    return date[1], date[2] or 1, date[3] or 1


def last_day(date):
    return last_year(date), date[2] or 12, date[3] or 31


def years_in(text):
    return [int(y) for y in re.findall(r"(?<!\d)([12]\d{3})(?!\d)", text)]


# Words beside a date that take away its upper limit, and words that offer a second answer.
NO_LIMIT = re.compile(r"\b(after|aft|since|past|post|later than)\W+(\w+\W+){0,2}\d|\b(or|and) (later|after)\b|\bonwards?\b|\bnot? (before|earlier)\b|\bat (least|the earliest)\b"
                      r"|\bfrom \d{4} on\b|\d\s*\+|>", re.I)
TWO_ANSWERS = re.compile(r"\b(or|maybe|perhaps|possibly|not)\b|\d\s*\?", re.I)


def last_year(date):
    """1915/16 is one day in two calendars. The later year counts."""
    return date[1] + ("/" in date[0])


def other_calendar(name, text):
    """The days a date in another calendar could mean, as far as its year tells."""
    if name.startswith("FRENCH"):
        return {"_lo": (1792, 9, 1), "_hi": (1806, 12, 31)}  # the only years it was in use
    year = re.search(r"(?<!\d)([345]\d{3})(?!\d)", text) if name == "HEBREW" else None
    single = year and not re.search(r"\b(BEF|AFT|FROM|TO|BET)", text, re.I)
    return {"_lo": (int(year[1]) - 3761, 1, 1), "_hi": (int(year[1]) - 3760, 12, 31)} if single else {"_unknown": True}


def parse_date(value, phrase=""):
    """Turn a GEDCOM date into {"text", "y", "m", "d"} plus private keys for the living rule.

    "y" is the year to sort by. "m" and "d" are set only for an exact day.
    "_last" is the latest year it could be. It is missing when the date has no upper limit
    ("after 1900") or could not be read. "_lo" and "_hi" are the first and last day it could be, or None
    for no limit. "_odd" is set when the date also names a year outside them.
    "_unknown" is set when nothing says how late it could be, and "_two" when the words beside it give a second answer.
    "_years" is every year written in it. "_words" is set when the text holds words someone typed.
    """
    raw = value.strip()
    if not raw and not phrase:
        return None
    years = years_in(raw + " " + phrase)
    calendar = re.match(r"^(?:[A-Za-z]{2,5}\s+)?(?:@#D([^@]+)@|(HEBREW|FRENCH_R)\b)", raw, re.I)
    if calendar and (calendar.group(1) or calendar.group(2)).strip().upper() in OTHER_CALENDARS:
        name = (calendar.group(1) or calendar.group(2)).strip().upper()
        return {**other_calendar(name, raw), "text": phrase or re.sub(r"@#D[^@]+@\s*", "", raw), "_words": True, "_years": years}
    julian = "JULIAN" in raw.upper()
    body = re.sub(r"@#D[^@]+@\s*", "", raw)
    body = re.sub(r"\b(GREGORIAN|JULIAN)\s+", "", body, flags=re.I)
    body = re.sub(r"\s+", " ", body).strip()
    out = None

    pair = re.match(r"^(BET|BTW|BETWEEN|FROM)\.?\s+(.+?)\s+(AND|TO|-)\s+(.+)$", body, re.I)
    single = re.match(r"^(ABT|ABOUT|CIRCA|CA|C|CAL|EST|BEF|BEFORE|AFT|AFTER|FROM|TO|INT)\b\.?\s*(.+)$",
                      body, re.I)
    digits = _digits(body)
    if pair:
        one, two = _simple(pair.group(2)), _simple(pair.group(4))
        if one and two and first_day(one) <= last_day(two):
            join = ("between %s and %s" if pair.group(1).upper()[0] == "B" else "from %s to %s")
            out = {"text": join % (one[0], two[0]), "y": one[1], "_last": max(last_year(one), last_year(two)),
                   "_lo": first_day(one), "_hi": last_day(two)}
    elif single:
        word = single.group(1).upper()
        one = _simple(re.sub(r"\s*\(.*$", "", single.group(2)) if word == "INT" else single.group(2))
        if one:
            year, start, late = one[1], first_day(one), last_year(one)
            said, last = "about", {"_last": late + 10, "_lo": (year - 10, 1, 1), "_hi": (late + 10, 12, 31)}
            if word in ("BEF", "BEFORE", "TO"):
                said = "before" if word != "TO" else "until"
                last = {"_last": late, "_lo": None, "_hi": start[:2] + (start[2] - 1,) if word != "TO" else last_day(one)}
            elif word in ("AFT", "AFTER", "FROM"):
                said, last = "after" if word != "FROM" else "from", {"_lo": start, "_hi": None}
            out = {"text": said + " " + one[0], "y": year, **last}
    elif digits:
        year = digits[0][0]
        out = {"text": body, "y": year, "_last": year, "_lo": digits[0], "_hi": digits[-1]}
    else:
        one = _simple(body)
        if one:
            out = {"text": one[0], "y": one[1], "_last": last_year(one), "_lo": first_day(one), "_hi": last_day(one)}
            if one[3] and not julian and "/" not in one[0]:
                out["m"], out["d"] = one[2], one[3]
    if out is None:
        words = (body.strip("()") or phrase).strip()
        if not words:
            return None
        out = {"text": words, "_words": True, "_years": years}
        if years:
            out["y"] = years[0]
        return out
    if "GREGORIAN" in raw.upper() and re.search(r"\b29 FEB \d\d00\b", raw.upper()) and out["y"] % 400:
        return {"text": body, "y": out["y"], "_words": True, "_years": years}
    if julian:  # the old calendar ran up to two weeks behind
        out["_lo"], out["_hi"] = out["_lo"] and (out["_lo"][0], 1, 1), out["_hi"] and (out["_hi"][0] + 1, 1, 31)
    out["_years"] = years
    beside = raw[raw.find("("):] * ("(" in raw) + " " + phrase
    if NO_LIMIT.search(beside):
        # "1900 (after 1900)": the words beside it win.
        out.pop("_last", None)
        out["_lo"], out["_hi"], out["_unknown"] = None, None, True
    out["_two"] = bool(years_in(beside) and TWO_ANSWERS.search(beside))
    if "_last" in out:
        # "1850 (a slip for 1950)": believe the later year.
        out["_last"] = max([out["_last"]] + years)
        # A birth date with another year beside it, or before Christ, may be a slip.
        first, last = (out["_lo"] or (0,))[0], (out["_hi"] or (9999,))[0]
        out["_odd"] = out["y"] < 1 or any(not first <= year <= last for year in years_in(beside))
    if phrase:
        out["text"] += " (" + phrase + ")"
        out["_words"] = True
    return out


def date_of(node):
    found = node.first("DATE")
    return parse_date(found.value, found.text("PHRASE")) if found else None


# ---------------------------------------------------------------- people and families

EVENTS = {
    "BIRT": "Born", "CHR": "Christened", "BAPM": "Baptized", "ADOP": "Adopted", "BARM": "Bar mitzvah",
    "BASM": "Bas mitzvah", "BLES": "Blessed", "FCOM": "First communion", "CONF": "Confirmed",
    "GRAD": "Graduated", "EDUC": "School", "OCCU": "Work", "RESI": "Lived", "CENS": "Census",
    "EMIG": "Left home country", "IMMI": "Arrived", "NATU": "Became a citizen", "NATI": "Nationality",
    "RETI": "Retired", "MILI": "Military service", "_MILT": "Military service", "ORDN": "Ordained",
    "RELI": "Religion", "TITL": "Title", "DSCR": "Description", "PROP": "Property", "EVEN": "Event",
    "FACT": "Fact", "WILL": "Wrote a will", "DEAT": "Died", "BURI": "Buried", "CREM": "Cremated",
    "PROB": "Estate settled",
}
DEATHS = ("DEAT", "BURI", "CREM")
# The whole text must say it. "Living Waters Cemetery" is a place, and "no living children" is about others.
ALIVE_ONLY = re.compile(r"\W*((he|she|they|is|are|was|were|still|currently|now|person|presumed|probably|n/?a|unknown|private)\W+)*"
                        r"(living|alive|not dead|not deceased|not died|not dead yet)(\W+(person|individual|private|now|today|\d+))*(\W+(as of|in|at)\b[\w\s,./]*\d)?\W*"
                        r"|\W*((he|she|they)\W+)?((is|are)\W+)?still\W+(living|alive)\b.*", re.I)
# The few mentions of living that do not mean this person. Keep this list short: anything not on it leaves a doubt.
NOT_ABOUT_THEM = re.compile(r"\bliving (waters?|word|hope|faith|christ|god|stones?)\b|\b(died|passed away) (in|at) (an )?assisted living\b|\bwhile living alone\b"
                            r"|\b(survived by|no) living (child(ren)?|sons?|daughters?|brothers?|sisters?|descendants?|relatives?|siblings?|heirs?)\b", re.I)
LIVES = re.compile(r"\b(living|alive|lives|resid(es|ing)|not yet|(not|never|hasn.t) (dead|deceased|died))\b", re.I)
ALIVE = re.compile(r"\b(living|alive|not dead|not deceased|not died)\b", re.I)
COUPLE_EVENTS = {"MARR": "Married", "DIV": "Divorced", "ANUL": "Marriage annulled"}
ENDINGS = ("DIV", "ANUL")
LINKS = ("FAMC", "FAMS", "HUSB", "WIFE", "CHIL")
# Lines about the file, not about the person.
FILE_LINES = ("CHAN", "CREA", "_CREA", "_UPD")
CODES = FILE_LINES + ("SOUR", "REFN", "RIN", "AFN", "UID", "_UID", "EXID", "_APID", "FILE", "WWW", "PHON", "DATE")
NOT_SHOWN_ON_PURPOSE = CODES + LINKS + ("NAME", "SEX", "NOTE", "SNOTE", "OBJE", "RESN", "ALIA", "ASSO", "SUBM", "NO", "SSN", "IDNO")
# A shared tree repeats what someone typed. It is not a record, so it does not prove a link.
SHARED_TREE = re.compile(r"\b(family trees?|member trees?|public trees?|shared trees?|onetree|gedcom)\b", re.I)
SOURCE_HELD_BACK = "Source kept private"


def clean_name(node):
    raw = re.sub(r"\s+", " ", node.value.replace("/", " / ")).strip()
    match = re.match(r"^([^/]*)/([^/]*)/?(.*)$", raw)
    if match:
        given, surname, after = (part.strip(" ") for part in match.groups())
    else:
        given, surname, after = raw, "", ""
    if not given and not surname:
        given, surname = node.text("GIVN"), node.text("SURN")
    full = " ".join(part for part in (given, surname, after) if part)
    return re.sub(r"\s+", " ", full).strip(), surname


def restricted(node):
    """True for RESN confidential, privacy or anything else that is not just "locked"."""
    for mark in node.all("RESN"):
        if set(re.split(r"[\s,]+", mark.value.strip().lower())) - {"", "locked", "none"}:
            return True
    return any(mark.value.strip().upper() not in ("N", "NO") for mark in node.all("_PRIV", "_PRIVATE", "PRIV"))


def address(node):
    """One line made from an ADDR structure."""
    found = node.first("ADDR")
    if not found:
        return ""
    lines = found.value.split("\n") if found.value.strip() else [found.text(t) for t in ("ADR1", "ADR2", "CITY", "STAE", "CTRY")]
    return ", ".join(line.strip() for line in lines if line.strip())


def pointers(node):
    return {pointer(line) for line in node.walk() if line.tag not in LINKS} - {""}


def says_alive(event, index):
    """True when a line of a death record, or of a shared note it points to, says that the person is living."""
    dates = [line.value for line in event.walk("SOUR", "NOTE", "SNOTE") if line.tag in ("DATE", "PHRASE")]
    texts = [index[pointer(line)].value if pointer(line) in index else line.value for line in event.walk("SOUR")]
    # The whole text, then each line, then each sentence. "Living as of Jan. 2024" is one sentence with a dot in it.
    parts = [part for text in texts for part in [text] + text.split("\n") + re.split(r"[.;\n]+", text)]
    return any(ALIVE.search(text) for text in dates) or any(ALIVE_ONLY.fullmatch(part) for part in parts)


def may_say_alive(event, index):
    """True when the words of a death record mention living in a way that is not clearly about someone else."""
    texts = [index[pointer(line)].value if pointer(line) in index else line.value for line in event.walk("SOUR")]
    return any(LIVES.search(NOT_ABOUT_THEM.sub(" ", text)) for text in texts)


class Tree:
    """Everything read from the file, with the restricted parts taken out of the records."""

    def __init__(self, records, loose, today, show_living, names):
        self.today, self.first_year = today, today.year - AGE_LIMIT
        self.index = {}
        for record in records:
            if record.xref in self.index:
                raise TreeError("Two records share an id. Look at lines %d and %d of the file. Give one of them a new id in your "
                                "tree program and export again." % (self.index[record.xref].line, record.line))
            if record.xref:
                self.index[record.xref] = record
        self.nodes = {x: r for x, r in self.index.items() if r.tag == "INDI"}
        # Ids such as I12 and P12 stay. Any other id might hold a name, so it becomes a number.
        spare = ("x%d" % n for n in itertools.count(1) if "@x%d@" % n not in self.nodes)
        self.ids = {x: x.strip("@") if re.match(r"^@[IP]\d{1,15}@$", x) else next(spare) for x in self.nodes}
        self.families = {x: r for x, r in self.index.items() if r.tag == "FAM"}
        self.broken = 0
        self.read_families()

        # Look for signs of life in the whole file first. Then take the restricted parts out.
        self.life = {x: self.signs_of_life(r) for x, r in list(self.nodes.items()) + list(self.families.items())}
        points = {id(r): pointers(r) for r in records}
        self.marked = {x for x, r in self.index.items() if restricted(r)}
        self.hidden_links, self.hidden_adoptions = set(), set()
        held_back = set(loose)
        for record in records:
            if restricted(record) or (record.tag == "INDI" and not record.xref):
                held_back |= points[id(record)]
            self.prune(record, record, held_back)

        self.links = {child: self.parent_links(child) for child in self.nodes}
        self.check_loops(names)
        self.may_live = self.find_living()
        self.living = set() if show_living else self.may_live
        self.private = self.living | (self.marked & set(self.nodes))
        for x in self.private:
            held_back |= points[id(self.nodes[x])]
        for x, record in self.families.items():
            if self.private & {person for person, _ in self.members[x]}:
                held_back |= points[id(record)]
        # A held back note can point to a source, and the other way round.
        todo = list(held_back)
        while todo:
            record = self.index.get(todo.pop())
            if record is not None and record.tag not in ("INDI", "FAM"):
                new = points[id(record)] - held_back
                held_back |= new
                todo.extend(new)
        self.held_back = held_back

    # ------------------------------------------------------------ links between people

    def read_families(self):
        """members[family] lists (person, tag): HUSB, WIFE or CHIL. Links named on one side count."""
        self.members = {x: [] for x in self.families}
        for x, record in self.families.items():
            for line in record.all("HUSB", "WIFE", "CHIL"):
                person = pointer(line)
                if person in self.nodes:
                    self.join(x, person, line.tag)
                elif person or line.value.strip() not in ("", "@VOID@"):
                    self.broken += 1
        for person, record in self.nodes.items():
            inside = [line for event in record.all("BIRT", "CHR", "BAPM", "ADOP") for line in event.all("FAMC")]
            for line in record.all("FAMS", "FAMC") + inside:
                family = pointer(line)
                if family in self.families:
                    self.join(family, person, "CHIL" if line.tag == "FAMC" else
                              "WIFE" if record.text("SEX").upper()[:1] == "F" else "HUSB")
                elif family:
                    self.broken += 1
        self.homes = {x: [] for x in self.nodes}
        for x, members in self.members.items():
            for person, tag in members:
                if tag == "CHIL":
                    self.homes[person].append(x)
        for person, homes in self.homes.items():
            order = [pointer(line) for line in self.nodes[person].all("FAMC")]
            homes.sort(key=lambda x: order.index(x) if x in order else len(order))
        self.kin = {x: set() for x in self.nodes}
        for x in self.nodes:
            around = [person for home in self.homes[x] for person, _ in self.members[home]]
            self.kin[x].update(around)
        for members in self.members.values():
            adults = [person for person, tag in members if tag != "CHIL"]
            everyone = [person for person, _ in members]
            for adult in adults:
                self.kin[adult].update(everyone)
                for other in everyone:
                    self.kin[other].add(adult)
        # Half brothers and sisters: other children of the same parent.
        young = {x: set() for x in self.nodes}
        for members in self.members.values():
            children = {person for person, tag in members if tag == "CHIL"}
            for person, tag in members:
                if tag != "CHIL":
                    young[person] |= children
        for children in young.values():
            for child in children:
                self.kin[child] |= children
        for x, near in self.kin.items():
            near.discard(x)

    def pid(self, x):
        return self.ids[x]

    def join(self, family, person, tag):
        members = self.members[family]
        if not any(p == person and (t == "CHIL") == (tag == "CHIL") for p, t in members):
            members.append((person, tag))

    def adults(self, family):
        return [(p, t) for p, t in self.members[family] if t != "CHIL"]

    def prune(self, node, record, held_back, link=None):
        """Take out every restricted structure, and remember the links and records it touched."""
        link = node if node.tag in LINKS else link
        for kid in list(node.kids):
            if not restricted(kid):
                self.prune(kid, record, held_back, link)
                continue
            node.kids.remove(kid)
            held_back |= pointers(kid)
            if kid.tag == "ADOP" and node is record and not kid.all("FAMC"):
                self.hidden_adoptions.add(record.xref)
            if kid.tag in ENDINGS + ("MARR",):
                self.hidden_links.add((record.xref, kid.tag))
            hide = [line for line in kid.walk() if line.tag in LINKS]
            if link is not None and kid.tag not in ("NOTE", "SNOTE", "SOUR"):
                hide.append(link)
            for line in hide:
                self.hidden_links.add((record.xref, pointer(line)))
                self.hidden_links.add((pointer(line), record.xref))

    def is_hidden(self, family, person):
        return family in self.marked or (family, person) in self.hidden_links

    def parent_links(self, child):
        """One entry for each parent on file: who, which family, what kind of link, and if it is in doubt."""
        node, found = self.nodes[child], []
        adoptions = [(pointer(line), line.text("ADOP").upper() or "BOTH")
                     for event in node.all("ADOP") for line in event.all("FAMC")]
        births = [pointer(line) for event in node.all("BIRT") for line in event.all("FAMC")]
        for order, home in enumerate(self.homes[child]):
            if self.is_hidden(home, child):
                continue
            above = next((k for k in node.all("FAMC") if pointer(k) == home), None)
            below = next((k for k in self.families[home].all("CHIL") if pointer(k) == child), None)
            sides = [line for line in (above, below) if line is not None]
            status = (above.text("STAT") if above else "").lower()
            main = any(line.text("_PRIMARY", "_PREF").upper().startswith("Y") for line in sides)
            for adult, role in self.adults(home):
                if self.is_hidden(home, adult):
                    continue
                own = [line.text("_FREL" if role == "HUSB" else "_MREL") for line in sides]
                own += ["adopted"] * any(x == home and who in ("BOTH", role) for x, who in adoptions)
                own = [kind_of(word) for word in own if word]
                shared = [kind_of(line.text("PEDI")) for line in sides if line.text("PEDI")]
                shared += [""] * (home in births)
                kind = max(own or shared or [""], key=KINDS.index)
                doubt = (status == "challenged" or "unsure" in own + shared or bool(own and not kind and any(shared)))
                if status == "disproven":
                    kind = "disproven"
                found.append({"adult": adult, "home": home, "kind": "" if kind == "unsure" else kind, "doubt": doubt,
                              "said": bool(own or shared), "order": (home not in births, bool(kind) or not (own or shared), not main, order)})
        found = [link for link in found if link["kind"] != "hidden"]

        # An adoption that does not say who adopted.
        if node.all("ADOP") and not adoptions and not any(link["kind"] == "adopted" for link in found):
            open_links = [link for link in found if not link["said"] and not link["kind"]]
            for link in open_links:
                if len({link["home"] for link in found}) == 1:
                    link["kind"] = "adopted"
                else:
                    link["doubt"] = True
        if child in self.hidden_adoptions:
            found = [link for link in found if link["said"] and not link["kind"]]

        # The main family is the birth family. Real parents from another family come before step parents.
        worst = {}
        for link in found:
            worst[link["home"]] = max(worst.get(link["home"], 0), KINDS.index(link["kind"]))
        found.sort(key=lambda link: (worst[link["home"]], link["order"]))
        seen, links = {}, []
        for link in found:
            known = seen.get(link["adult"])
            if known is None:
                seen[link["adult"]] = link
                links.append(link)
            elif known["kind"] and not link["kind"]:
                links[links.index(known)] = seen[link["adult"]] = link
        first = [link for link in links if link["home"] == links[0]["home"] and link["kind"] != "disproven"] if links else []
        real = [link for link in first if not link["kind"]]
        if len(real) < len(first) and len(real) < 2:
            real += [link for link in links if not link["kind"] and link not in real][:2 - len(real)]
            first = real if len(real) > 1 else first
        for link in links:
            link["main"] = link in first
        return sorted(links, key=lambda link: not link["main"])

    def check_loops(self, names):
        above = {x: [link["adult"] for link in links if link["main"]] for x, links in self.links.items()}
        state = {}
        for start in above:
            if start in state:
                continue
            stack, trail = [iter(above[start])], [start]
            state[start] = 1
            while stack:
                nxt = next(stack[-1], None)
                if nxt is None:
                    stack.pop()
                    state[trail.pop()] = 2
                elif state.get(nxt) == 1:
                    loop = [self.pid(x) + (" (%s)" % self.person_name(x)[0] if names else "") for x in trail[trail.index(nxt):] + [nxt]]
                    raise TreeError("The tree has a loop. Someone is listed as their own ancestor: " + ", child of ".join(loop)
                                    + ". Fix one of these links in your tree program and export again.")
                elif nxt not in state:
                    state[nxt] = 1
                    trail.append(nxt)
                    stack.append(iter(above[nxt]))

    # ------------------------------------------------------------ the living rule

    def signs_of_life(self, record):
        """Every date in the record, restricted and unlisted ones too. Used only to keep people private."""
        life = {"recent": False, "vague": False, "living": False, "latest": -9999, "earliest": 9999, "births": [], "baptisms": []}
        for event in record.kids:
            if event.tag in FILE_LINES:
                continue
            # The day someone found a record or took a picture says nothing about the person.
            for line in event.walk("SOUR", "OBJE", *FILE_LINES):
                if line.tag == "DATE" and event.tag not in ("SOUR", "OBJE"):
                    date = parse_date(line.value, line.text("PHRASE")) or {}
                    years = [date[key] for key in ("y", "_last") if key in date] + years_in(line.value + " " + line.text("PHRASE"))
                    life["recent"] |= any(y >= self.first_year for y in years)
                    life["vague"] |= bool(date) and "_last" not in date and not (event.tag in DEATHS and "_lo" in date)
                    if event.tag == "BIRT" and line in event.kids and date:
                        life["births"].append(date)
                    if event.tag in ("CHR", "BAPM") and line in event.kids and date:
                        life["baptisms"].append(date)
            for line in event.walk("SOUR", *FILE_LINES):
                if line.tag in ("DATE", "PHRASE") and event.tag != "SOUR":
                    years = years_in(line.value)
                    life["latest"] = max([life["latest"]] + years)
                    life["earliest"] = min([life["earliest"]] + years)
            for line in event.walk("NOTE", "SNOTE", "OBJE", *CODES):
                life["recent"] |= event.tag not in CODES + ("NOTE", "SNOTE", "OBJE") and any(self.first_year <= y <= self.today.year for y in years_in(line.value))
            words = (event.value, event.text("TYPE"), event.tag.strip("_"))
            life["living"] |= event.tag in DEATHS and says_alive(event, self.index)
            life["living"] |= any(re.match(r"(?i)\W*(living|alive|lvg|livg?)\W*$", word) for word in words) and event.value.strip().upper() not in ("N", "NO", "FALSE", "0")
            life["living"] |= event.tag == "DEAT" and event.value.strip().upper() in ("N", "NO") or event.tag == "NO" and event.value.strip().upper() == "DEAT"
        return life

    def birth_days(self, x):
        """(first, last) day each birth on file could be. None means no limit. Doubt makes the last day later."""
        out = []
        def tells(dates):
            return [date for date in dates if "y" in date or date["_years"] or "_lo" in date or "_unknown" in date]
        for date in tells(self.life[x]["births"]) or tells(self.life[x]["baptisms"]):
            if "_unknown" in date:
                out.append((None, None))
            elif "_lo" not in date or date.get("_odd"):
                years = date["_years"] + ([date["y"]] if "y" in date else [])
                out.append(((min(years), 1, 1), (max(years), 12, 31)))
            else:
                out.append((date["_lo"], date["_hi"]))
        return out

    def is_dead(self, x):
        """A death counts when it is marked yes, or when its date is certainly past and certainly not before the birth."""
        if self.life[x]["living"]:
            return False
        births, today, dead = self.birth_days(x), (self.today.year, self.today.month, self.today.day), False
        # With such words in the record, a date alone proves nothing. A plain yes still does.
        doubt = any(may_say_alive(event, self.index) for event in self.nodes[x].all(*DEATHS))
        for event in self.nodes[x].all(*DEATHS):
            said = event.value.strip().upper()
            if said in ("N", "NO"):
                continue
            if says_alive(event, self.index):
                return False
            date = date_of(event) or {}
            if "_lo" in date:
                first, last = date["_lo"], date["_hi"]
                if max([0] + date["_years"]) > today[0] or (first and first > today) or any(birth and last and last < birth for birth, _ in births):
                    return False  # it cannot be true, so a yes beside it does not count
                # A year before Christ is more likely a slip than a death, so it needs the yes.
                dead |= last is not None and not doubt and not date.get("_two") and 0 < last[0] and last <= today and all(birth is not None and (first or last) >= birth for _, birth in births)
            dead |= said in ("Y", "YES")
        return dead

    def find_living(self):
        """Everyone the file does not show to be dead or born over 110 years ago."""
        dead = {x for x in self.nodes if self.is_dead(x)}
        own_families = {x: [] for x in self.nodes}
        for family in self.families:
            for adult, _ in self.adults(family):
                own_families[adult].append(family)

        # 1. A birth with an upper limit over 110 years ago, and nothing that speaks against it.
        born, sound = {}, {}
        for x, node in self.nodes.items():
            limits = [date_of(e) or {} for e in node.all("BIRT") if e.first("DATE")]
            limits = limits or [date_of(e) or {} for e in node.all("CHR", "BAPM") if e.first("DATE")]
            if not limits or not all("_last" in date for date in limits + self.life[x]["births"]):
                continue
            year = born[x] = max(date["_last"] for date in limits + self.life[x]["births"])
            latest = max(self.life[r]["latest"] for r in [x] + own_families[x])
            near = max([date.get("y", -9999) for other in self.kin[x] for date in self.life[other]["births"]] or [-9999])
            if latest <= year + 100 and near <= year + 80 and not self.life[x]["living"]:
                sound[x] = year
        old = {x for x, year in sound.items() if year < self.first_year}

        # 2. A parent is older than a child born that long ago. This is the only thing worked out from
        # relatives, and only for a parent with no birth on file and nothing recent or unreadable near them.
        def recent(x):
            return any(self.life[r]["recent"] for r in [x] + own_families[x])
        fresh = {x for x in self.nodes if self.life[x]["living"] or (x not in old and recent(x))}
        todo = list(old)
        while todo:
            for link in self.links[todo.pop()]:
                x = link["adult"]
                if link["kind"] or link["doubt"] or not link["main"] or x in old or x in fresh or self.kin[x] & fresh:
                    continue
                near = [x] + own_families[x] + [k for k in self.kin[x] if k not in old and k not in dead]
                if self.life[x]["births"] or any(self.life[r]["vague"] for r in near):
                    continue
                old.add(x)
                todo.append(x)
        return set(self.nodes) - dead - old

    # ------------------------------------------------------------ what the page may show

    def notes(self, node):
        found = []
        for kid in node.all("NOTE", "SNOTE"):
            source, x = kid, pointer(kid)
            if x:
                source = self.index.get(x)
                if source is None or x in self.held_back or x in self.marked:
                    continue
            text = source.value
            if source.text("MIME").lower() == "text/html":
                text = html.unescape(re.sub(r"<[^>]*>", " ", text))
            if text.strip():
                found.append(text.strip())
        return found

    def sources(self, node):
        found = []
        for kid in node.all("SOUR"):
            x = pointer(kid)
            record = self.index.get(x) if x else None
            if kid.value.strip() == "@VOID@" or (x and (record is None or x in self.marked)):
                continue
            title = (record.text("TITL") or record.text("ABBR")) if record else kid.value.strip()
            tree = bool(SHARED_TREE.search(title))
            weak = kid.text("QUAY") == "0"
            if x in self.held_back:
                # The page number, the quote and the link can repeat what the private record says.
                found.append({"title": SOURCE_HELD_BACK, "_proof": not tree and not weak})
                continue
            quote, page = kid.first("DATA"), kid.text("PAGE")
            link = kid.text("WWW", "_LINK") or (record.text("WWW", "_LINK") if record else "")
            if not link:
                url = re.search(r"https?://\S+", page)
                link = url.group(0) if url else ""
            item = {
                "title": title or "Untitled source",
                "by": " ".join(part for part in ((record.text("AUTH"), record.text("PUBL")) if record else ()) if part),
                "page": page,
                "text": (quote.text("TEXT") if quote else "") or kid.text("TEXT"),
                "url": link if re.match(r"^https?://[^\s]+$", link, re.I) else "",
                "tree": tree,
                "_proof": not tree and not weak,
            }
            found.append({k: v for k, v in item.items() if v})
        return found

    def event(self, node, label):
        value = node.value.strip()
        if value.upper() in ("Y", "N"):
            value = ""
        kind = node.text("TYPE")
        if node.tag in ("EVEN", "FACT") and kind:
            label, kind = kind, ""
        out = {"tag": node.tag, "label": label, "date": date_of(node), "place": node.text("PLAC") or address(node),
               "text": ". ".join(part for part in (kind, value) if part),
               "notes": self.notes(node), "sources": self.sources(node)}
        return {k: v for k, v in out.items() if v}

    def person_name(self, x):
        """(name, surname, other names)"""
        lines = self.nodes[x].all("NAME")
        names = [n for n in map(clean_name, lines) if n[0]] or [("Name not known", "")]
        aka = []
        for other in [n[0] for n in names[1:]] + [n.text("NICK") for n in lines]:
            if other and other != names[0][0] and other not in aka and other not in names[0][0].split():
                aka.append(other)
        return names[0] + (aka,)

    def called(self, x, name, surname, aka):
        """Every way a text could name this person: married names and short forms too. Used only for checking."""
        node, found = self.nodes[x], [name] + aka
        given = name[:-len(surname)].strip() if surname and name.endswith(surname) else name
        married = [line.value for n in node.all("NAME") for line in n.all("_MARNM", "_MARN", "_MARRNAME")]
        found += [line.value for n in [node] + node.all("NAME") for line in n.all("_AKA", "ALIA", "_ALIA", "_RUFNAME") if not pointer(line)]
        found += [line.value for line in node.all("_MARNM", "_AKAN")]
        married += [self.person_name(other)[1] for home, members in self.members.items() if (x, "HUSB") in members or (x, "WIFE") in members
                    for other, tag in members if tag != "CHIL" and other != x]
        for last in [surname] + [m.replace("/", " ").strip() for m in married]:
            if not last or not given:
                continue
            if given.split()[0].lower() in last.lower().split():
                found.append(last)  # the whole name was typed in the married name
            else:
                found += [given + " " + last, given.split()[0] + " " + last, last + " " + given]
        return list(dict.fromkeys(re.sub(r"[\s/]+", " ", n).strip() for n in found if n.strip()))

    def person(self, x):
        node = self.nodes[x]
        name, surname, aka = self.person_name(x)
        # "names" and "surname" are for the build. They never reach the page for a private person.
        person = {"id": self.pid(x), "xref": x, "name": name, "surname": surname, "names": self.called(x, name, surname, aka) if x in self.private else [name] + aka,
                  "parents": [], "other_parents": [], "partners": []}
        if x in self.private:
            person["private"] = True
            return person
        dead, events = self.is_dead(x), []
        for kid in node.kids:
            if kid.tag not in EVENTS or kid.value.strip().upper() == "N":
                continue
            item = self.event(kid, EVENTS[kid.tag])
            marked = kid.tag in DEATHS and dead and (kid.tag == "DEAT" or kid.value.strip())
            if kid.tag in DEATHS and x in self.may_live:
                continue  # shown by --show-living, and nothing says that they died
            if marked or set(item) - {"tag", "label"}:
                events.append(item)
        sex = node.text("SEX").upper()[:1]
        person.update(sex=sex if sex in ("M", "F") else "", aka=aka, events=events,
                      notes=self.notes(node), sources=self.sources(node))
        return person

    def people(self, warnings):
        people, crowded, self.left_out = {}, 0, set()
        for x in self.nodes:
            person = self.person(x)
            if person["id"] in people:
                raise TreeError("Two people end up with the id %s. Give them different ids." % person["id"])
            people[person["id"]] = person
        for x in self.nodes:
            self.add_parents(x, people[self.pid(x)])
        for family, record in self.families.items():
            if family in self.marked:
                continue
            adults = [p for p, _ in self.adults(family) if not self.is_hidden(family, p)]
            events = [self.event(kid, COUPLE_EVENTS[kid.tag]) for kid in record.kids
                      if kid.tag in COUPLE_EVENTS and kid.value.strip().upper() != "N"]
            cited = self.sources(record) + [c for e in events if e["tag"] == "MARR" for c in e.get("sources", [])]
            if len(adults) == 1 == len(self.adults(family)) and adults[0] not in self.private:
                for event in events:
                    people[self.pid(adults[0])]["events"].append(dict(event, label=event["label"] + " (partner not named)"))
            crowded += len(adults) > 2 and bool(events)
            for one in adults:
                for two in adults:
                    if one != two:
                        self.add_partner(people[self.pid(one)], two, events if len(adults) == 2 else [], cited, family)
        for person in people.values():
            for partner in person["partners"]:
                if "events" in partner:
                    settle_marriage(partner)
        held = {x for x in self.held_back if x in self.index and self.index[x].tag == "SOUR"}
        if held:
            warnings.append("Shared sources held back: %d. Something private uses them too, so the page says \"%s\" in their place." % (len(held), SOURCE_HELD_BACK))
        if crowded:
            warnings.append("%d families have more than two adults, so their wedding details were left out." % crowded)
        return people

    def add_parents(self, x, person):
        node, links = self.nodes[x], self.links[x]

        def cited(*tags):
            return [(event, self.sources(event)) for event in node.all(*tags)]
        for link in links:
            adult, home = link["adult"], link["home"]
            if x in self.private or adult in self.private:
                # The page says "parent" here and cannot say what kind, so only birth and adoptive parents stay.
                if link["kind"] in ("", "adopted"):
                    person["parents"].append({"id": self.pid(adult)})
                elif link["kind"] != "disproven":
                    self.left_out.add(x)
                continue
            proof = list(self.sources(self.families[home]))
            for line in node.all("FAMC") + self.families[home].all("CHIL"):
                if pointer(line) in (home, x):
                    proof += self.sources(line)
            # A birth record proves the birth parents. An adoption record proves the adoptive ones.
            for event, sources in cited("BIRT", "CHR", "BAPM"):
                family = next((pointer(line) for line in event.all("FAMC")), "")
                if not link["kind"] and (family == home if family else link["main"]):
                    proof += sources
            for event, sources in cited("ADOP"):
                family = next((pointer(line) for line in event.all("FAMC")), "")
                adopted = {other["home"] for other in links if other["kind"] == "adopted"}
                if link["kind"] == "adopted" and (family == home if family else len(adopted) == 1):
                    proof += sources
            item = {"id": self.pid(adult), "proven": is_proof(proof) and not link["doubt"] and link["kind"] != "disproven"}
            if link["kind"]:
                item["kind"] = link["kind"]
            person["parents" if link["main"] else "other_parents"].append(item)

    def add_partner(self, person, other, events, cited, family):
        link = next((p for p in person["partners"] if p["id"] == self.pid(other)), None)
        if link is None:
            link = {"id": self.pid(other)}
            person["partners"].append(link)
        if person["xref"] in self.private or other in self.private:
            return
        link.setdefault("proven", False)
        link["events"] = link.get("events", []) + [e for e in events if e not in link.get("events", [])]
        link["proven"] |= is_proof(cited)
        # When the wedding or its end is restricted, say only "partner".
        link["quiet"] = link.get("quiet", False) or any((family, tag) in self.hidden_links for tag in COUPLE_EVENTS)


KINDS = ["", "unsure", "adopted", "foster", "step", "other", "sealing", "disproven", "hidden"]


def kind_of(word):
    word = word.strip().lower()
    for start, kind in (("adopt", "adopted"), ("foster", "foster"), ("step", "step"), ("seal", "sealing"),
                        ("dis", "disproven"), ("priv", "hidden"), ("unk", "unsure"), ("chal", "unsure")):
        if word.startswith(start):
            return kind
    return "" if word in ("birth", "natural", "biological") else "other"


def is_proof(citations):
    """True when at least one citation is something other than a shared tree or a stated guess."""
    return any(c.get("_proof") for c in citations)


def settle_marriage(link):
    """Set married and ended from the events. Only a wedding that is certainly later undoes a divorce."""
    dates = {tag: [e.get("date", {}) for e in link["events"] if e["tag"] == tag] for tag in COUPLE_EVENTS}
    endings = [date for tag in ENDINGS for date in dates[tag]]
    link["married"] = bool(link["events"]) and not link["quiet"]
    again = all(end.get("_hi") for end in endings) and any(
        wed.get("_lo") and all(wed["_lo"] > end["_hi"] for end in endings) for wed in dates["MARR"])
    link["ended"] = link["married"] and bool(endings) and not again
    del link["quiet"]


def read_tree(path, show_living=False, today=None, names=True):
    """Return {"people", "warnings", "version", "check"}. "check" lists people who may be private by mistake."""
    warnings = []
    try:
        with open(path, "rb") as handle:
            raw = handle.read()
    except FileNotFoundError:
        raise TreeError("There is no file at %s. Check the name and the folder." % path)
    except IsADirectoryError:
        raise TreeError("%s is a folder. Give the path to a .ged file." % path)
    except OSError as error:
        raise TreeError("Could not open %s: %s" % (path, error.strerror))
    if not raw.strip():
        raise TreeError("%s is empty." % path)
    text = decode(raw, warnings)
    if not re.match(r"^\ufeff?\s*0\s+HEAD\b", text):
        raise TreeError("%s is not a GEDCOM file. A GEDCOM file starts with the line 0 HEAD." % path)
    records, loose = parse_records(text.lstrip("\ufeff"), warnings)
    gedc = records[0].first("GEDC")
    tree = Tree(records, loose, today or datetime.date.today(), show_living, names)
    if not tree.nodes:
        raise TreeError("%s has no people in it. Export the tree again and choose all people." % path)
    people = tree.people(warnings)

    if tree.broken:
        warnings.append("%d links point to people or families that are not in the file. "
                        "They were left out." % tree.broken)
    unread = sorted({k.tag for r in tree.nodes.values() for k in r.kids if k.tag not in EVENTS and k.tag not in NOT_SHOWN_ON_PURPOSE
                     and (k.value.strip() or k.kids)})
    if unread:
        warnings.append("The page does not show facts of these kinds: %s." % ", ".join(unread))
    check, own = set(), {x: [] for x in tree.nodes}
    for family in tree.families:
        for adult, _ in tree.adults(family):
            own[adult].append(family)
    for x in tree.living - tree.marked:
        near = [d["y"] for k in tree.kin[x] for d in tree.life[k]["births"] if "y" in d]
        if min(tree.life[r]["earliest"] for r in [x] + own[x]) < tree.today.year - 90 or (
                not tree.life[x]["births"] and near and max(near) < tree.first_year) or (
                # A birth in the Hebrew or French calendar has no year of ours written in it.
                any(date.get("_lo") and date["_lo"][0] < tree.today.year - 90 for date in tree.life[x]["births"])) or (
                any(event.value.strip().upper() in ("Y", "YES") or (date_of(event) or {}).get("_hi") or not tree.life[x]["living"]
                    for event in tree.nodes[x].all(*DEATHS))):
            check.add(x)
    # Someone with no birth on file whose child is shown, or is on this list, may have died too.
    todo, open_to = list(check | (set(tree.nodes) - tree.private)), tree.living - tree.marked
    while todo:
        for link in tree.links[todo.pop()]:
            x = link["adult"]
            if x in open_to and x not in check and link["kind"] in ("", "adopted") and not tree.life[x]["births"]:
                check.add(x)
                todo.append(x)
    twins = [(tree.pid(x), tree.pid(pointer(line))) for x, r in tree.nodes.items() for line in r.all("ALIA")
             if x in tree.private and pointer(line) in tree.nodes and pointer(line) not in tree.private]
    return {"people": people, "warnings": warnings, "version": gedc.text("VERS") if gedc else "",
            "check": [tree.pid(x) for x in tree.nodes if x in check], "twins": twins, "left_out": [tree.pid(x) for x in tree.nodes if x in tree.left_out], "marked": {tree.pid(x) for x in tree.marked & set(tree.nodes)}}
