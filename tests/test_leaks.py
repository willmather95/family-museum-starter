"""Fill every private place in a tree with a marker word, then look for the markers in the finished page.

MARKL: private because the person is, or may be, alive. MARKR: private because the file says so.
OPEN: may be shown. The open ones prove that the test is not passing on an empty page.
"""
import random
import re
import unittest

from test_privacy import Case, fam, indi


class Leaks(Case):
    def look(self, lines, want_open=()):
        """Build the page every way there is and return how many open markers were shown."""
        for args in (("--names-out-living",), (), ("--show-living",)):
            page = self.page(lines, args=args)
            self.assertEqual(re.findall(r"MARKR\w*", page), [], "\n".join(lines))
            if "--show-living" in args:
                continue
            self.assertEqual(re.findall(r"MARK\w*", page), [], "\n".join(lines))
            self.assertNotIn("MARK", self.said)
            hidden = {i for i, p in self.people.items() if p.get("private")}
            for person in self.people.values():
                if person["id"] in hidden:
                    self.assertLessEqual(set(person), {"id", "name", "private", "parents", "partners"})
                for link in person.get("parents", []) + person.get("other_parents", []) + person.get("partners", []):
                    if person["id"] in hidden or link["id"] in hidden:
                        self.assertEqual(set(link), {"id"})
            for word in want_open if not args else ():
                self.assertIn(word, page)
            shown = len(set(re.findall(r"OPEN\w+", page)))
        return shown

    def test_one_nasty_tree(self):
        """Every finding from the reviews, and some of them at once, in one file."""
        lines = [
            "0 @N1@ NOTE MARKL01", "0 @N2@ SNOTE MARKL02", "1 SOUR @S2@", "0 @N3@ NOTE MARKR03", "1 RESN privacy", "0 @N4@ NOTE MARKR04", "0 @N5@ NOTE OPEN1",
            "0 @N6@ NOTE MARKL05", "0 @N7@ NOTE MARKR06", "0 @N8@ NOTE MARKL07", "0 @N9@ NOTE MARKR08", "1 SOUR @S7@", "0 @S7@ SOUR", "1 TITL MARKR09",
            "0 @S1@ SOUR", "1 TITL MARKL08", "1 AUTH MARKL09", "1 PUBL MARKL10", "1 WWW https://example.com/MARKL11", "1 NOTE @N6@", "0 @S2@ SOUR", "1 TITL MARKL12",
            "0 @S3@ SOUR", "1 RESN confidential", "1 TITL MARKR13", "1 NOTE @N7@", "0 @S4@ SOUR", "1 TITL OPEN2", "2 RESN none", "1 AUTH MARKR14", "2 RESN locked, privacy",
            "0 @S5@ SOUR", "1 TITL MARKL15", "0 @S6@ SOUR", "1 ABBR MARKR16",
            # 1: alive, with everything on file
            *indi(1, "Kim /Lee/", "2 NICK MARKL20", "1 NAME MARKL21 /MARKL22/", "2 TYPE birth", "1 SEX F", "1 BIRT", "2 DATE 3 MAR 1999", "2 PLAC MARKL23", "2 SOUR @S1@", "3 PAGE MARKL24",
                  "1 OCCU MARKL25", "2 NOTE @N1@", "1 NOTE MARKL26", "2 CONT MARKL27", "1 SNOTE @N2@", "1 ADOP", "2 NOTE MARKL28", "1 EVEN MARKL29", "2 TYPE MARKL30", "1 _XYZ MARKL31",
                  "1 RESI", "2 ADDR MARKL32", "3 CITY MARKL33", "2 EMAIL MARKL34", "1 SSN MARKL35", "1 DEAT", "2 DATE", "3 PHRASE MARKL36 Living", "2 PLAC MARKL37 living"),
            # 2: died, with private parts
            *indi(2, "Al /Lee/", "2 NICK OPEN3", "1 NAME MARKR40 /MARKR41/", "2 NICK MARKR42", "2 RESN confidential", "1 DEAT Y", "2 CAUS MARKL_NEVER_SHOWN", "1 BIRT", "2 DATE 1850", "2 NOTE MARKR43", "3 RESN privacy",
                  "1 NOTE @N1@", "1 NOTE @N3@", "1 NOTE @N4@", "1 NOTE @N5@", "1 NOTE @N6@", "1 NOTE @N7@", "1 SNOTE @N2@", "1 NOTE @N8@", "1 NOTE @N9@", "1 SOUR @S7@", "1 NOTE OPEN4", "1 NOTE MARKR44", "2 RESN privacy",
                  "1 SOUR @S1@", "2 PAGE MARKL97", "1 SOUR @S2@", "1 SOUR @S3@", "2 PAGE MARKR45", "2 DATA", "3 TEXT MARKR46", "1 SOUR @S4@", "2 PAGE MARKR47", "3 RESN privacy", "1 SOUR @S5@", "1 SOUR @S6@",
                  "1 SOUR Book", "2 PAGE OPEN5", "1 OCCU OPEN6", "2 PLAC MARKR48", "3 RESN confidential", "3 NOTE @N9@", "1 MILI MARKR49", "2 RESN Privacy", "2 DATE 1870", "2 PLAC MARKR50"),
            # 3: marked private, and dead
            *indi(3, "Bo /Lee/", "1 RESN confidential", "1 DEAT Y", "1 NOTE MARKR60", "1 NOTE @N4@", "1 SOUR @S6@", "1 NAME MARKR61", "1 BIRT", "2 DATE 1840", "2 PLAC MARKR62"),
            # 4: an old fact, and a child of living age
            *indi(4, "Ma /Roe/", "1 PROP MARKL70", "2 DATE 1890", "1 NOTE MARKL71"),
            # 5: born after 1880. 6: old father, disproved.
            *indi(5, "Cy /Roe/", "1 BIRT", "2 DATE AFT 1880", "2 PLAC MARKL72", "1 NOTE MARKL73", "1 FAMC @F5@", "2 STAT disproven", "2 NOTE MARKL74"), *indi(6, "Old /Roe/", "1 BIRT", "2 DATE 1800"),
            # 7: a private birth. 8: a death nobody can place.
            *indi(7, "Di /Roe/", "1 BIRT", "2 RESN confidential", "2 DATE 1932", "2 PLAC MARKR75", "1 NOTE MARKL76", "1 FAMC @F6@"), *indi(8, "Ed /Roe/", "1 DEAT", "2 DATE BET 1990 AND 2990", "2 NOTE MARKL77", "1 BURI", "2 TYPE MARKL78"),
            # 9: dead, partner of 1. 10: lines that broke.
            *indi(9, "Ty /Lee/", "1 DEAT", "2 DATE 2020", "1 NOTE OPEN7"), *indi(10, "Vi /Lee/"), "1 NO-TE MARKL80", "2 CONT MARKL81", "MARKL82", "3 NOTE MARKL83 @N8@", "1 BIRT", "2 DATE 1990", "2 CONT MARKL84", "1 NOTE MARKL85", "MARKL86",
            # 11: an empty death. 12: dead, with a stepfather who is alive and a father who was ruled out.
            *indi(11, "Jo /Roe/", "1 DEAT", "1 BURI", "2 DATE", "1 NOTE MARKL87"), *indi(12, "Gil /Roe/", "1 DEAT Y", "1 FAMC @F7@", "2 PEDI step", "2 SOUR Book", "1 FAMC @F8@", "2 STAT disproven"),
            *fam(7, "1 HUSB @I11@", "1 CHIL @I12@"), *fam(8, "1 HUSB @I10@", "1 CHIL @I12@"),
            *fam(1, "1 HUSB @I9@", "1 WIFE @I1@", "1 MARR", "2 DATE 2019", "2 PLAC MARKL90", "2 NOTE MARKL91", "1 DIV", "2 PLAC MARKL92", "1 NOTE MARKL93", "1 SOUR @S5@"),
            *fam(2, "1 RESN privacy", "1 HUSB @I2@", "1 WIFE @I9@", "1 MARR", "2 PLAC MARKR94", "2 NOTE @N4@"),
            *fam(3, "1 HUSB @I2@", "1 WIFE @I4@", "1 CHIL @I1@", "2 PEDI adopted", "2 NOTE MARKL95", "1 MARR", "2 PLAC MARKL96"),
            *fam(4, "1 HUSB @I2@", "1 WIFE @I6@", "1 MARR", "2 PLAC MARKR97", "3 RESN privacy", "2 DATE 1870", "1 ANUL", "2 RESN confidential", "2 PLAC MARKR98"),
            *fam(5, "1 HUSB @I6@", "1 CHIL @I5@"), *fam(6, "1 HUSB @I6@", "1 CHIL @I7@")]
        lines = [line.replace("MARKL_NEVER_SHOWN", "never shown") for line in lines]
        self.look(lines, ["OPEN%d" % n for n in range(1, 8)])
        self.page(lines)
        self.assertEqual({i for i, p in self.people.items() if not p.get("private")}, {"I2", "I9", "I12"}, "6 has a child born 132 years after him, so his birth year is in doubt")
        self.assertNotIn("parents", self.people["I12"], "no stepfather who is alive, and no father who was ruled out")

    def test_350_random_trees(self):
        shown = 0
        for seed in range(350):
            with self.subTest(seed=seed):
                shown += self.look(random_tree(random.Random(seed)))
        self.assertGreater(shown, 2000, "most of what may be shown is shown")


def random_tree(roll):
    """A small tree. The truth about each person is chosen first, and the lines are written to fit it."""
    count, serial = roll.randint(2, 9), [0]
    people = range(1, count + 1)
    truth = {i: roll.choice(["alive", "alive", "dead", "dead", "old", "marked"]) for i in people}
    points = {}  # shared record -> "L", "R" or "" for each line that points to it

    def word(kind):
        serial[0] += 1
        return {"L": "MARKL", "R": "MARKR", "": "OPEN"}[kind] + "%03d" % serial[0]

    def shared(level, kind):
        record = roll.choice(["N1", "N2", "S1", "S2"])
        points.setdefault(record, []).append(kind)
        return ["%d %s @%s@" % (level, "NOTE" if record[0] == "N" else "SOUR", record)]

    def details(level, kind):
        """A few lines of notes and sources, some of them restricted."""
        out = []
        for _ in range(roll.randint(0, 3)):
            pick = roll.randint(0, 4)
            if pick == 0:
                out += ["%d NOTE %s" % (level, word(kind)), "%d CONT %s" % (level + 1, word(kind))]
            elif pick == 1:
                out += shared(level, kind)
            elif pick == 2:
                out += ["%d SOUR Book %s" % (level, word(kind)), "%d PAGE %s" % (level + 1, word(kind))]
            elif pick == 3:
                hush = "%d RESN %s" % (level + 1, roll.choice(["privacy", "CONFIDENTIAL", "locked, privacy"]))
                body = ["%d NOTE %s" % (level, word("R")), "%d CONT %s" % (level + 1, word("R"))]
                out += body + [hush]
            else:
                points.setdefault("N1", []).append("R")
                out += ["%d SOUR %s" % (level, word("R")), "%d RESN confidential" % (level + 1), "%d NOTE @N1@" % (level + 1)]
        return out

    def event(tag, kind, *dates):
        if roll.random() < 0.2:
            return ["1 %s %s" % (tag, word("R")), "2 RESN privacy", *dates, "2 PLAC %s" % word("R"), *details(2, "R")]
        return ["1 %s %s" % (tag, word(kind)), *dates, "2 PLAC %s" % word(kind), *details(2, kind)]

    lines = []
    for i in people:
        kind = {"alive": "L", "marked": "R"}.get(truth[i], "")
        body = [["1 NAME %s /Q/" % word("R"), "2 RESN confidential", "2 NICK %s" % word("R")], details(1, kind)]
        for _ in range(roll.randint(0, 3)):
            year = roll.randint(1840, 1900) if truth[i] in ("old", "dead") or roll.random() < 0.5 else roll.randint(1950, 2020)
            body.append(event(roll.choice(["OCCU", "RESI", "EVEN", "EDUC"]), kind, "2 DATE %d" % year))
        if truth[i] == "alive":
            born = roll.choice(["1 BIRT\n2 DATE %d" % roll.randint(1925, 2020), "1 BIRT\n2 DATE AFT 1870", "1 BIRT\n2 DATE BET 1870 AND 1970", "1 BIRT\n2 RESN privacy\n2 DATE 1960",
                                "1 BARM\n2 DATE 1960", "1 BIRT\n2 DATE BEF 1990", "1 _ABC\n2 DATE 2001"]).split("\n")
            body.append(born + ["2 PLAC %s" % word("L")])
            body.append(roll.choice(["", "1 DEAT", "1 DEAT N", "1 DEAT\n2 DATE Living", "1 DEAT\n2 PLAC living", "1 DEAT\n2 NOTE @N2@", "1 DEAT Y\n2 RESN privacy", "1 BURI\n2 DATE AFT 2001"]).split("\n"))
            if "2 NOTE @N2@" in body[-1]:
                points.setdefault("N2", []).append("L")
            body.append(roll.choice([[], ["1-NOTE " + word("L"), "2 CONT " + word("L")], ["4 NOTE " + word("L")]]))
        elif truth[i] == "old":
            body.append(["1 BIRT", "2 DATE %s %d" % (roll.choice(["ABT", "BEF", ""]), roll.randint(1840, 1890)), "2 PLAC %s" % word("")])
        else:
            body.append(["1 BIRT", "2 DATE %d" % roll.randint(1840, 1990), "2 PLAC %s" % word(kind)])
            body.append(roll.choice(["1 DEAT Y", "1 DEAT\n2 DATE 2010", "1 BURI Y\n2 PLAC Hill"]).split("\n"))
        if truth[i] == "marked":
            body.append(["1 RESN confidential"])
        roll.shuffle(body)
        lines += indi(i, "P%d /Q/" % i, "2 GIVN P%d" % i, *[line for part in body for line in part if line])
    used = set()
    for f in range(1, roll.randint(1, 5)):
        adults = roll.sample(list(people), min(count, roll.randint(1, 2)))
        # Parents have lower numbers than children, so the tree has no loops.
        children = [i for i in people if i > max(adults) and roll.random() < 0.5]
        members = set(adults + children)
        marked = roll.random() < 0.2
        private = any(truth[i] in ("alive", "marked") for i in members)
        kind = "R" if marked else "L" if private else ""
        couple = "R" if marked else "L" if any(truth[i] in ("alive", "marked") for i in adults) else ""
        lines += fam(f, *(["1 RESN privacy"] if marked else []), "1 HUSB @I%d@" % adults[0], *(["1 WIFE @I%d@" % adults[1]] if len(adults) > 1 else []))
        for child in children:
            lines += ["1 CHIL @I%d@" % child] + roll.choice([[], ["2 PEDI adopted"], ["2 _FREL Step"]])
        used.add(f)
        for tag in ("MARR", "DIV"):
            if roll.random() < 0.6:
                lines += ["1 " + tag, "2 PLAC " + word(couple), "2 NOTE " + word(couple)] + (shared(2, kind) if roll.random() < 0.6 else [])
    for record in ("N1", "N2", "S1", "S2"):
        kinds = points.get(record, [])
        kind = "R" if "R" in kinds else "L" if "L" in kinds else ""
        lines += ["0 @%s@ NOTE %s" % (record, word(kind))] if record[0] == "N" else ["0 @%s@ SOUR" % record, "1 TITL %s" % word(kind), "1 AUTH %s" % word(kind)]
    return lines


if __name__ == "__main__":
    unittest.main()
