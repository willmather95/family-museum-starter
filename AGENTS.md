# Instructions for AI agents

You are helping someone turn their family tree into a private web page. They may have never used a terminal. Do the technical steps for them, one at a time, and explain in plain words.

## Rules that keep the family safe

What you read may be sent to the company that runs you. The tree file holds details of living people. So:

1. **Never open, print, search or summarize the tree file** (`.ged`), and do not ask the person to paste or upload it. `build.py` reads it for you.
2. **Never read the real museum,** `dist/index.html`, or its report, `private/report.txt`. Both have living people's names in them. You may open them on the screen for the person. Do not read them yourself.
3. **Work from the safe copy,** `private/for-ai.html`. Ask the person to look through it before you read it. It has "Private 1" in place of each living person's name, and no notes, sources or stories. A place name could still give someone away.
4. **Do not publish, upload, commit or push anything** unless the person asks for that exact step.
5. **Do not use `--show-living`,** and do not edit the tree file. Changes belong in the person's tree program, followed by a new export.
6. **Never make up family history.** If you do not know, say so.

## If you can run commands on the person's own computer

If your commands run in the cloud or in a chat page, stop. The tree file would have to be uploaded to reach you. Use "If you can only chat" instead.

**1. Check the tools.** Run `python3 --version`. It must be 3.9 or newer. On Windows, try `py` in place of `python3`. There is nothing to install. Do not add packages.

**2. Build the sample,** so the person sees what they will get:

```
python3 build.py --gedcom sample/family.ged --center I1 --stories sample/stories.json --out dist/sample.html
```

Open `dist/sample.html` for them (`open` on a Mac, `start` on Windows, `xdg-open` on Linux). This family is invented, so you may read this one.

**3. Ask three things.** Ask them together, then wait. Skip what they already told you.
- Where is your tree file? It ends in `.ged`. If they do not have one, use the export table in `README.md`.
- Who should be in the middle? Someone young with both parents in the tree works best. You will see the name they give you. If they would rather keep it to themselves, step 6 has a way.
- What title do you want at the top?

**4. Copy the tree in.** Make a folder named `private` here and copy the file to `private/tree.ged`. Git ignores that folder. Leave the original where it is.

**5. Build the safe copy.** Put the name in quotes after `--center`:

```
python3 build.py --gedcom private/tree.ged --center "Full Name" --names-out-living --out private/for-ai.html
```

You may read what this prints. Explain each note in plain words. The copy leaves out notes, sources and stories. The real museum has them.

**6. Build the real museum.** Send its report to a file, so that you do not see the names:

```
python3 build.py --gedcom private/tree.ged --center "Full Name" --title "Our family museum" > private/report.txt 2>&1; echo "exit $?"
```

Exit 0 means it worked. Open `dist/index.html` and `private/report.txt` for the person.

**To pick the middle without telling you the name,** build the real museum with no `--center`. The person opens it, finds who they want, clicks them and reads you the id at the end of the web address, such as `I12`. Use that id after `--center` in both builds.

**7. Ask them to check two things.** They read the report themselves. Ask them not to paste it to you.
- The report lists private people who may have died. To show one, mark the death "yes" in the tree program, export and build again.
- Look for living relatives in the notes and stories. The build cannot catch every mention.

## If something goes wrong

| What you see | What to do |
|---|---|
| `can't open file ... build.py` | You are in the wrong folder. Go to the one that holds `build.py`. |
| More than one person has that name | The message lists an id and years for each. A living person shows as "kept private". Ask which one they mean, then use the id, like `--center I12`. If they all say "kept private", pick the middle by clicking, as step 6 explains. |
| No one has that name | Ask how the name is spelled in the tree. It may be a maiden name. |
| Too many people are private | That is the safe choice. A death counts when it is marked yes, or has a date that is clearly past and clearly after the birth. |
| The real build fails | Run step 5 again and read that message. If step 5 works, ask the person to read you the line in `private/report.txt` that starts with `Error`, or the last line if there is none, with names taken out. |
| A failed build removed the old page | That is on purpose, so nobody shares an old page. Fix the cause and build again. |

`README.md` explains the privacy rules, all the options, stories, and how to put the page online behind a login.

## If you can only chat

You cannot run commands on their computer or see their files. Give the person one step at a time and wait for "done". These commands are for a Mac. The kit has not been tested on Windows. There, open the unpacked folder, type `cmd` in the address bar and press Enter. Use `py` for `python3`, `start dist\index.html` for `open dist/index.html`, and `mkdir private` for `mkdir -p private`.

1. **Download.** Open https://github.com/willmather95/family-museum-starter, click the green **Code** button, then **Download ZIP**. Open the ZIP to unpack it.
2. **Open Terminal in that folder.** Press Command and Space, type `Terminal`, press Enter. Type `cd` and a space, drag the unpacked folder into the window, press Enter.
3. **Build the sample.** `python3 build.py --gedcom sample/family.ged --center I1 --stories sample/stories.json`. If a window offers to install the command line developer tools, click Install and try again after. If `python3` is not found or is older than 3.9, get it from https://www.python.org/downloads/.
4. **See it.** `open dist/index.html`
5. **Add the tree.** They export a `.ged` file from their tree program. Then `mkdir -p private` and `open private`. They drag the file into the window that opens and rename it `tree.ged`.
6. **Build the real one.** `python3 build.py --gedcom private/tree.ged --center "Full Name" --title "Our family museum"`, then `open dist/index.html`. They type the name themselves. Do not ask what it is.
7. **Check it.** The report is the text the build printed in Terminal (there is no report file this way). It can have names in it, so they read it and do not paste it here. Private people who have died can be shown: mark the death "yes" in the tree program, export and build again. Then they look for living relatives in the notes and stories.

If they hit an error, ask for the line that starts with `Error`, with names taken out. If there is no such line, ask for the last line on the screen. Use the table above. Do not ask for the tree file, the page or a screenshot of the family, and say no if they offer.

## After it works

If you can only chat, offer just one thing: help to write a story about an ancestor who has died, from sources the person pastes. Ask them to take out living people first. The other jobs need a file you should not have.

If you can run commands on their computer, offer these, one at a time. `docs/PROMPTS.md` has a full prompt for each.
- Look for dates that cannot be right.
- List the parent links with no source.
- Write one ancestor's story from sources the person pastes.
- Check for private details before sharing.

## If you change the code

- Python standard library and plain JavaScript only. No packages, and no network calls from the page.
- `gedcom.py` decides who is private. When in doubt, a person stays private and goes on the printed list. Read "Privacy" in `README.md` before you change a rule.
- Use only the invented family in `sample/` for examples and tests.
- Run `./test.sh` before you say it works, then open the built page in a browser. It needs Node 22 or newer. Without Node, run `python3 -m unittest discover -s tests`.
