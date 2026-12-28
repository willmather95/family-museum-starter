# Family museum starter

Turn your family tree into a private museum your relatives can walk through. You give it a tree file. It gives you one web page.

![The sample museum: a family tree with one leaf for each person and a side for each parent](docs/screenshot.png)

The family in the picture is invented. So is every record in the `sample` folder.

## What you get

- One leaf for each person, with equal room for both sides of the family.
- A page for each person, with their life, relatives, stories and sources.
- A search box.
- **How are we related?** Pick any two people and read one sentence.
- **Walk back.** Step back one generation at a time.
- **On this day.** Births, deaths and marriages by date.
- A mark on the links between people: proven, or not proven. Proven means a source is attached.

The page is one file. It works with no internet connection. It fits a phone and a TV.

It does not hold photos yet.

## The easy way: let your AI set it up

**If your AI can run commands on your computer** (Claude Code, Codex, Gemini CLI, Cursor and others), open it in a new empty folder and paste this. Use the version that runs on your computer, not the one in a web browser.

```
Help me build a private family museum with this kit:
https://github.com/willmather95/family-museum-starter

Download it here. Then read AGENTS.md in it and follow it step by step.
I am not technical, so do the technical parts for me.
Do not open my tree file. Do not publish or upload anything.
```

**If your AI is a chat page** (ChatGPT, Claude, Gemini and others), it can walk you through the steps below. Paste this:

```
Walk me through this kit, one step at a time. I am not technical.
Read this first and follow the part named "If you can only chat":
https://raw.githubusercontent.com/willmather95/family-museum-starter/main/AGENTS.md
```

If it says it can't open links, open that link yourself, copy the page and paste it in.

**Do not upload your tree file or your museum to a chat.** They hold details of living people. The kit builds your museum on your own computer, so the AI never needs them.

## Do it yourself

This kit is free. You need Python 3.9 or newer, which is free too. These steps are for a Mac. It has not been tested on Windows, where you may need to type `py` in place of `python3`.

**1. Download it.** On the project's GitHub page, click the green **Code** button, then **Download ZIP**. Open the ZIP in your Downloads folder to unpack it.

**2. Open Terminal in that folder.** Press Command and Space, type `Terminal` and press Enter. Then type `cd`, a space, drag the unpacked folder into the Terminal window, and press Enter.

If you skip this step, the next one fails with `can't open file ... build.py: [Errno 2] No such file or directory`. Do step 2, then try again.

**3. Build the sample.** Paste this and press Enter:

```
python3 build.py --gedcom sample/family.ged --center I1 --stories sample/stories.json
```

If a window offers to install the command line developer tools, click Install, wait for it to finish and try again. If Terminal says it can't find `python3`, or `python3 --version` shows less than 3.9, get it from [python.org](https://www.python.org/downloads/).

**4. Open it.** Type `open dist/index.html` and press Enter.

## Use your own tree

**1. Export your tree.** You want a GEDCOM file. Its name ends in `.ged`. Most family tree programs can make one.

| Program | Where to look |
|---|---|
| Ancestry | Open the tree, then Tree Settings, then Export tree. Only the owner can export. |
| MyHeritage | Family tree, then Manage trees, then Export to GEDCOM |
| Gramps | Family Trees, then Export, then GEDCOM |

Menus change. If yours looks different, search the program's help for "export GEDCOM".

**2. Put the file in a folder named `private`.** In Terminal, type `mkdir -p private` and press Enter. Then type `open private` and press Enter. Drag your tree file into the window that opens. If you closed Terminal, do step 2 of "Do it yourself" again first. Git, the tool that publishes code, skips this folder.

**3. Build your museum.** Use your own file name. Put the person you want in the middle after `--center`.

```
python3 build.py --gedcom "private/my-tree.ged" --center "Full Name" --title "Our family museum"
```

Keep the quotes. A file name with a space in it needs them.

Pick a young person for the center, one with both parents in the tree. Then both halves of the page fill up.

If two people share that name, the build shows an id and years for each. A living person shows as "kept private". Use the id instead, like `--center I12`.

**4. Read what the build prints.** It says how many people it kept private and lists any text you should check. It also names private people who look like they may have died, so you can mark their death in your tree and build again. That list is on your screen only, but it has names in it. Think before you paste it anywhere.

If a build fails, the older page is removed. That way you can't share an out-of-date page by mistake. Fix the problem and build again.

### All the options

| Option | What it does |
|---|---|
| `--gedcom` | Your tree file. Required. |
| `--center` | The person in the middle: a full name or an id |
| `--title` | The title at the top |
| `--stories` | A file of stories |
| `--out` | Where to write the page. The default is `dist/index.html`. |
| `--show-living` | Puts the details of living people in the page. Anything marked private in your tree still stays out, except the name of a person. Off unless you add it. |
| `--names-out-living` | Writes "Private 1", "Private 2" and so on in place of the names of private people. Leaves out notes, sources, stories and other typed text. |

### What counts as proven

Each source proves only the link it belongs to.

- **Birth parents:** a source on the birth or baptism.
- **Adoptive parents:** a source on the adoption.
- **Any parent:** a source on the family record or on the link itself.
- **A couple:** a source on the marriage or the family record. A source on a divorce alone does not count.

These do not count:

- a source with "family tree", "member tree" or similar in its title
- a source your program marked as unreliable
- a link your program marked as challenged

The build sees that a source is there. It can't tell whether the source is right. You have to read it.

If a person has more than one set of parents, Walk back follows the birth parents when the tree has them. The tree can draw adoptive, foster and step parents beside them. The person's page says which is which, and "How are we related?" says so too. If one of the two is private, a step or foster link is left out.

## Add stories

Make a file named `private/stories.json`. Copy this shape:

```json
{
  "stories": [
    {
      "person": "I21",
      "title": "Line 12",
      "text": "First paragraph.\n\nSecond paragraph.",
      "known_from": "record",
      "sources": ["Passenger list, April 1909, sheet 3"]
    }
  ]
}
```

- `person` is an id or a full name. A person's id is at the end of the web address when you open their page. If it starts with `x`, use the full name.
- `known_from` must be `record`, `family memory`, `shared tree` or `theory`. The page shows it under the story.
- `\n\n` starts a new paragraph.

Save it as plain text with straight quotes (`"`). In TextEdit, choose Format, then Make Plain Text, and turn off Smart Quotes under Edit, Substitutions. Curly quotes make the build stop with an error.

Then add `--stories private/stories.json` to your build command. There is a full example in `sample/stories.json`. [docs/RESEARCH.md](docs/RESEARCH.md) covers how to find stories and check them.

## Put it online privately

You can skip this part. The file works on its own.

This setup uses Cloudflare. Relatives type their email address and get a code. Only addresses you list get in. A small program called a Worker checks the login again before it sends the page.

The Worker passes its tests, and it ran correctly in Cloudflare's local test system. No one has yet put this starter on a live Cloudflare account from start to finish. Go slowly and do the check at the end.

You need:

- a Cloudflare account, with a domain name active on it
- [Node](https://nodejs.org/) 22.19 or newer on your computer
- a museum file smaller than 25 MB, which is Cloudflare's limit for one file

What it costs: a domain name is a yearly fee. Cloudflare has a free plan for the rest, but it asks for a payment method when you set up Zero Trust. Check its current prices first. Its menus may differ from the steps below.

**1. Set up Zero Trust.** Open Zero Trust in the Cloudflare dashboard. The first time, it asks you to choose a team name. Write it down. You need it in step 4. Then go to Integrations, Identity providers, and add One-time PIN.

**2. Make the lock first.** Go to Zero Trust, Access controls, Applications. Create a self-hosted application. Give it the web address your museum will have, such as a new name in front of your domain. Add one policy with the action **Allow**. Under Include, choose **Emails** and type each relative's address.

These choices let strangers in. Do not use them:

- **Everyone**
- **Emails ending in**, such as `gmail.com`
- **Login methods** on its own, because anyone can get a code
- the action **Bypass**, which turns the lock off

**3. Copy the audience tag.** Open the application again and look under Additional settings for the Application Audience (AUD) Tag. It is a long string of letters and numbers.

**4. Fill in the settings.** Copy `worker/wrangler.example.json` to `worker/wrangler.json`. Replace each part in `<angle brackets>`:

| Placeholder | What goes there |
|---|---|
| `<your-worker-name>` | Any short name, such as `family-museum` |
| `<your-museum-hostname>` | The web address from step 2, without `https://`. It appears twice. |
| `<your-team-name>` | The team name from step 1 |
| `<your-access-audience-tag>` | The tag from step 3 |

**5. Build your museum, then send it.** Check that `dist` holds the page you want. Then run:

```
npx wrangler login
npx wrangler deploy --config worker/wrangler.json
```

The first time, `npx` asks to install Wrangler, Cloudflare's own tool. Type `y` and press Enter.

**6. Check the lock.** Open the address in a private browser window. You should see a login page and no names. Sign in with an address on your list. Then try one that is not on it. It should never get a code. The login page still says a code was sent, so that strangers can't work out who is on the list.

If the Worker is unsure about anything, it refuses to send the page and gives a one-word reason. [docs/REFUSED.md](docs/REFUSED.md) says what to do for each one.

To change the museum, build it again and repeat the deploy command.

## Share it

- **By file.** Send `dist/index.html` to a relative. Anyone who has the file can read all of it and pass it on. Ask them to open it on a computer. A phone may show only a line about JavaScript. For phones, put it online.
- **On the TV.** Open the page in a browser on a computer joined to the TV.
- **Online.** Add the relative's email to your policy, then send the web address. To remove someone, take their address off and end their session in the Cloudflare dashboard.

You can't take back a saved copy. Decide what goes in before you share.

## Privacy

The build keeps a person private unless your tree gives good evidence that they have died or were born more than 110 years ago.

**Evidence of a death** is a death, burial or cremation marked yes, or with a date that is clearly past and clearly not before the birth. An empty death line, a place on its own, a note or a word such as "Living" is not enough. If the words on a death record say someone may be living, as in "reserved plot, living as of 2024", a date is not enough either. Mark the death yes to settle it. "About 1990" is taken as ten years either way. A baby who was born and died in 1950 stays private until you mark the death yes.

**Evidence of age** is a birth or baptism date that must be more than 110 years ago. "After 1880" does not count, because it could mean 1980. If there is no birth date, the build looks for a child by birth who was born more than 110 years ago. That does not count if a close relative has a recent date, or a date the build can't read. Old parents or an old house do not count either.

For a private person the page file holds a name and links to parents and partners. It holds no dates, places, notes, sources or stories. It does not hold the kind of link, so an adoptive father shows as a father and a husband or a divorced husband shows as "partner or former partner". Step and foster parents are left out.

A note or source that a private person shares with someone who has died is left out for both of them. The person who has died then shows "Source kept private", with no page number, quote or link. One living person who uses a big shared source, such as a census, hides it for everyone. The build says how many sources that touched.

Anything marked private or confidential in your tree stays out, along with everything under it. That covers families, events, names, notes and sources. A person marked private keeps only a name and links, like any other private person. To take the name out too, mark the name private. `--show-living` does not change this. It only shows the people the build kept private because they may be alive.

If the build hides someone who has died, record the death in your tree program and export again. A death marked yes is enough, with no date. The build lists the people to check.

Check these yourself:

- **Names still show.** If a living person does not want their name in the museum, build with `--names-out-living` or take them out of the tree before you export.
- **Notes can name living people.** The build warns you when text in the page has a private person's full name, or a married name or nickname of three letters or more that your tree has for them. It does not catch a first name alone, or names that are not in the tree.
- **Notes can describe living people.** "My daughter was born in 1999" has no name in it. Read your notes.
- **Your tree can be wrong.** If it says a living person died, their details will show. A burial date on a plot bought early looks like a death. The build looks for words such as "living" on the record, but it cannot catch every way to say it. Look at everyone born in the last 110 years who has a burial and no death.
- **The file has no password.** Whoever has it can read it.

Before you publish a copy of this project, look for your own family's files in it. The `.gitignore` file keeps out tree files, ZIP files, built pages, `private`, `dist` and settings files. It can't catch a file you give another name or one you add by force. It also has no effect on a ZIP you make of the folder. That ZIP holds everything.

## Work on it with an AI coding agent

[AGENTS.md](AGENTS.md) tells an agent how to work here. Many agents read it when you open this folder. If yours does not, tell it to.

[docs/PROMPTS.md](docs/PROMPTS.md) has more prompts to copy.

Know this before you start: an agent may send what it reads to the company that runs it.

- **Your tree file** holds living people's details. Tell the agent to leave it closed. The build command can read the file without the agent reading it.
- **The built page** still holds living people's names, parents and partners. An AI service that reads the page sees those.
- **Use the copy without names.** Build with `--names-out-living` and let the agent read only that copy. It has no notes, sources or stories in it. It still has the links between people, and the names, dates and places of those who have died. Read it before you share it. A place such as "Kim's farm" would still show, and so would a name on a person who has died, even if someone alive has the same one.
- **What the build prints** can have names in it too. With `--names-out-living` it prints "Private 1" in place of the name.

The code is small:

| File | What it does |
|---|---|
| `gedcom.py` | Reads the tree and decides who is living |
| `build.py` | Chooses what goes in the page and writes it |
| `page/kin.js` | Works out how people are related |
| `page/tree.js` | Decides where each leaf and line goes |
| `page/app.js`, `page/style.css`, `page/index.html` | The page |
| `worker/` | The login check for Cloudflare |
| `tests/` | The tests |

Run every test with `./test.sh`. It needs Node 22 or newer as well as Python.

## What it does not do

- No photos, sound or video.
- Trees with more than 120 people show distant relatives as leaves without names. A made-up tree of 1,519 people opened in under a second on a laptop, but it is a wide page to scroll.
- Phones, and small windows with a person open, do not draw the lines of the tree. Each person's page names their parents. On a laptop, a wide tree scrolls sideways.
- Adoptive, foster and step parents, divorces and annulments show when your tree records them and nobody in them is private. Other family ties may not fit.
- If two records in your tree share an id, the build stops and tells you which lines to look at.
- Dates in the Hebrew and French Republican calendars appear as written. They are not in On this day.

## License

MIT. See [LICENSE](LICENSE).
