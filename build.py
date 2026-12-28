#!/usr/bin/env python3
"""Build a family museum: one HTML file made from a GEDCOM family tree.

    python3 build.py --gedcom sample/family.ged --center I1

Run python3 build.py --help for every option.
"""
import argparse
import base64
import hashlib
import html
import json
import os
import re
import sys
import tempfile
import unicodedata
import urllib.parse

import gedcom
from gedcom import TreeError

HERE = os.path.dirname(os.path.abspath(__file__))
KNOWN_FROM = ("record", "family memory", "shared tree", "theory")
MARK = '<meta name="generator" content="family-museum-starter">'


LETTERS = str.maketrans({"\u00f8": "o", "\u00e6": "ae", "\u0153": "oe", "\u00df": "ss", "\u0142": "l", "\u0111": "d", "\u00f0": "d",
                         "\u00fe": "th", "\u0131": "i"})


def fold(text):
    """Lower case with accents removed, for comparing names."""
    text = unicodedata.normalize("NFD", text.lower().translate(LETTERS))
    return re.sub(r"\s+", " ", "".join(c for c in text if not unicodedata.combining(c))).strip()


def hide_names(people):
    """Give every private person a number in place of a name."""
    number = 0
    for person in people.values():
        if person.get("private"):
            number += 1
            person["name"] = "Private %d" % number


def tell_apart(person):
    """What sets one person apart from another with the same name. A private person's dates stay out."""
    if person.get("private"):
        return "kept private"
    # The year alone. The rest of a date can hold typed words, and those can name someone who is alive.
    dates = ["%s %d" % (e["label"].lower(), e["date"]["y"]) for e in person.get("events", ())
             if e["tag"] in ("BIRT", "DEAT") and e.get("date") and "_words" not in e["date"] and e["date"].get("y")]
    return ", ".join(dates) or "no dates"


def find_person(people, wanted, what, names=True):
    """Find one person by id (I12 or @I12@) or by full name."""
    bare = str(wanted).strip().strip("@")
    for person in people.values():
        if person["xref"].strip("@") == bare:
            return person["id"]
    if bare in people:
        return bare
    matches = [p for p in people.values() if fold(p["names"][0]) == fold(bare)]
    if len(matches) == 1:
        return matches[0]["id"]
    if matches:
        raise TreeError("%s: %d people have that name. Use an id instead: %s."
                        % (what, len(matches), ", ".join(
                            "%s (%s)" % (m["xref"].strip("@") if names else m["id"], tell_apart(m)) for m in matches)))
    if not names:
        raise TreeError("%s: no one in this tree has that id or full name." % what)
    near = [p for p in people.values() if fold(bare) and fold(bare).split()[-1] in fold(p["name"]).split()]
    hint = " Did you mean: " + "; ".join("%s (%s)" % (p["name"], p["id"]) for p in near[:5]) + "?" if near else ""
    raise TreeError("%s: no one in this tree has the id or full name %s.%s" % (what, bare, hint))


def read_stories(path, people, names=True):
    if not path:
        return []
    try:
        with open(path, encoding="utf-8-sig") as handle:
            data = json.load(handle)
        json.dumps(data, ensure_ascii=False).encode("utf-8")
    except FileNotFoundError:
        raise TreeError("There is no stories file at %s." % path)
    except (ValueError, OSError) as error:
        if "control character" in str(error):
            raise TreeError("Could not read %s: %s. A line ends in the middle of a text. Keep each text on one line, "
                            "and write \\n\\n where a new paragraph starts." % (path, error))
        raise TreeError("Could not read %s: %s. Save it as plain text with straight quotes (\")." % (path, error))
    stories = data.get("stories") if isinstance(data, dict) else None
    if not isinstance(stories, list):
        raise TreeError('%s must look like {"stories": [ ... ]}.' % path)
    out = []
    for number, story in enumerate(stories, 1):
        where = "Story %d in %s" % (number, path)
        if not isinstance(story, dict):
            raise TreeError(where + " is not written as { ... }.")
        for key in ("person", "title", "text", "known_from"):
            if not isinstance(story.get(key), str) or not story[key].strip():
                raise TreeError('%s needs "%s".' % (where, key))
        if story["known_from"] not in KNOWN_FROM:
            raise TreeError('%s: "known_from" must be one of: %s.' % (where, ", ".join(KNOWN_FROM)))
        sources = story.get("sources", [])
        if not isinstance(sources, list) or not all(isinstance(s, str) for s in sources):
            raise TreeError('%s: "sources" must be a list of texts.' % where)
        person = find_person(people, story["person"], where, names)
        if str(story["person"]).strip().strip("@") == person and people[person]["xref"] != "@%s@" % person:
            raise TreeError("%s: the id %s can change when your tree changes. Use the full name, or the id in your tree file%s."
                            % (where, person, ", which is %s" % people[person]["xref"] if names else ""))
        out.append({"person": person, "title": story["title"].strip(),
                    "text": story["text"].strip(), "from": story["known_from"], "sources": sources})
    return out


def each_text(value, change):
    """A copy of value with change() run on every text in it. Keys that start with _ are dropped."""
    if isinstance(value, dict):
        return {k: each_text(v, change) for k, v in value.items() if not k.startswith("_")}
    if isinstance(value, list):
        return [each_text(v, change) for v in value]
    return change(value) if isinstance(value, str) else value


def squeeze(text):
    """Letters and digits only, for finding a name however it is spaced or written in a link."""
    return re.sub(r"[\W_]+", "", fold(urllib.parse.unquote(text)))


def name_finder(people):
    """Return a function that lists the private people whose full name, or other name, is in a text."""
    by_word, whole = {}, []  # by first word, so a big tree stays fast
    for person in people.values():
        if not person.get("private"):
            continue
        for name in person["names"]:
            words = re.findall(r"[^\W_]+", fold(name))
            if not words or name == "Name not known":
                continue
            if not re.search(r"[a-z]", fold(name)):  # Chinese, Greek, Cyrillic and so on may have no spaces
                if len(squeeze(name)) > 1:
                    whole.append((squeeze(name), person))
            elif len(words) > 1 or (len(squeeze(name)) > 2 and name != person["names"][0]):
                by_word.setdefault(words[0], []).append((words, person))

    def find(text):
        words = re.findall(r"[^\W_]+", fold(urllib.parse.unquote(text)))
        found = {}
        for i, word in enumerate(words):
            for name, person in by_word.get(word, ()):
                if words[i:i + len(name)] == name:
                    found[person["id"]] = (person, " ".join(name))
        if whole:
            tight = squeeze(text)
            for name, person in whole:
                if name in tight:
                    found[person["id"]] = (person, name)
        return list(found.values())
    return find


def names_private(title, people):
    """True when a title has the name of a private person in it, with or without spaces."""
    return bool(name_finder(people)(title)) or any(
        squeeze(name) in squeeze(title) for p in people.values() if p.get("private") for name in p["names"] if len(squeeze(name)) > 5)


def bare_events(events, find):
    """Events with nothing in them that someone typed, except a place that names no private person."""
    out = []
    for event in events:
        item = {"tag": event["tag"], "label": event["label"] if event["tag"] not in ("EVEN", "FACT") else "Event"}
        if "date" in event and "_words" not in event["date"]:
            item["date"] = event["date"]
        if event.get("place") and not find(event["place"]):
            item["place"] = event["place"]
        if set(item) - {"tag", "label"} or event["tag"] in ("DEAT", "BURI", "CREM", "MARR", "DIV", "ANUL"):
            out.append(item)
    return out


def make_data(tree, center, title, stories, names_out=False):
    """Put the page together. Private people keep a name and the ids of parents and partners."""
    people = tree["people"]
    warnings, out, told, find = [], [], {}, name_finder(people)
    if names_out:
        if names_private(title, people):
            raise TreeError("The title has the name of a private person in it. Give another --title.")
        warnings.append("Notes, sources, stories, other names and typed descriptions were left out, because they can name living people.")
        stories = []
    for number, story in enumerate(stories, 1):
        if people[story["person"]].get("private"):
            warnings.append("Story %d was left out. %s is private." % (number, people[story["person"]]["name"]))
        else:
            told.setdefault(story["person"], []).append({k: v for k, v in story.items() if k != "person" and v})

    for person in people.values():
        links = {side: [{"id": link["id"]} if person.get("private") else dict(link) for link in person[side]]
                 for side in ("parents", "partners")}
        if person.get("private"):
            item = {"id": person["id"], "name": person["name"], "private": True, **links}
        elif names_out:
            for link in links["partners"]:
                if "events" in link:
                    link["events"] = bare_events(link["events"], find)
            item = {k: person[k] for k in ("id", "name", "sex", "other_parents")}
            item.update(links, events=bare_events(person["events"], find))
        else:
            item = {k: person[k] for k in ("id", "name", "sex", "aka", "events", "notes", "sources", "other_parents")}
            item.update(links, stories=told.get(person["id"], []))
        item = {k: v for k, v in each_text(item, str).items() if v not in ("", [], None)}

        # A note about someone who has died can still name someone who is alive.
        if not names_out:
            named = {}
            each_text({k: v for k, v in item.items() if k not in ("id", "name", "sex")},
                      lambda text: named.update({p["id"]: (p, words) for p, words in find(text)}))
            for other, words in named.values():
                warnings.append('Check the text for %s (%s). It names %s, who is private. Look for "%s".'
                                % (item["name"], item["id"], other["name"], words))
        out.append(item)
    for one, two in tree["twins"]:
        warnings.append("%s (%s) is private, but the tree says %s is the same person. The page shows the details of %s."
                        % (people[one]["name"], one, two, two))
    return {"title": title, "center": center, "people": out}, warnings


def script_json(data):
    """JSON that is safe inside a script tag."""
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    for char in "<>&\u2028\u2029":
        text = text.replace(char, "\\u%04x" % ord(char))
    return text


def read_part(name):
    with open(os.path.join(HERE, "page", name), encoding="utf-8") as handle:
        return handle.read()


def csp_hash(text):
    return "'sha256-%s'" % base64.b64encode(hashlib.sha256(text.encode("utf-8")).digest()).decode()


def make_page(data):
    style = read_part("style.css")
    script = "\n".join(read_part(name) for name in ("kin.js", "tree.js", "app.js"))
    policy = ("default-src 'none'; script-src %s; style-src %s; base-uri 'none'; form-action 'none'"
              % (csp_hash(script), csp_hash(style)))
    parts = {"POLICY": html.escape(policy, quote=False), "TITLE": html.escape(data["title"]),
             "STYLE": style, "DATA": script_json(data), "SCRIPT": script}
    return re.sub(r"\{\{([A-Z]+)\}\}", lambda m: parts[m.group(1)], read_part("index.html"))


def out_path(argv):
    """Where the page goes. Read by hand, so a mistake in another option cannot hide it."""
    out = os.path.join("dist", "index.html")
    for i, word in enumerate(argv):
        if word == "--out" and i + 1 < len(argv):
            out = argv[i + 1]
        elif word.startswith("--out="):
            out = word[len("--out="):]
    return out if out.lower().endswith((".html", ".htm")) else os.path.join(out, "index.html")


def write_page(out, page):
    """Write beside the old page, then swap. The page is never half written."""
    folder = os.path.dirname(os.path.abspath(out))
    fresh = None
    try:
        os.makedirs(folder, exist_ok=True)
        handle, fresh = tempfile.mkstemp(dir=folder, suffix=".tmp")
        with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as file:
            file.write(page)
        os.replace(fresh, out)
    except OSError as error:
        raise TreeError("Could not write %s: %s" % (out, error.strerror))
    finally:
        if fresh and os.path.exists(fresh):
            os.remove(fresh)


def remove_old_page(out):
    """After a failed build, an older page could be put online by mistake. It may hold more than the new one would."""
    if not os.path.isfile(out):
        return
    try:
        with open(out, encoding="utf-8", errors="replace") as handle:
            ours = MARK in handle.read(4000)
        if ours:
            os.remove(out)
            print("The older page at %s was removed, so it cannot be shared by mistake." % out, file=sys.stderr)
            return
    except OSError:
        pass
    print("STOP. An older page is still at %s. Do not deploy or share it. Delete it by hand." % out, file=sys.stderr)


def main(argv=None):
    # A report sent to a file on Windows can use an old alphabet that stops at names like Łukasz.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    argv = sys.argv[1:] if argv is None else argv
    out, done = out_path(argv), False
    try:
        run(argv, out)
        done = True
        return 0
    except TreeError as error:
        print("Error: %s" % error, file=sys.stderr)
        return 1
    except SystemExit as stop:
        done = not stop.code  # --help is not a failed build
        raise
    finally:
        if not done:
            remove_old_page(out)


EXAMPLES = {"--gedcom": '--gedcom "private/my-tree.ged"', "--center": '--center "Full Name"', "--title": '--title "Our family museum"',
            "--stories": "--stories private/stories.json", "--out": "--out dist/index.html"}


class Parser(argparse.ArgumentParser):
    def error(self, message):
        missing = re.match(r"argument (--[a-z-]+): expected one argument", message)
        if missing:
            raise TreeError("There is nothing after %s. Put its value there, like %s." % (missing.group(1), EXAMPLES.get(missing.group(1), "the README shows")))
        raise TreeError(message[:1].upper() + message[1:] + ". Run python3 build.py --help to see how each option is written.")


def run(argv, out):
    parser = Parser(description="Build a family museum page from a GEDCOM file.", allow_abbrev=False)
    parser.add_argument("--gedcom", required=True, help="your family tree file, ending in .ged")
    parser.add_argument("--center", help="the person at the center: an id such as I12, or a full name in quotes")
    parser.add_argument("--title", help="the title at the top of the page")
    parser.add_argument("--stories", help="a stories.json file")
    parser.add_argument("--out", help="the page to write (default: dist/index.html)")
    parser.add_argument("--show-living", action="store_true",
                        help="put dates, places, notes and sources of living people in the page")
    parser.add_argument("--names-out-living", action="store_true",
                        help='write "Private 1", "Private 2" and so on in place of the names of private people')
    options, extra = parser.parse_known_args(argv)
    if extra:
        raise TreeError("These words were not understood: %s. If a file name, a name or a title has a space in it, put "
                        "quotes around all of it, like \"private/my tree.ged\"." % " ".join(extra))
    names = not options.names_out_living
    if options.show_living and not names:
        raise TreeError("--show-living and --names-out-living ask for opposite things. Use one of them.")
    tree = gedcom.read_tree(options.gedcom, options.show_living, names=names)
    people = tree["people"]
    if not names:
        hide_names(people)
    if options.center:
        center = find_person(people, options.center, "--center", names)
    else:
        center = next(iter(people))
        print("No --center given. Using the first person in the file: %s (%s)." % (people[center]["name"], center))
    title = (options.title or "").strip()
    if not title:
        surname = people[center]["surname"] if names or not people[center].get("private") else ""
        title = "The %s family museum" % surname if surname else "Our family museum"
        if not names and names_private(title, people):
            title = "Our family museum"
    stories = read_stories(options.stories, people, names)
    data, warnings = make_data(tree, center, title, stories, not names)
    write_page(out, make_page(data))

    if options.show_living:
        print("WARNING: --show-living is on. Details about living people are in this file.")
    print("Kept private: %d of %d people." % (sum(1 for p in people.values() if p.get("private")), len(people)))
    if tree["check"]:
        print("Private people who may have died: %d. If one has, mark the death yes or give it a date in your tree, and build again:" % len(tree["check"]))
        for key in tree["check"]:
            print("  %s (%s)" % (people[key]["name"], key))
    if tree["left_out"]:
        warnings.append("A step, foster or other parent was left out for %s, because one of the two people is private."
                        % (", ".join("%s (%s)" % (people[key]["name"], key) for key in tree["left_out"][:10])
                           + (" and %d more" % (len(tree["left_out"]) - 10) if len(tree["left_out"]) > 10 else "")))
    for warning in tree["warnings"] + warnings:
        print("Note: " + warning)
    if names and (tree["check"] or warnings):
        print("This list has names in it. It is on your screen only, not in the page.")
    print("Wrote %s (%d KB). Open it in a web browser." % (out, max(1, os.path.getsize(out) // 1024)))


if __name__ == "__main__":
    sys.exit(main())
