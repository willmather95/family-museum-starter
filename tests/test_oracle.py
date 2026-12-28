"""A second opinion on who may be shown.

Each random date is made together with the first and last day it could mean. The rule is then worked out here from
those days, without any help from gedcom.py, and compared with what gedcom.py decides.
"""
import datetime
import os
import random
import re
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import gedcom  # noqa: E402

Day = datetime.date
TODAY = Day(2026, 12, 27)
MONTHS = "JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split()
UNREADABLE = "unreadable"


def gedcom_day(day):
    return "%d %s %d" % (day.day, MONTHS[day.month - 1], day.year)


def make_date(roll):
    """(text, first day, last day). None means no limit."""
    day = Day(roll.choice([roll.randint(1999, 2000), roll.randint(1995, 2004), roll.randint(1995, 2060), roll.randint(1780, 2100)]), roll.randint(1, 12), roll.randint(1, 28))
    later, year = day + datetime.timedelta(roll.randint(0, 4000)), day.year
    if day.day < 13:
        both = sorted([day, Day(year, day.day, day.month)])
    else:
        both = [day, day]
    one = datetime.timedelta(1)
    return roll.choice([
        (gedcom_day(day), day, day),
        (str(year), Day(year, 1, 1), Day(year, 12, 31)),
        ("ABT %d" % year, Day(year - 10, 1, 1), Day(year + 10, 12, 31)),
        ("BEF " + gedcom_day(day), None, day - one),
        ("AFT " + gedcom_day(day), day + one, None),
        ("BET %s AND %s" % (gedcom_day(day), gedcom_day(later)), day, later),
        ("BET %s AND %s" % (gedcom_day(later + one), gedcom_day(day)), UNREADABLE, None),
        ("%02d/%02d/%d" % (day.day, day.month, year), both[0], both[1]),
        (day.isoformat(), day, day),
        (roll.choice(["31 FEB %d", "%d-13-01", "%d BC", "(born %d)", "%d or so"]) % year, UNREADABLE, None),
        (roll.choice(["0000", "(unknown)", "%d/%d" % (year, year + 7)]), UNREADABLE, None)])


class SecondOpinion(unittest.TestCase):
    def test_p0_four_thousand_random_births_and_deaths(self):
        roll, lines, people = random.Random(7), ["0 HEAD", "1 GEDC", "2 VERS 5.5.1"], {}
        for number in range(1, 4001):
            birth, first, last = make_date(roll)
            death, low, high = make_date(roll)
            if first == UNREADABLE:  # the first year in it still speaks against an earlier death
                years = [int(year) for year in re.findall(r"(?<!\d)[12]\d{3}(?!\d)", birth)]
                limit = Day(max(years), 12, 31) if years else Day.min  # Day.min: the birth says nothing
                old = "BC" in birth and limit.year < TODAY.year - 110
            else:
                limit, old = last or Day.max, last is not None and last.year < TODAY.year - 110
            dead = low != UNREADABLE and high is not None and high <= TODAY and (low or high) >= limit
            # Nothing may say that the person lived past a hundred.
            told = [int(year) for year in re.findall(r"(?<!\d)[12]\d{3}(?!\d)", death)]
            old = old and not (told and max(told) > (limit.year if first == UNREADABLE or last is None else last.year) + 100)
            people["I%d" % number] = (birth, death, dead or old)
            lines += ["0 @I%d@ INDI" % number, "1 NAME P /Q/", "1 BIRT", "2 DATE " + birth, "1 DEAT", "2 DATE " + death]
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "t.ged")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("\n".join(lines + ["0 TRLR", ""]))
            found = gedcom.read_tree(path, today=TODAY)["people"]
        shown = {x for x, person in found.items() if not person.get("private")}
        self.assertEqual([people[x][:2] for x in sorted(shown) if not people[x][2]], [], "shown, and should be private")
        self.assertEqual([people[x][:2] for x in sorted(set(people) - shown) if people[x][2]], [], "private, and should be shown")
        self.assertGreater(len(shown), 500, "the test would mean little if nobody was shown")


if __name__ == "__main__":
    unittest.main()
