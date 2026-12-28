# How to research your family with AI help

An AI model can read a page fast and suggest where to look next. It can also make up a record that does not exist, and it sounds just as sure when it does. These rules help you catch that.

## One claim, one source

Write each fact as its own line. Give each line the source that says it.

| Claim | Source | What the source says |
|---|---|---|
| Signe arrived on 27 April 1909 | Passenger list, sheet 3, line 12 | "Signe Lind, child, 6, last home Nordhamra" |
| Signe was born on 13 December 1902 | Parish births, 1902, number 31 | The date and both parents' names |

"The records show" is not a source. A source has a name and a page or line, and someone else can go and find it.

Open every source yourself. If an AI gives you a source, look at the record before you save the claim. If you can't find the record, throw the claim out.

## Say how you know

Mark every claim as one of these:

- **Record.** Written by someone in a position to know, such as a birth entry or a will.
- **Family memory.** Someone told you. Write down who and when.
- **Shared tree.** Someone typed it into an online tree. Use it as a hint about where to look.
- **Theory.** You think it fits, and nothing says so yet.

Ten shared trees that agree may all be copies of one guess.

Records can be wrong too. A census taker may have talked to a neighbor. A death record gives a birth date that someone else remembered.

## Never merge two people on a name

Two people can share a name, a town and a birth year. Before you decide they are one person, look for other things that match:

- parents, partner or children
- a street, a farm or a trade
- a signature
- neighbors or witnesses who turn up in both records

Then look for something that would rule it out, such as two records on the same day in different towns.

If you are not sure, keep two people.

## Keep conflicts where people can see them

When two sources disagree, write down both. Say which one you lean toward and why. Do not delete the other.

> The census gives 1870. The gravestone gives 1868. He was alive for the census and may have answered it himself. The stone was cut 65 years later. Leaning toward 1870.

## Search well before you decide

One record that fits is a start. Before you call a question settled:

- Look at every record set for that place and time that could answer it.
- Try other spellings.
- Look for the brothers and sisters. Their records may name the parents.
- Look at the whole page, and the pages on each side.
- Write down where you looked and found nothing.

Genealogists call this "reasonably exhaustive research". It is the first part of the [Genealogical Proof Standard](https://bcgcertification.org/ethics-standards/).

## Ask your relatives first

The records will be there next year. Your oldest relatives may not.

- Bring one old photo or one record. Ask, "Who is this?"
- Ask before you record. Ask again before you share.
- Write their words the way they said them. Put their name and the date with it.
- If a record disagrees with them, keep both.
- Some stories are not yours to publish. Ask.

## Living people stay private

Do not put a living person's birth date, address, health or family troubles in the museum unless they said yes.

**Never give an AI service a living person's details.** That includes your tree file, because it holds everyone.

The built page is safer, but it is not empty. It leaves out the dates, places and notes of people who may be alive. It still holds living people's names, parents and partners, so an AI service that reads it will see those. That can include a mother's maiden name.

If anyone would mind, make a copy for the AI without the names:

```
python3 build.py --gedcom private/my-tree.ged --center I12 --names-out-living --out private/for-ai.html
```

Living people become "Private 1", "Private 2" and so on. Notes, sources and stories are left out, because they can name living people. Look through the copy before you share it.

Before you paste anything, read it for names. Take out the living ones.

DNA results are about living people too. Your matches did not agree to have their names shared.

## What to use AI for

Good uses:

- Transcribe a hard-to-read page. Then check it against the image, line by line.
- Translate a parish entry. Ask for the original words next to the English.
- List what a record does **not** say.
- Compare two records.
- Suggest which record sets to try next.
- Check your story against your sources.

Bad uses:

- "Tell me about my great-grandmother."
- "Fill in the missing parents."
- "Make this story more exciting."

[PROMPTS.md](PROMPTS.md) has prompts for the good uses.
