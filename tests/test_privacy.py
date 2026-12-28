"""Nothing private may reach the page. Every test here builds a real page and reads the whole file."""
import contextlib
import datetime
import io
import json
import os
import random
import re
import sys
import tempfile
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import build  # noqa: E402
import gedcom  # noqa: E402

HEAD = ["0 HEAD", "1 GEDC", "2 VERS 5.5.1", "1 CHAR UTF-8"]
DEAD = ["1 BIRT", "2 DATE 1850", "1 DEAT Y"]
YOUNG = ["1 BIRT", "2 DATE 3 MAR 1999", "2 PLAC MARKBIRTH", "1 NOTE MARKNOTE", "1 SEX F", "1 NAME MARKALIAS /X/", "2 NICK MARKNICK"]


def indi(number, name, *lines):
    return ["0 @I%d@ INDI" % number, "1 NAME %s" % name, *lines]


def fam(number, *lines):
    return ["0 @F%d@ FAM" % number, *lines]


class Case(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = folder.name
        self.out = os.path.join(self.folder, "dist", "index.html")

    def run_build(self, lines, *args, stories=None):
        path = os.path.join(self.folder, "tree.ged")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("\n".join(HEAD + lines + ["0 TRLR", ""]))
        if stories is not None:
            with open(os.path.join(self.folder, "s.json"), "w", encoding="utf-8") as handle:
                json.dump({"stories": stories}, handle)
            args += ("--stories", os.path.join(self.folder, "s.json"))
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = build.main(["--gedcom", path, "--out", self.out, *args])
        return code, out.getvalue(), err.getvalue()

    def page(self, *groups, args=(), stories=None):
        code, self.said, err = self.run_build([line for group in groups for line in group], *args, stories=stories)
        self.assertEqual(code, 0, err)
        with open(self.out, encoding="utf-8") as handle:
            page = handle.read()
        data = json.loads(re.search(r'<script type="application/json" id="data">(.*?)</script>', page, re.S).group(1))
        self.people = {p["id"]: p for p in data["people"]}
        return page

    def hidden(self, *groups, **more):
        page = self.page(*groups, **more)
        self.assertEqual(re.findall(r"MARK\w*", page), [])
        return page


class FailsClosed(Case):
    """P0: a person is shown only on good evidence."""

    def test_p0_empty_or_vague_death_is_not_a_death(self):
        for death in (["1 DEAT"], ["1 DEAT", "2 DATE", "3 PHRASE Living"], ["1 DEAT", "2 DATE LIVING"], ["1 DEAT", "2 DATE Living in 1999"],
                      ["1 DEAT", "2 PLAC Living"], ["1 DEAT", "2 PLAC Unknown"], ["1 DEAT", "2 PLAC ?"], ["1 DEAT", "2 RESN CONFIDENTIAL"],
                      ["1 DEAT", "2 SNOTE @N1@"], ["1 DEAT", "2 NOTE Not dead"], ["1 DEAT", "2 _UID 33"], ["1 DEAT", "2 TYPE none"],
                      ["1 DEAT", "2 DATE 1 JAN 2999"], ["1 DEAT", "2 DATE AFT 2001"], ["1 DEAT N", "1 BURI", "2 PLAC Hill"],
                      ["1 DEAT Y", "2 DATE", "3 PHRASE Living"], ["1 DEAT Y", "2 RESN confidential"], ["1 DEAT Living"], ["1 BURI"], ["1 CREM"],
                      ["1 NO DEAT", "1 BURI", "2 PLAC Hill"], ["1 DEAT", "2 SOUR @S1@"]):
            with self.subTest(death):
                self.hidden(["0 @N1@ SNOTE Words", "0 @S1@ SOUR", "1 TITL Book"], indi(1, "Kim /Lee/", *YOUNG, *death))
                self.assertEqual(self.people["I1"], {"id": "I1", "name": "Kim Lee", "private": True})

    def test_real_deaths_count(self):
        for death in (["1 DEAT Y"], ["1 DEAT", "2 DATE 2001"], ["1 DEAT", "2 DATE BEF 2010"], ["1 BURI Y", "2 PLAC Hill Cemetery"], ["1 CREM Y"],
                      ["1 DEAT Y", "2 PLAC", "3 RESN privacy"]):
            with self.subTest(death):
                self.page(indi(1, "Kim /Lee/", *YOUNG, *death))
                self.assertNotIn("private", self.people["I1"])

    def test_p0_a_birth_after_a_year_is_not_an_old_birth(self):
        self.hidden(indi(1, "Kim /Lee/", "1 BIRT", "2 DATE AFT 1880", "1 RESI", "2 DATE 2024", "2 PLAC MARKHOME"))
        self.hidden(indi(1, "Kim /Lee/", "1 BIRT", "2 DATE AFT 1880", "1 NOTE MARKNOTE"))
        self.hidden(indi(1, "Kim /Lee/", "1 BIRT", "2 DATE FROM 1880", "1 NOTE MARKNOTE"))
        self.hidden(indi(1, "Kim /Lee/", "1 BIRT", "2 DATE BEF 1990", "1 NOTE MARKNOTE"))
        self.hidden(indi(1, "Kim /Lee/", "1 BIRT", "2 DATE BET 1850 AND 1990", "1 NOTE MARKNOTE"))
        self.hidden(indi(1, "Kim /Lee/", "1 BIRT", "2 DATE some time after 1880", "1 NOTE MARKNOTE"))
        self.hidden(indi(1, "Kim /Lee/", "1 BIRT", "2 DATE 1850", "3 PHRASE a slip for 1950", "1 NOTE MARKNOTE"))
        self.hidden(indi(1, "Kim /Lee/", "1 BIRT", "2 DATE 1850", "1 RESI", "2 DATE 2020", "1 NOTE MARKNOTE"))

    def test_p0_a_disproven_parent_does_not_make_a_person_old(self):
        self.hidden(indi(1, "Kim /Lee/", "1 NOTE MARKNOTE", "1 FAMC @F1@", "2 STAT disproven"), indi(2, "Old /Lee/", "1 BIRT", "2 DATE 1800"),
                    fam(1, "1 HUSB @I2@", "1 CHIL @I1@"))

    def test_p0_an_old_fact_does_not_beat_a_relative_of_living_age(self):
        mother = indi(1, "Mum /Lee/", "1 PROP Farm", "2 DATE 1890", "1 NOTE MARKNOTE")
        young = indi(2, "Kid /Lee/", "1 BIRT", "2 DATE 1990")
        for home in (["1 WIFE @I1@", "1 CHIL @I2@"], ["1 WIFE @I2@", "1 CHIL @I1@"], ["1 CHIL @I1@", "1 CHIL @I2@"], ["1 HUSB @I2@", "1 WIFE @I1@"],
                     ["1 RESN confidential", "1 WIFE @I1@", "1 CHIL @I2@"]):
            with self.subTest(home):
                self.hidden(mother, young, fam(1, *home))

    def test_p0_restricted_and_unlisted_dates_count_as_life(self):
        old = [*indi(9, "Pa /Lee/", "1 BIRT", "2 DATE 1868"), *fam(1, "1 HUSB @I9@", "1 CHIL @I1@")]
        kin = [*indi(9, "Pa /Lee/", "1 BIRT", "2 DATE 1800"), *fam(1, "1 HUSB @I9@", "1 CHIL @I1@")]
        for home in (old, kin):
            self.hidden(home, indi(1, "Kim /Lee/", "1 BIRT", "2 RESN confidential", "2 DATE 1932", "1 NOTE MARKNOTE"))
            self.hidden(home, indi(1, "Kim /Lee/", "1 BARM", "2 DATE 1945", "1 NOTE MARKNOTE"))
            self.hidden(home, indi(1, "Kim /Lee/", "1 NOTE MARKNOTE"), fam(2, "1 WIFE @I1@", "1 MARR", "2 DATE 1960"))
            self.hidden(home, indi(1, "Kim /Lee/", "1 PROP Farm", "2 DATE 1870", "1 _XYZ", "2 DATE 1980", "1 NOTE MARKNOTE"))
        self.hidden(indi(1, "Kim /Lee/", "1 BIRT", "2 RESN confidential", "2 DATE 1850", "1 NOTE MARKNOTE"))

    def test_old_people_are_still_shown(self):
        self.page(indi(1, "Ma /Lee/"), indi(2, "Pa /Lee/", "1 BIRT", "2 DATE 1850"), indi(3, "Kid /Lee/", "1 BIRT", "2 DATE 1880"),
                  indi(4, "Lone /Lee/", "1 RESI", "2 DATE 1850"), indi(5, "Son /Lee/", "1 FAMC @F1@"), fam(1, "1 HUSB @I2@", "1 WIFE @I1@", "1 CHIL @I3@"),
                  fam(2, "1 HUSB @I4@", "1 MARR", "2 DATE 1860"))
        self.assertEqual([p["id"] for p in self.people.values() if p.get("private")], ["I4", "I5"], "no birth of their own and no old child")
        for name in ("Lone Lee (I4)", "Son Lee (I5)"):
            self.assertIn(name, self.said, "the owner is told who may be hidden by mistake")


class PrivateRecord(Case):
    """P0: what the page holds about a private person."""

    def test_p0_private_people_keep_name_and_ids_only(self):
        self.page(indi(1, "Kim /Lee/", *YOUNG), indi(2, "Pa /Lee/", *DEAD), indi(3, "Ma /Roe/", *DEAD), indi(4, "Bo /Lee/", *DEAD),
                  fam(1, "1 HUSB @I2@", "1 WIFE @I3@", "1 CHIL @I1@", "1 SOUR Book"), fam(2, "1 HUSB @I4@", "1 WIFE @I1@", "1 MARR", "2 DATE 2 FEB 2020", "2 SOUR Book"))
        self.assertEqual(self.people["I1"], {"id": "I1", "name": "Kim Lee", "private": True, "parents": [{"id": "I2"}, {"id": "I3"}], "partners": [{"id": "I4"}]})
        self.assertEqual(self.people["I4"]["partners"], [{"id": "I1"}])

    def test_p0_adoption_and_disproof_of_private_people_stay_out(self):
        born = "1 BIRT\n2 DATE 2001".split("\n")
        self.page(indi(1, "Kid /Lee/", *born, "1 FAMC @F1@", "2 PEDI adopted", "1 FAMC @F2@", "2 PEDI birth", "2 STAT disproven", "1 FAMC @F3@", "2 PEDI foster"),
                  indi(2, "A /Lee/", *DEAD), indi(3, "B /Lee/", *DEAD), indi(4, "C /Lee/", *DEAD),
                  fam(1, "1 HUSB @I2@", "1 CHIL @I1@"), fam(2, "1 HUSB @I3@", "1 CHIL @I1@"), fam(3, "1 HUSB @I4@", "1 CHIL @I1@"))
        self.assertEqual(self.people["I1"], {"id": "I1", "name": "Kid Lee", "private": True, "parents": [{"id": "I2"}]}, "no foster parent, because the page could only call him a parent")
        page = self.page(indi(1, "Kid /Lee/", *DEAD, "1 FAMC @F1@", "2 PEDI adopted", "1 FAMC @F2@", "2 STAT disproven"),
                         indi(2, "A /Lee/", "1 BIRT", "2 DATE 1990"), indi(3, "B /Lee/", "1 BIRT", "2 DATE 1990"),
                         fam(1, "1 HUSB @I2@", "1 CHIL @I1@"), fam(2, "1 HUSB @I3@", "1 CHIL @I1@"))
        self.assertEqual(self.people["I1"]["parents"], [{"id": "I2"}])
        self.assertNotIn("other_parents", self.people["I1"])
        self.assertNotIn('"kind"', page.split('id="data">')[1].split("</script>")[0])


class Restricted(Case):
    """P0: RESN removes the whole structure, at every level."""

    def test_p0_a_private_family_is_left_out(self):
        for args in ((), ("--show-living",)):
            for word in ("confidential", "privacy", "LOCKED, PRIVACY", "locked, confidential", "private"):
                self.hidden(indi(1, "Al /Lee/", *DEAD), indi(2, "Bea /Roe/", *DEAD), indi(3, "Cy /Lee/", *DEAD, "1 FAMC @F1@", "2 PEDI adopted"),
                            fam(1, "1 RESN " + word, "1 HUSB @I1@", "1 WIFE @I2@", "1 CHIL @I3@", "1 DIV", "2 DATE 1970", "2 PLAC MARKPLACE", "2 NOTE MARKNOTE"), args=args)
                self.assertNotIn("partners", self.people["I1"])
                self.assertNotIn("parents", self.people["I3"])

    def test_p0_a_private_name_takes_its_nickname_with_it(self):
        self.hidden(indi(1, "Al /Lee/", *DEAD, "1 NAME MARKBORN /MARKSUR/", "2 NICK MARKNICK", "2 RESN confidential"))
        self.hidden(["0 @I1@ INDI", "1 NAME MARKBORN /MARKSUR/", "2 RESN confidential", "2 NICK MARKNICK", *DEAD])
        self.assertEqual(self.people["I1"]["name"], "Name not known")

    def test_p0_restricted_notes_sources_and_citations(self):
        shared = ["0 @S1@ SOUR", "1 RESN confidential", "1 TITL MARKTITLE", "1 AUTH MARKAUTHOR", "0 @N1@ NOTE MARKSHARED", "1 RESN privacy",
                  "0 @S2@ SOUR", "1 TITL Good book", "1 AUTH MARKWRITER", "2 RESN privacy"]
        self.hidden(shared, indi(1, "Al /Lee/", *DEAD, "1 NOTE @N1@", "1 NOTE MARKOWN", "2 RESN confidential", "1 SOUR @S1@", "2 PAGE MARKPAGE",
                                 "1 SOUR @S2@", "2 PAGE 4", "2 DATA", "3 TEXT MARKTEXT", "3 RESN confidential", "1 SOUR MARKINLINE", "2 RESN privacy",
                                 "1 OCCU Baker", "2 PLAC MARKTOWN", "3 RESN confidential", "2 DATE 1880", "1 RESI", "2 PLAC MARKHOME", "2 RESN privacy"))
        self.assertEqual(self.people["I1"]["sources"], [{"title": "Good book", "page": "4"}])

    def test_p0_a_restricted_link_is_left_out(self):
        for link in (["1 FAMC @F1@", "2 PEDI adopted", "2 RESN confidential"], ["1 FAMC @F1@", "2 PEDI adopted", "3 RESN privacy"],
                     ["1 FAMC @F1@", "1 ADOP", "2 RESN privacy", "2 FAMC @F1@"], ["1 ADOP", "2 FAMC @F1@", "3 ADOP BOTH", "4 RESN privacy"]):
            with self.subTest(link):
                self.page(indi(1, "Al /Lee/", *DEAD, *link), indi(2, "Pa /Lee/", *DEAD), fam(1, "1 HUSB @I2@", "1 CHIL @I1@"))
                self.assertNotIn("parents", self.people["I1"])

    def test_p0_a_restricted_person_stays_private_with_show_living(self):
        self.hidden(indi(1, "Al /Lee/", "1 RESN confidential", *YOUNG, *DEAD), args=("--show-living",))
        self.assertEqual(self.people["I1"], {"id": "I1", "name": "Al Lee", "private": True})


class Shared(Case):
    """P0: shared notes and sources do not cross from a private record."""

    RECORDS = ["0 @N1@ NOTE MARKNOTE", "0 @N2@ SNOTE MARKSECOND", "0 @S1@ SOUR", "1 TITL MARKTITLE", "1 AUTH MARKAUTHOR", "1 PUBL MARKPUBL", "1 WWW https://example.com/MARKLINK",
               "1 NOTE @N2@", "0 @S2@ SOUR", "1 TITL Open book"]
    DEAD_ONE = indi(1, "Al /Lee/", *DEAD, "1 NOTE @N1@", "1 SNOTE @N2@", "1 SOUR @S1@", "2 PAGE 7", "1 SOUR @S2@")

    def test_p0_a_private_person_points_to_it(self):
        self.hidden(self.RECORDS, self.DEAD_ONE, indi(2, "Kim /Lee/", *YOUNG, "2 NOTE @N1@", "1 OCCU Baker", "2 SOUR @S1@"))
        titles = [s["title"] for s in self.people["I1"]["sources"]]
        self.assertEqual(len(titles), 2)
        self.assertIn("Open book", titles)

    def test_p0_a_restricted_record_or_structure_points_to_it(self):
        self.hidden(self.RECORDS, self.DEAD_ONE, indi(2, "Bo /Lee/", *DEAD, "1 RESN privacy", "1 NOTE @N1@", "1 SOUR @S1@"), args=("--show-living",))
        self.hidden(self.RECORDS, self.DEAD_ONE, indi(2, "Bo /Lee/", *DEAD, "1 OCCU Baker", "2 RESN privacy", "2 NOTE @N1@", "2 SOUR @S1@"))
        self.hidden(self.RECORDS, self.DEAD_ONE, fam(1, "1 RESN privacy", "1 NOTE @N1@", "1 SOUR @S1@"))
        self.hidden(self.RECORDS, self.DEAD_ONE, ["0 @S9@ SOUR", "1 RESN privacy", "1 NOTE @N1@", "1 REPO @S1@"])

    def test_p0_a_family_with_a_private_member_points_to_it(self):
        self.hidden(self.RECORDS, self.DEAD_ONE, indi(2, "Kim /Lee/", *YOUNG), fam(1, "1 HUSB @I1@", "1 CHIL @I2@", "1 NOTE @N1@", "1 MARR", "2 SOUR @S1@"))

    def test_shared_records_of_the_dead_stay(self):
        page = self.page(self.RECORDS, self.DEAD_ONE)
        for word in ("MARKNOTE", "MARKSECOND", "MARKTITLE", "MARKAUTHOR", "MARKLINK"):
            self.assertIn(word, page)


class BrokenFiles(Case):
    def test_p0_a_malformed_line_never_joins_a_name(self):
        for bad in (["1 NOTE\tMARKNOTE"], ["1-NOTE MARKNOTE", "2 CONT MARKMORE"], ["MARKLOOSE words"], ["3 NOTE MARKDEEP", "4 CONT MARKMORE"], ["2 CONT MARKNAME"], ["2 CONC MARKNAME"],
                    ["1 Note MARKNOTE", "2 CONT MARKMORE"], ["\u00a0MARKSPACE"], ["1 NO*TE MARKNOTE", "2 NICK MARKNICK"]):
            with self.subTest(bad):
                self.hidden(["0 @I1@ INDI", "1 NAME Kim /Lee/", *bad, "1 BIRT", "2 DATE 1999"])
                self.assertEqual(self.people["I1"]["name"], "Kim Lee")
                self.assertNotIn("MARK", self.said)
        self.page(["0 @I1@ INDI", "1 NAME Kim /Lee/", "MARKLOOSE", "1 BIRT", "2 DATE 1999"])
        self.assertRegex(self.said, r"left out: line 7\b")

    def test_a_broken_restriction_still_restricts(self):
        self.hidden(indi(1, "Kim /Lee/", *DEAD, "1 NOTE MARKNOTE", "4 RESN confidential"))
        self.hidden(indi(1, "Kim /Lee/", *DEAD, "1 NOTE MARKNOTE", "1 RESN\tconfidential"))
        self.hidden(indi(1, "Kim /Lee/", *DEAD, "1 NOTE MARKNOTE", "1RESN confidential"))

    def test_p0_two_records_with_one_id_stop_the_build(self):
        for lines in ([*indi(1, "A /Lee/", *DEAD, "1 NOTE MARKNOTE"), *indi(1, "A /Lee/", "1 RESN privacy")], [*fam(1), *fam(1, "1 RESN privacy"), *indi(1, "A /Lee/")],
                      ["0 @S1@ SOUR", "0 @S1@ NOTE x", *indi(1, "A /Lee/")]):
            code, _, err = self.run_build(lines)
            self.assertEqual(code, 1)
            self.assertRegex(err, r"Two records share an id. Look at lines \d+ and \d+")
            self.assertFalse(os.path.exists(self.out))

    def test_a_file_that_says_ansi_but_holds_utf8(self):
        head = HEAD[3]
        try:
            HEAD[3] = "1 CHAR ANSI"
            self.page(indi(1, "Bj\u00f6rn /Lee/"))
        finally:
            HEAD[3] = head
        self.assertEqual(self.people["I1"]["name"], "Bj\u00f6rn Lee")


class Stale(Case):
    """P1: a failed build must not leave an older page to deploy."""

    def test_p1_a_failed_build_removes_the_older_page(self):
        old = indi(1, "Kim /Lee/", *YOUNG)
        story = [{"person": "I1", "title": "\ud83d", "text": "x", "known_from": "record"}]
        for lines, args, stories in ((old, ("--center", "Nobody"), None), (["1 broken"], (), None), ([], (), None), (old, ("--show-livin",), None), (old, (), [{}]),
                                     (indi(1, "Kim /Lee/", *DEAD), (), story)):
            with self.subTest(args):
                self.page(old, args=("--show-living",))
                self.assertTrue(os.path.exists(self.out))
                try:
                    code, _, err = self.run_build(lines, *args, stories=stories)
                except SystemExit as stop:
                    code, err = stop.code, "older page"
                self.assertNotEqual(code, 0)
                self.assertIn("older page", err)
                self.assertEqual(os.listdir(os.path.dirname(self.out)), [], "nothing is left to deploy")

    def test_a_file_this_did_not_make_is_not_removed(self):
        os.makedirs(os.path.dirname(self.out))
        with open(self.out, "w") as handle:
            handle.write("my own page")
        code, _, err = self.run_build([])
        self.assertEqual(code, 1)
        self.assertTrue(os.path.exists(self.out))
        self.assertIn("Do not deploy", err)


class Warnings(Case):
    def test_p0_names_split_across_lines_are_found(self):
        self.page(indi(1, "Jane /Doe/", *YOUNG), indi(2, "Al /Doe/", *DEAD, "1 NOTE He leaves Jane", "2 CONT Doe."))
        self.assertRegex(self.said, r"Al Doe \(I2\).*names Jane Doe")

    def test_nicknames_on_file_are_found(self):
        self.page(indi(1, "Jane /Doe/", *YOUNG), indi(2, "Al /Doe/", *DEAD, "1 NOTE Uncle of Marknick."))
        self.assertRegex(self.said, r"Al Doe \(I2\).*names Jane Doe")

    def test_dead_people_hidden_by_mistake_are_listed(self):
        page = self.page(indi(1, "Old /Doe/", "1 BIRT", "2 DATE 1925"), indi(2, "New /Doe/", "1 BIRT", "2 DATE 1999"), indi(3, "Shy /Doe/", "1 RESN privacy", "1 BIRT", "2 DATE 1925"))
        self.assertIn("Old Doe (I1)", self.said)
        self.assertNotIn("New Doe", self.said)
        self.assertNotIn("Shy Doe", self.said)
        self.assertIn("has names in it", self.said)
        self.assertNotIn("1925", page)

    def test_undated_ancestors_are_listed(self):
        self.page(indi(1, "Son /Doe/", "1 BIRT", "2 DATE 1925", "1 DEAT", "2 DATE 1999"), indi(2, "Ma /Doe/"), indi(3, "Grandpa /Doe/"), indi(4, "Kid /Doe/", *YOUNG), indi(5, "Mum /Doe/"),
                  fam(1, "1 WIFE @I2@", "1 CHIL @I1@"), fam(2, "1 HUSB @I3@", "1 CHIL @I2@"), fam(3, "1 HUSB @I1@", "1 WIFE @I5@", "1 CHIL @I4@"))
        for name in ("Ma Doe (I2)", "Grandpa Doe (I3)"):
            self.assertIn("  " + name, self.said)
        for name in ("Kid Doe (I4)", "Mum Doe (I5)"):
            self.assertNotIn("  " + name, self.said)

    def test_nothing_after_an_option(self):
        code, said, err = self.run_build(indi(1, "Kim /Lee/", *DEAD), "--title")
        self.assertEqual(code, 1)
        self.assertIn("There is nothing after --title.", err)

    def test_two_people_with_one_name(self):
        lines = ["0 @AB-1@ INDI", "1 NAME Al /Lee/", *DEAD, "0 @AB-2@ INDI", "1 NAME Al /Lee/", *DEAD]
        story = {"title": "T", "text": "x", "known_from": "record"}
        code, _, err = self.run_build(lines, stories=[{"person": "Al Lee", **story}])
        self.assertIn("Use an id instead: AB-1 (born 1850), AB-2 (born 1850).", err)
        self.page(lines, stories=[{"person": "AB-2", **story}])
        self.assertIn("stories", self.people["x2"])

    def test_a_name_with_a_space_and_no_quotes(self):
        code, said, err = self.run_build(indi(1, "Kim /Lee/", *DEAD), "Family", "Tree.ged")
        self.assertEqual(code, 1)
        self.assertIn("put quotes around", err)
        self.assertNotIn("usage:", err)

    def test_one_person_under_two_ids_is_flagged(self):
        self.page(indi(1, "Kim /Lee/", "1 RESN privacy", "1 ALIA @I2@"), indi(2, "K /Lee/", *DEAD))
        self.assertRegex(self.said, r"Kim Lee \(I1\).*I2")


class NamesOut(Case):
    """P1: a copy that is safe to show an AI service."""

    def test_p1_names_out_living(self):
        young = ["1 BIRT", "2 DATE 1999", "1 FAMC @F1@"]
        page = self.page(indi(1, "Markus /Markson/", *young), indi(2, "Pa /Markson/", *DEAD, "1 NOTE Father of Markus", "2 CONT Markson."), indi(3, "Quillon /Markson/", *young),
                         fam(1, "1 HUSB @I2@", "1 CHIL @I1@", "1 CHIL @I3@"), args=("--names-out-living",),
                         stories=[{"person": "I2", "title": "T", "text": "He taught markus  markson.", "known_from": "record"}, {"person": "I1", "title": "MARKTITLE", "text": "x", "known_from": "record"}])
        self.assertEqual([self.people[i]["name"] for i in ("I1", "I2", "I3")], ["Private 1", "Pa Markson", "Private 2"])
        for text in (page, self.said):
            self.assertNotRegex(text, r"(?i)markus|quillon|marktitle")
        for gone in ("Father of", "He taught"):
            self.assertNotIn(gone, page)
        self.assertNotIn("Markson family museum", page)
        code, said, err = self.run_build(indi(1, "Markus /Markson/", *young), "--names-out-living", "--center", "Mark Markson")
        self.assertEqual(code, 1)
        self.assertNotIn("Markus", said + err)

    def test_p1_docs_tell_the_truth_about_ai(self):
        for name in ("README.md", "docs/RESEARCH.md", "docs/PROMPTS.md"):
            with open(os.path.join(ROOT, name), encoding="utf-8") as handle:
                text = re.sub(r"\s+", " ", handle.read())
            with self.subTest(name):
                self.assertIn("--names-out-living", text)
                self.assertRegex(text, r"still (has|holds) living people's names, parents and partners")
                self.assertNotIn("those details are gone", text)


class SecondReview(Case):
    """Everything the second round of reviews found."""

    def test_p0_a_restricted_person_keeps_no_restricted_name_or_link(self):
        lines = [indi(1, "MARKZ /MARKSUR/", "2 RESN PRIVACY", "1 RESN CONFIDENTIAL", "1 FAMC @F1@", "2 RESN PRIVACY"), indi(2, "Pa /Lee/", *DEAD), fam(1, "1 HUSB @I2@", "1 CHIL @I1@")]
        for args in ((), ("--show-living",)):
            self.hidden(*lines, args=args)
            self.assertEqual(self.people["I1"], {"id": "I1", "name": "Name not known", "private": True})

    def test_p0_dates_that_cannot_be_are_not_evidence(self):
        for date in ("0000", "0000-00-00", "2023-99-99", "99/99/2020", "1 MAY 1800", "9 MAY 1999", "APR 1999", "29 FEB 2023", "BET 2090 AND 2020", "BET 3 MAY 2020 AND 1 MAY 2020"):
            with self.subTest(date):
                self.hidden(indi(1, "Kim /Lee/", "1 BIRT", "2 DATE 10 MAY 1999", "1 DEAT", "2 DATE " + date, "1 NOTE MARKNOTE"))
        for date in ("0000", "0000-00-00", "1850-99-99"):
            self.hidden(indi(1, "Kim /Lee/", "1 BIRT", "2 DATE " + date, "1 NOTE MARKNOTE"))

        for date in ("10 MAY 1999", "JUN 1999", "2000", "ABT 2012", "29 FEB 2020"):
            self.page(indi(1, "Kim /Lee/", "1 BIRT", "2 DATE 10 MAY 1999", "1 DEAT", "2 DATE " + date))
            self.assertNotIn("private", self.people["I1"], date)

    def test_p0_a_death_must_fit_the_birth_and_today(self):
        for birth, death in (("ABT 1999", "1800"), ("10 MAY 1999", "BEF 10 MAY 1999"), ("10 MAY 1999", "01/01/1999"), ("1999", "31/12/2098"), ("1999", "2000 BC"), ("1999", "2000/2099"),
                             ("1999", "2000/99"), ("BET 1995 AND 2000", "1994"), ("1999", "BET 2010 AND 2098"), ("1999", "TO 1998"), ("12/03/1999", "1 MAR 1999"), ("FROM 1999", "1998"), ("AFT 1999", "1998"), ("1999", "INT 2001 (or 2090)"), ("(born 1990)", "1850"), ("30 FEB 1990", "1850"), ("BET 1995 AND 1990", "1850"), ("INT 1990 (about)", "1850"), ("CAL 1990", "1950")):
            with self.subTest(birth=birth, death=death):
                self.hidden(indi(1, "Kim /Lee/", "1 BIRT", "2 DATE " + birth, "1 DEAT", "2 DATE " + death, "1 NOTE MARKNOTE"))
        self.hidden(indi(1, "Kim /Lee/", *YOUNG, "1 DEAT", "2 DATE 2001", "3 PHRASE or 2090", "1 NOTE MARKNOTE"))
        for birth, death in (("ABT 1980", "1995"), ("10 MAY 1999", "BEF 2005"), ("10 MAY 1999", "12/06/1999"), ("BEF 1950", "1951"), ("1650", "11 FEB 1731/32"), ("1999", "BET 2001 AND 2003")):
            with self.subTest(birth=birth, death=death):
                self.page(indi(1, "Kim /Lee/", "1 BIRT", "2 DATE " + birth, "1 DEAT", "2 DATE " + death))
                self.assertNotIn("private", self.people["I1"])

    def test_p1_a_place_named_living_is_not_a_sign_of_life(self):
        for more in (["1 BURI", "2 PLAC Living Waters Memorial Park, Ohio"], ["1 BURI", "2 ADDR Living Hope"], ["1 DEAT", "2 CAUS Stroke while living alone"]):
            self.page(indi(1, "Kim /Lee/", "1 BIRT", "2 DATE 1950", "1 DEAT", "2 DATE 3 MAR 2010", *more))
            self.assertNotIn("private", self.people["I1"])
        for place in ("Living", "(alive)"):
            self.hidden(indi(1, "Kim /Lee/", *YOUNG, "1 DEAT Y", "2 PLAC " + place))

    def test_old_leap_days_are_real(self):
        for date in ("29 FEB 1719/20", "@#DJULIAN@ 29 FEB 1900", "29 FEB 2020"):
            self.page(indi(1, "Kim /Lee/", "1 DEAT", "2 DATE " + date))
            self.assertNotIn("private", self.people["I1"], date)

    def test_p0_a_date_in_doubt_is_private_and_listed(self):
        for birth, death in (("ABT 1999", "1995"), ("BEF 1950", "1940"), ("1950", "1950"), ("10 MAY 1999", "MAY 1999"), ("AFT 10 MAY 1999", "10 MAY 1999"), ("2 JAN 2010", "ABT 1 JAN 2000"),
                             ("1960", "BET 30 DEC 2026 AND DEC 2026"), ("1960", "ABT 2025"), ("1960", "2099")):
            with self.subTest(birth=birth, death=death):
                self.hidden(indi(1, "Kim /Lee/", "1 BIRT", "2 DATE " + birth, "1 DEAT", "2 DATE " + death, "1 NOTE MARKNOTE"))
                self.assertIn("  Kim Lee (I1)", self.said)
        self.page(indi(1, "Kim /Lee/", "1 BIRT", "2 DATE 1950", "1 DEAT Y", "2 DATE 1950"))
        self.assertNotIn("private", self.people["I1"], "a yes settles it")
        self.hidden(indi(1, "Kim /Lee/", *YOUNG, "1 DEAT Y", "2 DATE AFT 2099"))
        self.hidden(indi(1, "Kim /Lee/", "1 DEAT", "2 DATE @#DGREGORIAN@ 29 FEB 1900", "1 NOTE MARKNOTE"))

    def test_p0_an_unreadable_date_on_a_relative_stops_the_guess(self):
        kid = indi(2, "Kid /Lee/", "1 BIRT", "2 DATE 1900")
        self.hidden(indi(1, "Ma /Lee/", "1 NOTE MARKNOTE"), kid, indi(3, "Pa /Lee/", "1 BIRT", "2 DATE (unknown)", "1 NOTE MARKNOTE"), fam(1, "1 WIFE @I1@", "1 HUSB @I3@", "1 CHIL @I2@"))
        self.hidden(indi(1, "Ma /Lee/", "1 DEAT", "2 NOTE Still living as of December 2026.", "1 NOTE MARKNOTE"), kid, fam(1, "1 WIFE @I1@", "1 CHIL @I2@"))

    def test_p1_words_about_living_places_and_children(self):
        for note in ("Died in assisted living", "Survived by living son"):
            self.page(indi(1, "Kim /Lee/", "1 BIRT", "2 DATE 1950", "1 DEAT", "2 DATE 2010", "2 NOTE " + note))
            self.assertNotIn("private", self.people["I1"])
        for more in (["2 NOTE Living Waters Cemetery"], ["2 NOTE No living children"], ["2 CEME Living Waters Cemetery"], ["1 BURI Living Waters Cemetery"]):
            self.page(indi(1, "Kim /Lee/", "1 BIRT", "2 DATE 1950", "1 DEAT", "2 DATE 2010", *more))
            self.assertNotIn("private", self.people["I1"], more)
        for line in ("PLAC Still living", "PLAC N/A - living", "PLAC Not deceased", "CAUS not dead", "PLAC still alive", "NOTE Living in 2024", "NOTE She is still living.", "PLAC Still living in Texas", "NOTE still living, details withheld"):
            self.hidden(indi(1, "Kim /Lee/", *YOUNG, "1 DEAT Y", "2 DATE 2020", "2 " + line))

    def test_p1_a_year_beside_a_death_date(self):
        for birth, death in ((["2 DATE 1941"], ["2 DATE 3 MAR 2001", "3 PHRASE Cemetery survey of 2015"]), (["2 DATE 1941"], ["2 DATE INT 2001 (aged 60, born 1941)"]),
                             (["2 DATE 1842"], ["2 DATE INT 3 MAR 1901 (gravestone photo 2015)"])):
            self.page(indi(1, "Kim /Lee/", "1 BIRT", *birth, "1 DEAT", *death))
            self.assertNotIn("private", self.people["I1"])
        doubt = indi(1, "Kim /Lee/", "1 BIRT", "2 DATE INT 1942 (gravestone photo 2015)", "1 DEAT%s", "2 DATE 2001")
        self.page([line.replace("%s", "") for line in doubt])
        self.assertIn("  Kim Lee (I1)", self.said)
        self.page([line.replace("%s", " Y") for line in doubt])
        self.assertNotIn("private", self.people["I1"], "a yes settles it")

    def test_p0_a_year_in_the_phrase_of_an_unreadable_birth(self):
        for birth in (["2 DATE (unknown)", "3 PHRASE born 1990"], ["2 DATE @#DHEBREW@ 5 TSH 5751", "3 PHRASE 1990"], ["2 DATE unreadable 1850", "3 PHRASE or 1990"]):
            self.hidden(indi(1, "Kim /Lee/", "1 BIRT", *birth, "1 DEAT", "2 DATE 1901", "1 NOTE MARKNOTE"))

    def test_p0_words_that_take_away_a_birth_limit(self):
        for birth in (["2 DATE INT 1900 (after 1900)"], ["2 DATE 1900", "3 PHRASE After 1900"], ["2 DATE 1900", "3 PHRASE 1900 or later"], ["2 DATE 1900", "3 PHRASE not before 1900"],
                      *(["2 DATE 1900", "3 PHRASE " + words] for words in ("later than 1900", "1900+", "post 1900", "from 1900 on", "1900 at the earliest"))):
            for more in ([], ["1 DEAT", "2 DATE 1950"]):
                self.hidden(indi(1, "Kim /Lee/", "1 BIRT", *birth, *more, "1 NOTE MARKNOTE"))
        self.page(indi(1, "Kim /Lee/", "1 BIRT", "2 DATE 1850", "3 PHRASE from the parish register, after a search"))
        self.assertNotIn("private", self.people["I1"])

    def test_p0_living_in_one_line_of_a_note(self):
        burial = ["1 BURI", "2 DATE 2020"]
        for note in (["2 NOTE Still living", "3 CONT Reserved plot."], ["2 NOTE Reserved plot. Still living."], ["2 NOTE Reserved plot", "3 CONT Living"],
                     ["2 NOTE Living as of Jan. 2024"], ["2 NOTE Reserved plot", "3 CONT Living as of Jan. 2024"]):
            self.hidden(indi(1, "Kim /Lee/", *burial, *note, "1 NOTE MARKNOTE"))
        self.hidden(indi(1, "Kim /Lee/", *burial, "2 NOTE @N1@", "1 NOTE MARKNOTE") + ["0 @N1@ NOTE Still living", "1 CONT Reserved plot."])

    def test_p1_a_long_note_does_not_stop_the_build(self):
        note = "Living " + " ".join("in %d" % year for year in range(1900, 1960)) + " with x-y"
        started = time.monotonic()
        self.page(indi(1, "Kim /Lee/", "1 DEAT Y", "2 NOTE " + note))
        self.assertLess(time.monotonic() - started, 5)

    def test_p0_a_birth_in_another_calendar(self):
        for date in ("@#DHEBREW@ 5 TSH 5751", "HEBREW 5 TSH 5751", "@#DROMAN@ 5", "@#DHEBREW@ AFT 5600"):
            self.hidden(indi(1, "Kim /Lee/", "1 BIRT", "2 DATE " + date, "1 DEAT", "2 DATE 1900", "1 NOTE MARKNOTE"))
        for date, death in (("@#DHEBREW@ 5 TSH 5701", "2001"), ("@#DFRENCH R@ 3 VEND 5", "1850")):
            self.page(indi(1, "Kim /Lee/", "1 BIRT", "2 DATE " + date, "1 DEAT", "2 DATE " + death))
            self.assertNotIn("private", self.people["I1"], date)

    def test_an_old_birth_in_another_calendar_is_listed(self):
        for date, listed in (("@#DHEBREW@ 5 TSH 5600", True), ("@#DFRENCH R@ 12 VEND 8", True), ("@#DHEBREW@ 5 TSH 5751", False)):
            self.page(indi(1, "Kim /Lee/", "1 BIRT", "2 DATE " + date))
            self.assertIn("private", self.people["I1"])
            self.assertEqual("  Kim Lee (I1)" in self.said, listed, date)

    def test_p0_any_mention_of_living_leaves_a_doubt(self):
        for note in ("Reserved plot. Living as of Jan. 2024", "Living as of Jan. 2024. Reserved plot.", "Pre-need plot. Living in Jan. 2024.", "Living as of 2024-01-05",
                     "Living as of 2024 per daughter", "Reserved plot, still living", "Kim is still living", "Living, Texas", "Reserved plot, living with daughter", "living alone", "Living spouse, name on shared stone", "Living daughter", "Living relative",
                     "Now in assisted living", "Has living will and prepaid plot", "Plot bought, not yet deceased", "Not yet dead", "now lives alone in Ohio", "Plot bought early (Kim lives in Ohio)", "alive and well"):
            for lines in (["2 NOTE " + note], ["2 NOTE Plot 7", "3 CONT " + note], ["2 PLAC " + note]):
                self.hidden(indi(1, "Kim /Lee/", *YOUNG, "1 BURI", "2 DATE 2020", *lines))
                self.assertIn("  Kim Lee (I1)", self.said, note)
        self.hidden(indi(1, "Kim /Lee/", *YOUNG, "1 DEAT", "2 DATE 2020", "1 BURI", "2 NOTE @N1@") + ["0 @N1@ NOTE Kim is still living"])
        self.page(indi(1, "Kim /Lee/", "1 BIRT", "2 DATE 1950", "1 DEAT Y", "2 DATE 2010", "2 NOTE She was living in Ohio when she died."))
        self.assertNotIn("private", self.people["I1"], "a yes settles it")

    def test_p0_two_answers_for_a_death(self):
        for death in (["2 DATE 2001", "3 PHRASE 1901 or 2001"], ["2 DATE INT 2001 (1901 or 2001)"]):
            self.hidden(indi(1, "Kim /Lee/", *YOUNG, "1 DEAT", *death, "1 NOTE MARKNOTE"))

    def test_p0_a_restricted_baptism_still_counts(self):
        self.hidden(indi(1, "Kim /Lee/", "1 BAPM", "2 DATE 1999", "2 RESN privacy", "1 DEAT", "2 DATE 1900", "1 NOTE MARKNOTE"))

    def test_the_later_half_of_a_dual_year_counts(self):
        year = datetime.date.today().year - gedcom.AGE_LIMIT
        for form in ("%d/%02d" % (year - 1, year % 100), "%d/%d" % (year - 1, year)):
            self.hidden(indi(1, "Kim /Lee/", "1 BIRT", "2 DATE " + form, "1 NOTE MARKNOTE"))

    def test_a_death_before_christ_needs_a_yes(self):
        for line, shown in (("1 DEAT", False), ("1 DEAT Y", True)):
            self.page(indi(1, "Kim /Lee/", line, "2 DATE 44 BC"))
            self.assertEqual("private" not in self.people["I1"], shown)

    def test_a_bare_death_line_is_listed_and_a_baptism_counts(self):
        self.page(indi(1, "Kim /Lee/", "1 BIRT", "2 DATE 1950", "1 DEAT"))
        self.assertIn("  Kim Lee (I1)", self.said)
        self.hidden(indi(1, "Kim /Lee/", "1 BAPM", "2 DATE 1999", "1 DEAT", "2 DATE 1800", "1 NOTE MARKNOTE"))

    def test_p0_two_flags_that_disagree_stop_the_build(self):
        code, _, err = self.run_build(indi(1, "Kim /Lee/", *YOUNG), "--show-living", "--names-out-living")
        self.assertEqual(code, 1)
        self.assertIn("opposite things", err)

    def test_p1_a_story_cannot_hang_on_an_id_that_may_change(self):
        code, _, err = self.run_build(["0 @ABC@ INDI", "1 NAME One /Lee/", *DEAD], stories=[{"person": "@x1@", "title": "T", "text": "x", "known_from": "record"}])
        self.assertEqual(code, 1)
        self.assertIn("@ABC@", err)
        code, _, _ = self.run_build(["0 @ABC@ INDI", "1 NAME One /Lee/", *DEAD], stories=[{"person": "x1", "title": "T", "text": "x", "known_from": "record"}])
        self.assertEqual(code, 1)

    def test_p0_a_word_for_alive_beats_an_old_child(self):
        for death in (["2 NOTE Living"], ["2 DATE (unknown)"], ["2 DATE 1 MAY 2099"]):
            self.hidden(indi(1, "Ma /Lee/", "1 DEAT", *death, "1 NOTE MARKNOTE"), indi(2, "Kid /Lee/", "1 BIRT", "2 DATE 1780"), fam(1, "1 WIFE @I1@", "1 CHIL @I2@"))
        self.hidden(indi(1, "Ma /Lee/", "1 DEAT", "2 DATE", "3 PHRASE Living", "1 NOTE MARKNOTE"), indi(2, "Kid /Lee/", "1 BIRT", "2 DATE 1780"), fam(1, "1 WIFE @I1@", "1 CHIL @I2@"))

    def test_p1_given_ids_never_clash_with_ids_in_the_file(self):
        self.page(["0 @ABC@ INDI", "1 NAME One /Lee/", *DEAD, "0 @x1@ INDI", "1 NAME Two /Lee/", *DEAD], args=("--center", "@x1@"),
                  stories=[{"person": "x1", "title": "T", "text": "Of two", "known_from": "record"}])
        self.assertEqual([p["name"] for p in self.people.values() if p.get("stories")], ["Two Lee"])

    def test_p1_show_living_does_not_call_anyone_dead(self):
        self.page(indi(1, "Kim /Lee/", *YOUNG, "1 DEAT", "2 PLAC Unknown", "1 BURI", "2 PLAC Hill"), args=("--show-living",))
        self.assertEqual([e["tag"] for e in self.people["I1"]["events"]], ["BIRT"])

    def test_p0_a_place_is_not_a_death(self):
        for place in ("Not applicable", "Unbekannt", "Inconnu", "Unknown, USA", "Hill Cemetery"):
            self.hidden(indi(1, "Kim /Lee/", *YOUNG, "1 DEAT", "2 PLAC " + place, "1 NOTE MARKNOTE"))
            self.assertIn("Kim Lee (I1)", self.said)
        self.hidden(indi(1, "Kim /Lee/", *YOUNG, "1 BURI N", "2 DATE 2001", "2 PLAC Elm Cemetery", "1 NOTE MARKNOTE"))

    def test_p0_old_relatives_and_facts_do_not_make_a_person_old(self):
        for own in (["1 DEAT", "2 DATE", "3 PHRASE Living"], ["1 PROP Farm", "2 DATE 1890"], []):
            self.hidden(indi(1, "Kim /Lee/", *own, "1 NOTE MARKNOTE"), indi(2, "Pa /Lee/", "1 BIRT", "2 DATE 1800"), fam(1, "1 HUSB @I2@", "1 CHIL @I1@"))
        self.hidden(indi(1, "Kim /Lee/", "1 BIRT", "2 DATE 1880", "1 RESI MARKHOME", "2 DATE", "3 PHRASE 2024"))

    def test_p0_a_family_named_only_in_a_birth_or_adoption(self):
        for event in ("BIRT", "ADOP"):
            for note in ("0 @N1@ NOTE MARKNOTE", "0 @N1@ SNOTE MARKNOTE"):
                tag = note.split()[2]
                self.hidden([note, "0 @S1@ SOUR", "1 TITL MARKBOOK"], indi(1, "Kim /Lee/", "1 %s" % event, "2 FAMC @F1@"),
                            indi(2, "Pa /Lee/", *DEAD, "1 %s @N1@" % tag, "1 SOUR @S1@"), fam(1, "1 HUSB @I2@", "1 %s @N1@" % tag, "1 SOUR @S1@"))

    def test_p0_a_held_back_source_keeps_its_page_quote_and_link(self):
        cite = ["1 SOUR @S1@", "2 PAGE MARKPAGE", "2 DATA", "3 TEXT MARKQUOTE", "2 WWW https://example.com/MARKLINK"]
        self.hidden(["0 @S1@ SOUR", "1 TITL MARKBOOK"], indi(1, "Kim /Lee/", *YOUNG, *cite), indi(2, "Pa /Lee/", *DEAD, *cite))
        self.assertEqual(self.people["I2"]["sources"], [{"title": "Source kept private"}])
        self.hidden(["0 @S1@ SOUR", "1 TITL MARKBOOK"], indi(2, "Pa /Lee/", *DEAD, *cite, "1 EVEN x", "2 RESN privacy", "2 SOUR @S1@"))

    def test_p0_names_out_holds_no_typed_text(self):
        for name, said in (("Zo\u00eb /Tr\u00e9mont/", "Zoe Tremont"), ("\u674e /\u660e/", "\u674e\u660e"), ("Kim /Qtest/", "https://example.com/Kim%20Qtest"), ("Kim /Qtest/", "Kim")):
            story = [{"person": "I2", "title": said, "text": said, "known_from": "record", "sources": [said]}]
            lines = [["0 @S1@ SOUR", "1 TITL " + said], indi(1, name, *YOUNG),
                     indi(2, "Pa /Lee/", "1 NAME Pop /Lee/", "2 NICK " + said, "1 DEAT Y", "2 PLAC MARKTOWN", "1 BIRT", "2 DATE 1850", "3 PHRASE " + said, "1 OCCU " + said, "1 EVEN " + said, "2 TYPE " + said,
                          "1 NOTE " + said, "1 SOUR @S1@", "2 PAGE " + said, "1 RESI", "2 PLAC Farm of " + said.replace("Kim", "Kim Qtest", 1) + ""),
                     fam(1, "1 HUSB @I2@", "1 MARR " + said, "2 NOTE " + said)]
            page = self.page(*lines, args=("--names-out-living", "--center", "I2"), stories=story)
            self.assertNotIn(said, page.split('id="data">')[1].split("</script>")[0])
            self.assertNotIn(said, self.said)
            self.assertIn("MARKTOWN", page, "a plain place stays")

    def test_p0_names_out_title_and_ids(self):
        lines = ["0 @KIM1999@ INDI", "1 NAME Kim /Qtest/", *YOUNG]
        for title in ("Kim Qtest Family", "The KIM-QTEST book", "kimqtest"):
            code, said, err = self.run_build(lines, "--names-out-living", "--title", title)
            self.assertEqual(code, 1)
            self.assertNotRegex(said + err, r"(?i)kim")
        page = self.page(lines, args=("--names-out-living", "--center", "Kim Qtest"))
        self.assertNotRegex(page + self.said, r"KIM1999|Kim")
        code, said, err = self.run_build(lines + lines, "--names-out-living")
        self.assertNotIn("KIM", said + err)

    def test_p1_married_names_and_short_forms_are_found(self):
        for own, home, text in ((["2 _MARNM Smith"], [], "Jane Smith"), (["2 _MARNM Jane Smith"], [], "Jane Smith"), (["2 _AKA Dolly"], [], "Dolly"),
                                ([], ["1 HUSB @I3@"], "Jane Smith"), ([], [], "Jane Doe"), ([], [], "Doe, Jane Marie")):
            with self.subTest(text=text, own=own):
                self.page(["0 @I1@ INDI", "1 NAME Jane Marie /Doe/", *own, *YOUNG], indi(2, "Al /Doe/", *DEAD, "1 NOTE Lived with " + text + " after 2010."),
                          indi(3, "Ed /Smith/", *DEAD), fam(1, *home, "1 WIFE @I1@"))
                self.assertRegex(self.said, r"Al Doe \(I2\)\. It names Jane Marie Doe")

    def test_letters_with_a_stroke_and_the_default_title(self):
        self.page(indi(1, "\u0141ucja /\u017bak/", *YOUNG), indi(2, "Al /Doe/", *DEAD, "1 NOTE Aunt of Lucja Zak"))
        self.assertIn("Check the text for Al Doe", self.said)
        page = self.page(indi(1, "/Tremont/", *YOUNG), indi(2, "Al /Tremont/", *DEAD), args=("--names-out-living", "--center", "I2"))
        self.assertIn("<title>Our family museum", page)

    def test_p0_a_wedding_past_a_hundred_puts_an_old_birth_in_doubt(self):
        self.hidden(indi(1, "Kim /Lee/", "1 BIRT", "2 DATE 1900", "1 NOTE MARKNOTE"), indi(2, "Al /Lee/", *DEAD), fam(1, "1 HUSB @I2@", "1 WIFE @I1@", "1 MARR", "2 DATE 2008"))

    def test_p1_a_step_parent_of_a_private_person_is_left_out(self):
        self.page(indi(1, "Kid /Lee/", *YOUNG), indi(2, "Pa /Lee/", *DEAD), indi(3, "Step /Roe/", *DEAD),
                  fam(1, "1 HUSB @I2@", "1 CHIL @I1@"), fam(2, "1 HUSB @I3@", "1 CHIL @I1@", "2 _FREL Step"))
        self.assertEqual(self.people["I1"]["parents"], [{"id": "I2"}])
        self.assertIn("other parent was left out for Kid Lee (I1),", self.said)

    def test_p1_the_day_a_record_was_found_is_not_a_sign_of_life(self):
        self.page(indi(1, "Ma /Lee/", "1 SOUR Book", "2 DATA", "3 DATE 5 JAN 2015", "1 NOTE Found 2015", "1 OBJE", "2 _POSITION 1950 20"),
                  indi(2, "Kid /Lee/", "1 BIRT", "2 DATE 1760"), fam(1, "1 WIFE @I1@", "1 CHIL @I2@"))
        self.assertNotIn("private", self.people["I1"])

    def test_p1_a_yes_burial_reaches_the_page(self):
        for tag in ("BURI", "CREM"):
            self.page(indi(1, "Kim /Lee/", "1 BIRT", "2 DATE 1954", "1 %s Y" % tag))
            self.assertIn(tag, [event["tag"] for event in self.people["I1"]["events"]])


class Readme(unittest.TestCase):
    def read(self, name):
        with open(os.path.join(ROOT, name), encoding="utf-8") as handle:
            return handle.read()

    def test_p1_setup_steps(self):
        text = self.read("README.md")
        for words in ("can't open file", "drag", "Node](https://nodejs.org/) 22.19", "team name", "Emails ending in", "Bypass", "straight quotes", "Terminal"):
            self.assertIn(words, text)
        self.assertNotIn("Node 20", text + self.read("test.sh"))

    def test_every_refusal_reason_is_in_the_table(self):
        gate = self.read("worker/index.mjs")
        reasons = set(re.findall(r'return "(\w+)"', gate)) | set(re.findall(r'why = "(\w+)"', gate))
        self.assertGreater(len(reasons), 8)
        for reason in reasons:
            self.assertIn("| `%s` |" % reason, self.read("docs/REFUSED.md"))

    def test_git_ignores_family_files(self):
        import fnmatch
        rules = [r.strip() for r in self.read(".gitignore").splitlines() if r.strip() and not r.startswith("#")]

        def ignored(path):
            state = False
            for rule in rules:
                keep = rule.startswith("!")
                bare = rule.lstrip("!").rstrip("/")
                if fnmatch.fnmatchcase(path if "/" in bare else os.path.basename(path), bare) or path.split("/")[0] == bare:
                    state = not keep
            return state
        for path in ("tree.ged", "Tree.Ged", "a/TREE.GED", "x.GDZ", "x.gdz", "export.Zip", "museum.html", "Museum.HTM", "dist/index.html", "private/a.txt", "worker/wrangler.json"):
            self.assertTrue(ignored(path), path)
        for path in ("page/index.html", "sample/family.ged", "sample/stories.json", "build.py", "worker/wrangler.example.json"):
            self.assertFalse(ignored(path), path)


if __name__ == "__main__":
    unittest.main()
