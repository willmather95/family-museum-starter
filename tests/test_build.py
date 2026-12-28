import contextlib
import datetime
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import build  # noqa: E402
import gedcom  # noqa: E402

TODAY = datetime.date(2026, 6, 1)
SAMPLE = os.path.join(ROOT, "sample", "family.ged")
STORIES = os.path.join(ROOT, "sample", "stories.json")


def ged(*lines, head=("0 HEAD", "1 GEDC", "2 VERS 5.5.1", "1 CHAR UTF-8")):
    return "\n".join(list(head) + list(lines) + ["0 TRLR", ""])


class Case(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = folder.name

    def write(self, content, name="tree.ged"):
        path = os.path.join(self.folder, name)
        with open(path, "wb") as handle:
            handle.write(content if isinstance(content, bytes) else content.encode("utf-8"))
        return path

    def tree(self, *lines, show_living=True, **more):
        """Read a tree with everybody shown, so a test about reading need not give each person a death."""
        return gedcom.read_tree(self.write(ged(*lines, **more)), show_living, TODAY)

    def people(self, *lines, **more):
        return self.tree(*lines, **more)["people"]

    def run_build(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = build.main(list(args))
        return code, out.getvalue(), err.getvalue()

    def fails(self, words, content=None, *args):
        path = self.write(content) if content is not None else os.path.join(self.folder, "missing.ged")
        out = os.path.join(self.folder, "out", "index.html")
        code, _, err = self.run_build("--gedcom", path, "--out", out, *args)
        self.assertEqual(code, 1)
        self.assertIn(words, err)
        self.assertFalse(os.path.exists(out), "a failed build must not write a page")
        return err


class Reading(Case):
    def test_sample(self):
        tree = gedcom.read_tree(SAMPLE, today=TODAY)
        self.assertEqual(len(tree["people"]), 40)
        self.assertEqual([w[:27] for w in tree["warnings"]], ["Shared sources held back: 3"])
        self.assertEqual(sum(1 for p in tree["people"].values() if p.get("private")), 4)
        weak = [(p["id"], q["id"]) for p in tree["people"].values() for q in p["parents"] if q.get("proven") is False]
        self.assertEqual(weak, [("I25", "I37")])

    def test_dates(self):
        cases = {
            "12 MAR 1871": ("12 March 1871", 1871, (3, 12)), "MAR 1871": ("March 1871", 1871, None),
            "1871": ("1871", 1871, None), "ABT 1871": ("about 1871", 1871, None), "EST 1871": ("about 1871", 1871, None),
            "BEF 2 MAY 1900": ("before 2 May 1900", 1900, None), "AFT 1900": ("after 1900", 1900, None),
            "BET 1870 AND 1875": ("between 1870 and 1875", 1870, None),
            "FROM 1870 TO 1875": ("from 1870 to 1875", 1870, None),
            "INT 1871 (about age 30)": ("about 1871", 1871, None), "(in the spring)": ("in the spring", None, None),
            "@#DJULIAN@ 3 FEB 1700": ("3 February 1700", 1700, None), "11 FEB 1731/32": ("11 February 1731/32", 1731, None),
            "5 June 1850": ("5 June 1850", 1850, (6, 5)), "31 FEB 1850": ("31 FEB 1850", 1850, None),
            "@#DHEBREW@ 2 TVT 5758": ("2 TVT 5758", None, None), "44 B.C.": ("44 B.C.", None, None),
            "06/05/1850": ("06/05/1850", 1850, None),
        }
        for raw, (text, year, day) in cases.items():
            with self.subTest(raw):
                date = gedcom.parse_date(raw)
                self.assertEqual((date["text"], date.get("y")), (text, year))
                self.assertEqual((date.get("m"), date.get("d")), day or (None, None))
        self.assertIsNone(gedcom.parse_date(""))

    def test_names_and_long_notes(self):
        person = self.people("0 @I1@ INDI", "1 NAME Ada /Fennimore/ Jr", "1 NAME Adelaide /Fennimore/", "2 NICK Addie",
                             "1 NAME", "2 GIVN Ada", "1 NOTE One long li", "2 CONC ne. Two apples @@ 5 cents.", "2 CONT", "2 CONT Second part.")["I1"]
        self.assertEqual(person["name"], "Ada Fennimore Jr")
        self.assertEqual(person["aka"], ["Adelaide Fennimore", "Addie"])
        self.assertEqual(person["notes"], ["One long line. Two apples @ 5 cents.\n\nSecond part."])
        self.assertEqual(person["sex"], "")

    def test_raw_line_break_inside_a_note(self):
        tree = self.tree("0 @I1@ INDI", "1 NAME Ada /Fennimore/", "1 NOTE First", "2 CONT Next", "a loose line", "1 SEX F")
        self.assertEqual(tree["people"]["I1"]["notes"], ["First\nNext\na loose line"])
        self.assertEqual(tree["people"]["I1"]["sex"], "F")
        self.assertEqual(tree["warnings"], [])

    def test_a_loose_line_anywhere_else_is_left_out(self):
        tree = self.tree("0 @I1@ INDI", "1 NAME Ada /Fennimore/", "a loose line", "1 SEX F")
        self.assertEqual((tree["people"]["I1"]["name"], tree["people"]["I1"]["sex"]), ("Ada Fennimore", "F"))
        self.assertIn("left out: line 7.", tree["warnings"][0])
        self.assertNotIn("loose line", tree["warnings"][0])

    def test_encodings(self):
        text = ged("0 @I1@ INDI", "1 NAME Bj\u00f6rn /\u00c5str\u00f6m/")
        for label, raw in {
            "utf-8": text.encode("utf-8"), "bom": b"\xef\xbb\xbf" + text.encode("utf-8"),
            "utf-16": text.encode("utf-16"), "utf-16-be": b"\xfe\xff" + text.encode("utf-16-be"),
            "utf-16 without a mark": text.encode("utf-16-le"),
            "windows": text.replace("UTF-8", "ANSI").encode("cp1252"),
            "ansel": text.replace("UTF-8", "ANSEL").replace("\u00f6", "\udce8o").replace("\u00c5", "\udceaA").encode("ascii", "surrogateescape"),
            "ansel label on utf-8": text.replace("UTF-8", "ANSEL").encode("utf-8"),
            "windows line ends": text.replace("\n", "\r\n").encode("utf-8"),
        }.items():
            with self.subTest(label):
                self.assertEqual(gedcom.read_tree(self.write(raw))["people"]["I1"]["name"], "Bj\u00f6rn \u00c5str\u00f6m")

    def test_gedcom_7(self):
        tree = self.tree("0 @N1@ SNOTE Shared words", "0 @I1@ INDI", "1 NAME Ada /Fennimore/", "1 SNOTE @N1@", "1 NO DEAT",
                         "1 BIRT", "2 DATE 3 MAY 1801", "2 SOUR @VOID@", "1 FAMC @VOID@",
                         "1 NOTE <p>Plain &amp; simple</p>", "2 MIME text/html",
                         "1 RESI", "2 DATE", "3 PHRASE One summer", head=("0 HEAD", "1 GEDC", "2 VERS 7.0"))
        person = tree["people"]["I1"]
        self.assertEqual(tree["version"], "7.0")
        self.assertEqual(person["notes"], ["Shared words", "Plain & simple"])
        self.assertNotIn("sources", person["events"][0])
        self.assertEqual(person["events"][1]["date"]["text"], "One summer")

    def test_one_parent_and_two_families(self):
        people = self.people(
            "0 @A@ INDI", "1 NAME Ada /Fennimore/", "1 FAMC @F2@", "2 PEDI adopted", "1 FAMC @F1@", "2 PEDI birth",
            "0 @I2@ INDI", "1 NAME Mother /One/", "0 @I3@ INDI", "1 NAME Father /Two/", "0 @I4@ INDI", "1 NAME Mother /Two/",
            "0 @F1@ FAM", "1 WIFE @I2@", "1 CHIL @A@", "0 @F2@ FAM", "1 HUSB @I3@", "1 WIFE @I4@", "1 CHIL @A@")
        child = next(p for p in people.values() if p["name"] == "Ada Fennimore")
        self.assertEqual(child["id"], "x1", "an id that might hold a name is replaced")
        self.assertEqual([p["id"] for p in child["parents"]], ["I2"])
        self.assertEqual([(p["id"], p["kind"]) for p in child["other_parents"]], [("I3", "adopted"), ("I4", "adopted")])

    def test_private_people_have_one_plain_list_of_parents(self):
        people = self.people("0 @I1@ INDI", "1 NAME Ada /Fennimore/", "1 FAMC @F1@", "1 FAMC @F2@", "2 PEDI adopted", "0 @I2@ INDI", "1 NAME Mother /One/", "1 DEAT Y",
                             "0 @I3@ INDI", "1 NAME Father /Two/", "1 DEAT Y", "0 @F1@ FAM", "1 WIFE @I2@", "0 @F2@ FAM", "1 HUSB @I3@", show_living=False)
        self.assertEqual((people["I1"]["parents"], people["I1"]["other_parents"]), ([{"id": "I2"}, {"id": "I3"}], []))

    def test_links_named_on_one_side_only(self):
        people = self.people("0 @I1@ INDI", "1 NAME Kid /A/", "1 FAMC @F1@", "0 @I2@ INDI", "1 NAME Dad /A/", "1 FAMS @F1@", "0 @F1@ FAM")
        self.assertEqual([p["id"] for p in people["I1"]["parents"]], ["I2"])

    def proven(self, *birth, family=(), link=()):
        people = self.people("0 @S1@ SOUR", "1 TITL Town register", "0 @S2@ SOUR", "1 TITL Public Member Trees",
                             "0 @I1@ INDI", "1 NAME Kid /A/", "1 BIRT", "2 DATE 1850", *birth, "1 FAMC @F1@", *link,
                             "0 @I2@ INDI", "1 NAME Dad /A/", "0 @F1@ FAM", "1 HUSB @I2@", "1 CHIL @I1@", *family)
        return people["I1"]["parents"][0]["proven"] if people["I1"]["parents"] else None

    def test_what_counts_as_proven(self):
        self.assertFalse(self.proven())
        self.assertTrue(self.proven("2 SOUR @S1@"))
        self.assertTrue(self.proven(family=("1 SOUR @S1@",)))
        self.assertFalse(self.proven("2 SOUR @S2@"), "a shared tree is not a record")
        self.assertFalse(self.proven("2 SOUR @S1@", "3 QUAY 0"))
        self.assertFalse(self.proven("2 SOUR @MISSING@"))
        self.assertFalse(self.proven("2 SOUR @S1@", link=("2 STAT challenged",)))
        self.assertIsNone(self.proven("2 SOUR @S1@", link=("2 STAT disproven",)))


class Errors(Case):
    def test_bad_input(self):
        one = ged("0 @I1@ INDI", "1 NAME Ada /Fennimore/", "0 @I2@ INDI", "1 NAME Bo /Fennimore/", "0 @I3@ INDI", "1 NAME Bo /Fennimore/")
        self.fails("There is no file at")
        self.fails("is empty", "")
        self.fails("not a GEDCOM file", "hello")
        self.fails("Unzip it first", b"PK\x03\x04stuff")
        self.fails("no people in it", ged("0 @F1@ FAM"))
        self.fails("no one in this tree has the id or full name Cy Fennimore. Did you mean", one, "--center", "Cy Fennimore")
        self.fails("2 people have that name. Use an id instead: I2 (kept private), I3 (kept private)", one, "--center", "bo fennimore")

    def test_same_name_shows_dates_but_never_private_ones(self):
        two = ged("0 @I1@ INDI", "1 NAME Bo /Fennimore/", "1 BIRT", "2 DATE 1998",
                  "0 @I2@ INDI", "1 NAME Bo /Fennimore/", "1 BIRT", "2 DATE 1895", "1 DEAT Y", "2 DATE 1961")
        for extra in ((), ("--names-out-living",)):
            out = self.fails("I1 (kept private), I2 (born 1895, died 1961)", two, "--center", "Bo Fennimore", *extra)
            self.assertNotIn("1998", out)

    def test_same_name_never_prints_typed_words(self):
        two = ged("0 @I1@ INDI", "1 NAME Bo /Fennimore/", "1 BIRT", "2 DATE 1998",
                  "0 @I2@ INDI", "1 NAME Bo /Fennimore/", "1 BIRT", "2 DATE 1895", "3 PHRASE before Kim Fenn of Oak St",
                  "1 DEAT Y", "2 DATE (after Amy Lee was born, 4 June 1999)")
        for extra in ((), ("--names-out-living",), ("--show-living",)):
            out = self.fails("2 people have that name", two, "--center", "Bo Fennimore", *extra)
            for word in ("Kim", "Oak", "Amy", "1999"):
                self.assertNotIn(word, out)

    def test_report_survives_an_old_alphabet(self):
        path = self.write(ged("0 @I1@ INDI", "1 NAME \u0141ukasz /Fennimore/", "1 BIRT", "2 DATE 1935", "1 DEAT"))
        out = os.path.join(self.folder, "out", "index.html")
        done = subprocess.run([sys.executable, "-B", os.path.join(ROOT, "build.py"), "--gedcom", path, "--center", "I1", "--out", out],
                              capture_output=True, env=dict(os.environ, PYTHONIOENCODING="cp1252"))
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertTrue(os.path.exists(out))

    def test_parent_loop(self):
        self.fails("The tree has a loop", ged(
            "0 @I1@ INDI", "1 NAME Ada /A/", "0 @I2@ INDI", "1 NAME Bo /A/",
            "0 @F1@ FAM", "1 HUSB @I1@", "1 CHIL @I2@", "0 @F2@ FAM", "1 HUSB @I2@", "1 CHIL @I1@"))
        self.fails("The tree has a loop", ged("0 @I1@ INDI", "1 NAME Ada /A/", "0 @F1@ FAM", "1 HUSB @I1@", "1 CHIL @I1@"))

    def test_a_line_break_inside_a_story_is_explained(self):
        path = self.write('{"stories": [{"person": "I1", "text": "one\ntwo"}]}', "s.json")
        with self.assertRaisesRegex(gedcom.TreeError, "Keep each text on one line"):
            build.read_stories(path, {})

    def test_bad_stories(self):
        one = ged("0 @I1@ INDI", "1 NAME Ada /Fennimore/", "1 DEAT Y")
        story = {"person": "I1", "title": "T", "text": "W", "known_from": "record"}
        for words, value in {
            "Could not read": "{", "must look like": "[]", 'needs "text"': {"stories": [dict(story, text="")]},
            "no one in this tree": {"stories": [dict(story, person="I9")]},
            '"known_from" must be one of': {"stories": [dict(story, known_from="guess")]},
        }.items():
            path = self.write(value if isinstance(value, str) else json.dumps(value), "stories.json")
            self.fails(words, one, "--stories", path)


class Living(Case):
    def living(self, *lines):
        return {p["id"] for p in self.people(*lines, show_living=False).values() if p.get("private")}

    def one(self, *lines):
        return bool(self.living("0 @I1@ INDI", "1 NAME Ada /A/", *lines))

    def test_dates(self):
        self.assertTrue(self.one("1 BIRT", "2 DATE 1990"))
        self.assertTrue(self.one("1 BIRT", "2 DATE 1916"))
        self.assertFalse(self.one("1 BIRT", "2 DATE 1915"))
        self.assertTrue(self.one("1 BIRT", "2 DATE BET 1900 AND 1930"))
        self.assertTrue(self.one("1 BIRT", "2 DATE BEF 1950"))
        self.assertTrue(self.one("1 BIRT", "2 DATE AFT 1700"), "after 1700 has no upper limit")
        self.assertTrue(self.one("1 RESI", "2 DATE 1950"))
        self.assertTrue(self.one("1 RESI", "2 DATE 1850"), "only a birth says how old someone is")

    def test_deaths(self):
        self.assertFalse(self.one("1 BIRT", "2 DATE 1990", "1 DEAT Y"))
        self.assertFalse(self.one("1 BIRT", "2 DATE 1990", "1 DEAT", "2 DATE 2001"))
        self.assertTrue(self.one("1 BIRT", "2 DATE 1990", "1 BURI", "2 PLAC Hill"), "a place alone could be anything")
        self.assertTrue(self.one("1 BIRT", "2 DATE 1990", "1 DEAT"), "an empty DEAT line is not a death")
        self.assertTrue(self.one("1 BIRT", "2 DATE 1990", "1 DEAT N"))
        self.assertTrue(self.one("1 BIRT", "2 DATE 1990", "1 DEAT", "2 DATE LIVING"))

    def family(self, child, parent, *more):
        return self.living("0 @I1@ INDI", "1 NAME Kid /A/", *child, "0 @I2@ INDI", "1 NAME Parent /A/", *parent,
                           "0 @F1@ FAM", "1 HUSB @I2@", "1 CHIL @I1@", *more)

    def test_no_dates(self):
        self.assertTrue(self.one(), "no facts at all: private")
        self.assertEqual(self.family(["1 BIRT", "2 DATE 1950"], []), {"I1", "I2"})
        self.assertEqual(self.family(["1 BIRT", "2 DATE 1950", "1 DEAT Y"], []), {"I2"}, "a dead child of living age")
        self.assertEqual(self.family([], ["1 BIRT", "2 DATE 1890"]), {"I1"})
        self.assertEqual(self.family([], ["1 BIRT", "2 DATE 1800"]), {"I1"}, "nothing is worked out from a parent")
        self.assertEqual(self.family(["1 BIRT", "2 DATE 1850"], []), set())

    def test_no_dates_two_steps_away(self):
        chain = lambda year: self.living(
            "0 @I1@ INDI", "1 NAME Kid /A/", "1 BIRT", "2 DATE %d" % year, "0 @I2@ INDI", "1 NAME Parent /A/",
            "0 @I3@ INDI", "1 NAME Grandparent /A/", "0 @F1@ FAM", "1 HUSB @I2@", "1 CHIL @I1@", "0 @F2@ FAM", "1 HUSB @I3@", "1 CHIL @I2@")
        self.assertEqual(chain(1993), {"I1", "I2", "I3"})
        self.assertEqual(chain(1925), {"I1", "I2", "I3"})
        self.assertEqual(chain(1850), set())

    def test_marriage_date_counts(self):
        lines = ["0 @I1@ INDI", "1 NAME A /A/", "0 @I2@ INDI", "1 NAME B /B/", "0 @F1@ FAM", "1 HUSB @I1@", "1 WIFE @I2@", "1 MARR"]
        self.assertEqual(self.living(*lines, "2 DATE 1980"), {"I1", "I2"})
        self.assertEqual(self.living(*lines, "2 DATE 1880"), {"I1", "I2"})


SECRET = ["0 @S1@ SOUR", "1 TITL SECRET-SOURCE", "0 @N1@ NOTE SECRET-SHARED-NOTE",
          "0 @I1@ INDI", "1 NAME Ada /Fennimore/", "2 NICK SECRET-NICK", "1 NAME SECRET-OTHER /Name/", "1 SEX F",
          "1 BIRT", "2 DATE 4 MAY 1993", "2 PLAC SECRET-PLACE", "2 SOUR @S1@", "3 PAGE SECRET-PAGE", "1 OCCU SECRET-JOB",
          "1 NOTE SECRET-NOTE", "1 NOTE @N1@", "1 FAMS @F1@", "0 @I2@ INDI", "1 NAME Bo /Fennimore/", "1 DEAT", "2 DATE 2 JAN 2020",
          "1 NOTE He is survived by Ada Fennimore.", "0 @F1@ FAM", "1 HUSB @I2@", "1 WIFE @I1@", "1 MARR",
          "2 DATE 8 AUG 2015", "2 PLAC SECRET-HALL", "2 SOUR @S1@"]


class Output(Case):
    def page(self, *args, lines=SECRET):
        out = os.path.join(self.folder, "dist")
        code, said, err = self.run_build("--gedcom", self.write(ged(*lines)), "--out", out, *args)
        self.assertEqual(code, 0, err)
        with open(os.path.join(out, "index.html"), encoding="utf-8") as handle:
            return handle.read(), said

    def data(self, page):
        return json.loads(re.search(r'<script type="application/json" id="data">(.*?)</script>', page, re.S).group(1))

    def test_living_people_keep_only_name_and_links(self):
        story = self.write(json.dumps({"stories": [{"person": "I1", "title": "SECRET-TITLE", "text": "SECRET-STORY", "known_from": "record"}]}), "s.json")
        page, said = self.page("--stories", story, "--title", "Museum")
        for word in ("SECRET", "1993", "2015"):
            self.assertNotIn(word, page)
        person = self.data(page)["people"][0]
        self.assertEqual(person, {"id": "I1", "name": "Ada Fennimore", "private": True,
                                  "partners": [{"id": "I2"}]})
        self.assertEqual(self.data(page)["people"][1]["partners"], [{"id": "I1"}])
        self.assertIn("was left out. Ada Fennimore is private.", said)
        self.assertIn("It names Ada Fennimore, who is private. Look for", said)
        self.assertIn("Kept private: 1 of 2 people.", said)

    def test_show_living_is_a_choice(self):
        page, said = self.page("--show-living")
        self.assertIn("SECRET-PLACE", page)
        self.assertIn("WARNING: --show-living is on", said)

    def test_restricted_people_and_facts_stay_private(self):
        page, _ = self.page("--show-living", lines=[
            "0 @I1@ INDI", "1 NAME Ada /A/", "1 RESN confidential", "1 BIRT", "2 DATE 1801", "2 PLAC SECRET-ONE",
            "0 @I2@ INDI", "1 NAME Bo /A/", "1 DEAT Y", "1 RESI", "2 PLAC SECRET-TWO", "2 RESN privacy"])
        self.assertNotIn("SECRET", page)

    def test_sample_page_holds_no_living_details(self):
        out = os.path.join(self.folder, "sample.html")
        code, said, err = self.run_build("--gedcom", SAMPLE, "--stories", STORIES, "--center", "I1", "--out", out)
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(said.count("Note:"), 1)
        with open(out, encoding="utf-8") as handle:
            page = handle.read()
        for word in ("1993", "1996", "1962", "1964", "12 September 1990", "Boat builder", "Keeps the family Bible"):
            self.assertNotIn(word, page)

    def test_text_cannot_become_code(self):
        nasty = '<script>alert(1)</script>'
        page, _ = self.page("--title", 'A "title" & </title><script>alert(2)</script> {{DATA}}', lines=[
            "0 @I1@ INDI", "1 NAME " + nasty.replace("/", "\u2215") + " /X/", "1 NAME a</script><img src=x onerror=alert(3)>", "2 NICK </script><img src=x>", "1 DEAT Y",
            "1 NOTE </script><!-- <script> {{SCRIPT}} \u2028 end", "0 @S1@ SOUR", "1 TITL </SCRIPT>",
            "0 @I2@ INDI", "1 NAME Bo </script>", "1 DEAT Y", "2 SOUR @S1@", "3 PAGE javascript:alert(1)", "3 WWW javascript:alert(1)"])
        self.assertEqual(len(re.findall(r"<script", page, re.I)), 2)
        self.assertEqual(len(re.findall(r"</script", page, re.I)), 2)
        self.assertNotIn("<img", page)
        self.assertEqual(len(re.findall("</title>", page)), 1)
        data = self.data(page)
        self.assertIn("</script><img src=x>", data["people"][0]["aka"])
        self.assertIn("</script><!-- <script> {{SCRIPT}} \u2028", data["people"][0]["notes"][0])
        self.assertNotIn("url", data["people"][1]["events"][0]["sources"][0])

    def test_page_asks_the_network_for_nothing(self):
        page, _ = self.page()
        self.assertIn("default-src 'none'", page)
        self.assertNotRegex(page, r"(?i)<(link|img|iframe|video|audio|source)\b|@import|url\(|<script[^>]+src=")
        self.assertNotRegex(page, r"\b(fetch|XMLHttpRequest|WebSocket|sendBeacon|EventSource|innerHTML|insertAdjacentHTML|document\.write)\b")


if __name__ == "__main__":
    unittest.main()
