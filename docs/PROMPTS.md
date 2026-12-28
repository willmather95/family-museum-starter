# Prompts to copy

Change the parts in `<angle brackets>`. Use these with an AI agent that can read files in this folder.

Your tree file holds living people's details. These prompts tell the agent to leave it closed. Keep that line in.

A normal built page still holds living people's names, parents and partners, and the agent may send what it reads to the company that runs it. So these prompts use a second copy, `private/for-ai.html`, made with `--names-out-living`. It says "Private 1" in place of a living person's name. The ids are the same in both copies. It leaves out all notes, sources and stories, because they can name living people. It still has the names, dates and places of people who have died, and the links between people. Prompt 1 makes it. Look through it yourself first.

## 1. Build my museum

```
Read README.md in this folder. My family tree is private/<my-tree.ged>.
Do not open or print that file. It has living people in it.

1. Run ./test.sh. If Node is missing, run python3 -m unittest discover -s tests.
2. Build a copy for you to read, with --names-out-living, --center <id> and
   --out private/for-ai.html
3. Show me every note and warning it printed, in plain words.
4. If it failed, tell me what to fix in my tree program. Do not edit my tree.
5. Give me the command for the real museum, with --title "<title>" and without
   --names-out-living. I will run it myself, because it prints names.

Do not use --show-living. Do not publish, upload or commit anything.
```

You can find a person's id in your tree program. Or build once without `--center`, open the page and click the person. The id is at the end of the web address.

## 2. Check my tree

```
Work from private/for-ai.html. The family data is the JSON in the script tag with
id="data". Do not open any other file in private/.

Look for things that can't be right:
- a parent under 13 or over 60 when a child was born
- a child born after the mother died, or more than a year after the father died
- anyone who lived past 105
- a marriage before age 14
- two people with the same name and birth years close together

Make a table: person, id, what looks wrong, what the page says.
Some of these may be true. Do not fix or merge anything.
```

## 3. Find the weak links

```
Work from private/for-ai.html. The data is the JSON in the script tag with
id="data". Do not open any other file in private/.

Start at the center person and follow the parents back. List every parent link
where "proven" is false. Links to a private person do not say. Skip those.
For each one give me:
- the child and the parent, with ids
- how many generations back it is
- how many ancestors behind it depend on it
- the dates and places on either person that might help a search

Put the links that hold up the most ancestors first.
```

## 4. Write one ancestor's story

```
Write a short story about <name>, id <id>, for the museum.
Use only what is in private/for-ai.html for this person and the sources I paste below.

Rules:
- Every sentence must rest on a source. No guesses about feelings, weather or motives.
- If a source does not say it, leave it out.
- Short plain sentences. No more than 150 words.
- Do not name anyone marked "private".
- After the story, make a table: each sentence, and the source it came from.
- Then list what we still don't know.

Give me the story as an entry for stories.json, in the shape shown in README.md.
Set known_from to the weakest kind of source you used. The order from strongest
to weakest is: record, family memory, shared tree, theory.

Sources:
<paste your notes or transcriptions here, with no living people in them>
```

## 5. Check a story against its sources

Use a new chat for this one, so the agent that wrote the story is not the one that checks it.

```
Below is a story and its sources. Try to prove the story wrong.

Go sentence by sentence. For each one say: supported, partly supported, or not
supported. Quote the exact words in the source. If there are none, say so.
Flag any word that says more than the source does, such as "always", "beloved"
or "fled". Flag any place where two people could have been mixed up.
Do not rewrite the story.

Story:
<paste>

Sources:
<paste>
```

## 6. Plan the next search

```
My question: <one question, such as "Who were the parents of this person?">

What I know, with sources:
<paste>

Where I looked and found nothing:
<paste>

Give me five places to look next. For each one tell me:
- the record set, and who holds it
- what it would show if my theory is right
- what it would show if my theory is wrong
- other spellings to try

Use only record sets you can link to. If you are not sure one exists or covers
those years, say so. Do not tell me what the records say. I will look.
```

## 7. Compare two records

```
Are these two records about the same person? Do not decide from the name.

List what matches, what does not match, and what only one record says.
Then name one thing I could look up that would settle it.
End with one of these: same person, different people, or can't tell yet.
"Can't tell yet" is a fine answer.

Record A:
<paste>

Record B:
<paste>
```

## 8. Privacy check before I share

```
I am about to share my museum. Check private/for-ai.html for private details. It is
a copy without living people's names and without notes, sources or stories. Do not open dist/index.html or
any other file in private/. Do not upload anything.

1. In the JSON with id="data", confirm that each person with "private": true has
   only these fields: id, name, private, parents, partners. Each parent and
   partner should be an id and nothing else.
2. Confirm there are no notes, sources or stories in the JSON. Search the places
   for words that may be about someone alive. Show me each one.
3. List everyone born in the last 110 years who is not private, so I can confirm
   that each one has died.
4. Look for street addresses, phone numbers and email addresses.
5. List the files git would include if I shared this folder. Point out any that
   hold my family's data.

Give me a list of things to fix. Do not change anything.
```

Then do the check the agent can't do. The real page has the notes and stories in it. Search `dist/index.html` yourself for the first name of each living relative, and for words such as "my daughter" and "survived by".
