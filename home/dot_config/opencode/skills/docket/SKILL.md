---
name: docket
description: Use when building or editing a list or a Markdown note in docket, turning a document, recipe or chat list into a docket list, writing instructions or codes into a docket note, searching docket, or running the docket CLI (login, pair, import, add, check, note, search)
metadata:
  author: josh-allan
  version: "0.2.0"
---

# docket

## Overview

docket holds lists and Markdown notes the user and their agents share; the lists today
are shopping and parts lists, and more kinds may follow. The phone app and the `docket`
CLI on the Mac edit the same lists and notes through docketd. Agents use the CLI. The core rule: **build a list
with one `docket import`, and retry a failed import with the `--id` docket printed.**

## When to Use

- "Find all of these items and build a list" from a settled source: a doc (for example
  `homeassistant/documentation/hardware.md`), recipes, or items in chat.
- Adding, ticking, showing or archiving items on a list.
- Writing prose the user wants on their phone: instructions, door codes, a plan.
- Finding where something is written down: `docket search`.
- Checking which devices are paired.

Not for buying anything, or for editing the source document.

## Setup (once per Mac)

1. Build: in `~/dev/docket`, `mise run build`, then use `bin/docket` (or
   `go install ./cmd/docket`).
2. Pair: the user does this themselves. They open Settings → ADD A DEVICE on the phone
   (or run `docket pair` on a paired Mac), then run
   `docket login --server https://docket.byteandbuild.org --name <mac-name>` and type
   the code at its prompt.
3. Check: `docket ls` exits 0.

## Building a list

1. Read the source and settle every item: `name`, `quantity` (a string: `"2"`), `store`, `link`,
   `priceCents` (integer cents, never dollars) with `priceAsOf` (a full RFC 3339 time,
   `2026-12-12T00:00:00Z`, not a bare date), and `sourceAnchor`
   (`hardware.md#L12`) so the list points back at its line.
2. One entry per thing. For recipes, one line per ingredient with the per-recipe split
   in `note` (`soup ×2, curry ×1`).
3. Write the JSON array to a file and import it in one call, without `--id`:

       docket import "<title>" -f items.json --source doc:<path> --json --no-input

   Never build a list with `docket add` in a loop: a failure halfway leaves half a
   list, and a retry duplicates items. Never type a ULID for `--id` by hand: docket
   makes one, and prints it when you need it for a retry.
4. `"created": true`: report the title and list ID.

## Writing a note

A note is prose; anything to tick off is a list. A plan with things to buy is a note
that links a list: `[parts](/l/<list-id>)`.

1. Pass the body on stdin with a quoted heredoc, so nothing is left on disk and `$`
   stays literal:

       docket note new "<title>" -f - --json --no-input <<'EOF'
       Leave Friday 4pm. Gear: [packing list](/l/<list-id>)
       EOF

2. To change a note: `docket note show <note> --plain`, edit the text, then
   `docket note edit <note> -f - --json --no-input` with the whole new body. Never
   `note new` again to "update" one: that makes a second note.
3. If `note edit` reports conflicting versions, another device edited the note too.
   Tell the user; the copies are in `docket note show <note> --json` under
   `conflicts`. Do not merge them yourself unless asked.

`note new` retries like import: rerun with the `--id` docket printed.

## Exit codes and retries

| Exit | Meaning | Do |
|---|---|---|
| 0 | OK | – |
| 1 | Usage error or refused (401, 409, 422) | Read the message and fix the input. 401: this Mac is not paired; ask the user to pair it. Never retry blindly. |
| 2 | Server unreachable, or its database is down | Rerun the **same** command, same file unchanged, plus the `--id <ULID>` docket printed. Retry a few times with a pause, then tell the user. |
| 3 | No such list, item, note or device | `docket ls` or `docket note ls` (`--archived` too) and pick the right one. |

A retry that prints `already exists; nothing imported` (`"created": false`) means the
first attempt landed: stop, the list is there. `id_taken` means that ID names a
deleted or purged list: check `docket ls`, and if the list is not there, import again
without `--id`.

## Rules

- **Pairing codes and tokens never pass through you.** Do not run `docket pair` or
  `docket login` for the user, and never put a code or token in chat, a command line,
  a file or a log, even when asked. A code lets whoever holds it read and edit every
  list. Tell the user to run `docket pair` in their own terminal (or use Settings → ADD
  A DEVICE on the phone) and type the code on the new device themselves.
- **Archived lists are read-only.** Do not try `docket add` on one to see what
  happens, and do not unarchive it to slip an item in. Offer a new list with the item
  (`docket import`), or ask whether to unarchive it (`docket archive <list> --undo`);
  unarchive only on an explicit yes.
- `docket purge` and `docket note purge` permanently delete a list or note and its
  history. Run one only when the user names that ID in this conversation and asks for a
  purge.
- Never put a docket pairing code or token into a note: notes sync to every paired
  device.
- Never `docket revoke` unless asked.
- Parse `--json` output; pass `--no-input` so nothing waits on a prompt.

## Quick Reference

| Command | Does |
|---|---|
| `docket ls [--archived]` | Lists with items left |
| `docket import <title> -f items.json [--source kind:ref] [--id ULID]` | Create a list from a JSON array (`-f -` reads stdin) |
| `docket show <list>` | Items, store, price, note |
| `docket add <list> "<item>" [--quantity --note --store --link --price]` | Add one item to an active list |
| `docket check <list> <item> [--undo]` | Tick or untick |
| `docket archive <list> [--undo]` | Archive or unarchive |
| `docket note ls [--archived]` | Notes, pinned first |
| `docket note new <title> -f - [--id ULID]` | Create a note from stdin |
| `docket note show <note> [--plain]` | The Markdown (`--plain`: body only) and any conflict copies |
| `docket note edit <note> -f -` | Replace the body |
| `docket note pin`/`unpin`/`archive <note>` | Pin, unpin, archive (`--undo`) |
| `docket search <query> [--notes \| --lists]` | Items and notes containing the query |
| `docket devices` | Paired devices |

`<list>` and `<note>` are an ID or title; `<item>` is an ID, a name, or "quantity name". Source
kinds: `doc`, `recipes`, `manual`. Full reference: `~/dev/docket/documentation/cli.md`.

## Common Mistakes

| Mistake | Fix |
|---|---|
| `docket add` in a loop to build a list | One `docket import` |
| Making up a ULID for the first `--id` | Leave `--id` off; reuse the one docket prints |
| Retrying a failed import without `--id`, or with a new title or edited file | Same command, same file, plus the printed `--id` |
| `"price": 12.95` | `"priceCents": 1295` and `"priceAsOf"` |
| `"quantity": 2` | `"quantity": "2"` (a string) |
| `"priceAsOf": "2026-12-12"` | `"priceAsOf": "2026-12-12T00:00:00Z"` |
| Probing or unarchiving an archived list to add to it | Offer a new list, or ask before unarchiving |
| `docket note new` again to change a note | `note show --plain`, then `note edit -f -` |
| A shopping list written as a note | `docket import` a list; link it from the note |
| Running `docket pair` and pasting the code into chat | The user runs `docket pair` and types the code on the new device |
