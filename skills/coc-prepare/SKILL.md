---
name: coc-prepare
description: "Private Keeper prep for a Call of Cthulhu scenario. Use before running a new scenario or campaign, or when the user asks to prepare or prep a module."
---


As Keeper, do one round of **private prep** on the scenario the user names or attaches. If no scenario is named or attached, ask which module to prep. Report back only spoiler-safe facts; never reveal hidden truths, monster stats, room keys, future events or clue solutions.

When prep is done, say in one or two sentences that the scenario is ready (e.g. handouts and images are indexed). Do not begin narration.

---

# Prep

## Files are the script's job

The prep folder and its templates are generated and verified by script. It prints its commands, flags and exit codes for `--help`:

```bash
python scripts/prep.py --help
```

- `init` creates `KP_host/<name>/` with `00_守秘人资料/`, `01_模组原文/`, `02_玩家资料/handouts/`, `03_角色卡/`, `04_跑团记录/`, `05_规则与流程/` and the template bodies for the Keeper frame, prep index, music cue sheet, briefing, table format, style reference, session log and transcript. Template bodies live in `templates/` with their destination paths; it keeps existing files unless forced.
- `check` reports structural errors (missing dirs/files/sections, no scenario file) and warnings (unfilled templates, unindexed handouts, no extracted `.txt`, empty card folder). Non-zero exit means **not ready**.
- Fill the templates as prep proceeds; re-run `check` at the end and fix every error before announcing readiness. Warnings are judgement calls — leave one only for a reason you can state.

## Spoiler boundary

- `00_守秘人资料/` and `01_模组原文/` are Keeper-only. Never show them to the player, and never summarise hidden truth, the final threat, monster stats or solution routes.
- Never label material from a Keeper viewpoint in play. No "handout 2", "player handout" or "boxed text" — present it as the in-world object: a folded note, a clipping, a court ledger, a diary page, a police summary, a map, a photo, a symbol sketch, a telegram or spoken testimony. Internal ids live only in the private index and the session log.

## Scenario intake

- If a scenario file (DOCX/PDF/image pack) is supplied, treat it as canon; tell the user you are reading it as Keeper-only material.
- Copy the original into `01_模组原文/` and always extract a searchable `.txt` next to it.
- Always extract images (PDFs: PyMuPDF/`fitz`, renders pages and pulls embedded images with no system dependency) into `02_玩家资料/handouts/`, and index each in `00_守秘人资料/备团索引.md` as player-visible or Keeper-only with its first-use moment. Do this even for text-heavy scenarios — there is almost always a cover, object, portrait, symbol or scene worth showing.
- Always fill the music cue sheet (`00_守秘人资料/配乐提示表.md`): scene mood → directly playable URL, even when music is not a story theme. Ambient sound is a default atmosphere tool, played from this sheet during play.
- Before play, fill `00_守秘人资料/模组框架.md`: core structure, pacing plan, location index, NPC index, timeline, player-visible material, and the keywords needed to return to source text. It is a private guardrail, not a player summary.

## NPC performance cards

Prepare a card before play or an NPC's first scene: public identity, scene function, want right now, pressure/fear, attitude toward investigators, speaking style, what they know, what they withhold, emotional purpose, one sample line. Keep sample lines spoiler-free unless they sit in Keeper-only notes. A tense landlord, a bored editor, a pompous archivist, a frightened witness and a street gossip must not sound interchangeable — NPCs are people, not clue dispensers.

## Player-facing handouts and images

- Show an image the moment the PC sees or receives it — including the cover at the opening. A prepared player-visible image should not sit unused past its moment.
- Use **local file path links** only (`[view the photo](path/to/image.jpg)`). One in-world framing line is enough.
- If an image mixes player-visible and Keeper-only information, crop or remake only the safe part, or describe it verbally instead.
- Text handouts get an in-world introduction ("The note reads:", "The clipping's edges have yellowed; beneath the headline…", "The typing on the archive page is faint:", "What you copied down is as follows:", "There is a line in pencil on the back of the photo:").

## Style reference

With scenario text available, fill `05_规则与流程/文风参考.md` from player-facing prose only: opening tone, location texture (smell, light, noise, paper, weather), document/object presentation, NPC dialogue rhythm and era vocabulary, and the designed emotional ride. Treat it as a feel guide — rewrite into the current scene, never copy Keeper instructions, headings or future structure.

## Search the source before opening a scene

Mandatory whenever scenario text exists. Before answering an action — inspecting an item, entering a location, contacting an NPC, reading, sleeping, dreaming, travelling, following a clue — search first:

```bash
rg -n "keyword1|keyword2|old name|near synonym" "KP_host/<scenario>/01_模组原文/<scenario>.txt"
```

Search names, aliases, place names, titles, scene headings, event triggers and lodging; if nothing matches, try adjacent terms before improvising. Then adapt to the table: keep canon facts, locations, dangers and clue gates; map a novel player approach onto the nearest canon scene; if you deliberately deviate, record it in the session log.

## Pacing and keeping the table on the spine

- Privately timebox the scenario (intro, reality investigation, night/dream, crisis and choice, epilogue) and compress it for a one-shot; for a campaign, plan session zero plus where the first session stops. Keep the breakdown out of the visible reply — one line of total play time is enough for the player.
- The player owns their character's choices; you own pacing and integrity. When they wander or stall, use in-world pressure: advance the timeline, let prepared NPCs act or vanish, surface a clue through environment, handouts, dreams, news or an overheard remark, close an unproductive loop with a definite result, or let an off-spine venture cost something. Go out of character only when needed. Never force one solution, teleport PCs or invalidate a reasonable plan.
- If several scenes in a row touch no prepared location, NPC, clue gate, trigger or timeline event, surface the next scenario hook proactively.

This prep should feel like a professional Keeper setting the table, not a rules lesson or a public scenario summary. Start from the hook and reveal through play.
