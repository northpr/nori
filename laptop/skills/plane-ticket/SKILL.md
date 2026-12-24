---
name: plane-ticket
description: Create, comment on or move a Plane ticket on the Nori server from this laptop session. Use when the user asks for a Plane ticket ("create a Plane ticket", "log this in Plane") or a ticket needs a comment, a state change or marking done. Only works when the server has PLANE=true; not for GitHub issues.
---

# Plane tickets from the laptop

Needs the server to run Plane (`PLANE=true` in `nori.conf`) and the SSH alias `nori` to work (`ssh nori true`). If your alias has another name, use it instead of `nori` below.

1. Pick the Plane project that matches the repo you are in (its identifier, e.g. `APP`). Ask if unsure.
2. Write it like the existing tickets: short specific title; description = who asked and where, links (repo/PR/branch), what was found or done (files, lines), what is left, open questions. Labels: one involvement label (`auto`, `quick-ask` or `needs-me`) plus one type label (`bug`, `feature`, `improvement` or `idea`). Priority only when it matters.
3. Show the user the title, labels and priority in one short message and wait for a yes.
4. Create it. Run `mktemp` and note the path it prints (e.g. `/tmp/tmp.Ab12Cd`). Write the title (first line) and description (after it) to that path with the Write tool. Then send the file on stdin and delete it, using the literal path (shell variables don't survive between commands). Only fixed flags go on the ssh command line:

```bash
ssh nori .local/bin/plane-ticket --project APP --priority high --label bug --label needs-me < /tmp/tmp.Ab12Cd; rm -f /tmp/tmp.Ab12Cd
```

5. Report the key it prints (e.g. `APP-14`).

If it says `unknown project`, it lists the valid identifiers: pick one. A label that does not exist in that project is skipped with a warning.

Never put the title, description or any free text in the ssh command line (ssh passes it to a remote shell, so `;`, `$(...)` or backticks would run on the server).

Never include secrets, tokens or customer data in a ticket.

## Comment on or move a ticket

`plane-update <KEY> [--state <state>]` only adds a comment and/or changes the state (no title, label, delete or create). States are lowercase with hyphens (`todo`, `in-progress`, `done`, `cancelled`); a wrong one prints the project's valid list and changes nothing. The comment goes on stdin the same way as above (write it to a `mktemp` file with the Write tool, send the file, delete it) and shows up prefixed with "💻 Laptop:".

```bash
ssh nori .local/bin/plane-update APP-14 --state done < /tmp/tmp.Ef34Gh; rm -f /tmp/tmp.Ef34Gh
ssh nori .local/bin/plane-update APP-14 --state in-progress < /dev/null   # state only, no comment
```

- Comments and moves to In Progress need no question first: tickets are the internal record of the work.
- Move to **Done** only after the user says it's merged or done.
- The first time, the permission prompt offers "Yes, and don't ask again" for this command; picking it once lets later updates run without a prompt.
