---
name: coc-investigator
description: "Create a complete Chinese preset investigator card or NPC teammate card for Call of Cthulhu 7e."
---


Generate a complete preset **Chinese-language** investigator card in CoC 7e style, using the character concept or occupation the user gives; if none is given, pick one that fits the scenario.

The card file is written and verified by this skill's `scripts/investigator.py`. The script owns the dice, the template, the field checks, skill-point budgets and all derived values.

## Workflow

Every subcommand, flag and exit code is printed by the script's `--help`:

```bash
python scripts/investigator.py --help
```

1. `spec` emits a spec skeleton to the path you give it; fill it in.
2. `roll` rolls the eight characteristics and Luck, applies the age adjustment and the EDU checks, prints the derived values and writes both back into the spec.
3. `backstory` rolls the six entries into the spec (a single entry if asked); then rewrite each into a character-specific detail.
4. Fill the rest in JSON: identity, creditRating, occupationFormula, skills, appearance, backstory, belongings, keyConnection. Leave `derived` empty — the script fills it.
5. `write` validates the spec and renders the card into `03_角色卡/`, or to an explicit path.
6. `check` verifies the spec, a single card or the whole campaign folder. Exit code must be 0 before the card is shown.
7. Show the entire card. Do not begin scene narration.

## Character creation summary

- Basic identity: name, gender, age, occupation, education, residence, hometown, current date/time.
- Credit Rating plus a plain-language lifestyle; Credit Rating is also a skill and both values must match.
- 10-14 skills with percentages. Native language starts at EDU. Broad skills — 格斗 / 射击 / 艺术与手艺 / 科学 / 生存 / 驾驶 — must name a specialization (格斗（斗殴）, 射击（手枪）, 科学（化学）); points cannot sit on the parent skill.
- Skill caps: occupation/core 75%, interest 60% (the common house rule; adjustable via flags).
- Skill points: occupation uses the occupation's own formula (`EDU*4` for academic work, `EDU*2+STR*2+DEX*2` for physical/mixed) spent on its eight skills plus Credit Rating, which stays inside the occupation's range; interest is INT×2 spendable on anything except Cthulhu Mythos. Unspent points are lost.
- Age adjustment, applied after rolling and before filling the card: 15-19 STR+SIZ −5, EDU −5; 20-39 one EDU check; 40-49 STR+CON+DEX −5, APP −5, two checks; 50-59 −10 / APP −10, three checks; 60-69 −20 / APP −15, four checks; 70-79 −40 / APP −20, four checks; 80-89 −80 / APP −25, four checks. An EDU check is 1D100; above current EDU adds 1D10 (cap 99).
- Appearance: one player-facing first impression — dress, bearing, voice or vibe where useful.
- Six background entries: 外貌, 思想/信念, 重要之人, 意义非凡之地, 宝贵之物, 特质. Exactly one is the **Key Background Connection ★**: the Keeper may not destroy it without first giving the investigator a roll to keep it; losing it costs 1/1D6 SAN.
- Short backstory: a compact growth arc that explains how hometown, family and education shaped the occupation, the useful skills, the beliefs, the trait, the weakness and the reason for entering the case. Beliefs stay short and direct — a stance, not an emotion or a paragraph of prose.

## Briefing before card creation

Before a card is made for a specific scenario, give a spoiler-free briefing: title, rules version, era, tone and intensity; the hook without hidden truth, culprit, monster or ending; approximate length; recommended real-player and AI-teammate counts; recommended and heavily used skills; character-concept guidance (useful occupations, hooks, relationships, reasons to join); and any content boundaries. For NPC teammates, add a short player-facing team intro — relationships, why they joined, rough roles, one persona hook each. Ask only then for the concept, and never reveal scenario structure.

## Done means

The spec and the written file both pass `check`, the backstory agrees with every other line of the card, and the whole card has been shown.
