# DECISION 2026-12-07: Joseph's answers on the hub VM, a second director, session accounts and reader accounts

**Recorded** by the director, 2026-12-07. These are Joseph's decisions; the director records them and the working
rules that follow from them.

**Builds on:** DECISION-20261130c-joseph-relax-reserved-acts (publishing and outside contact stay Joseph's; the
director decides the rest, records it and informs him).

## Joseph's words

Typed by Joseph to the director, except the last, which he typed in his `desk` session. Each timestamp is the
session transcript's.

| transcript time (UTC) | words |
|---|---|
| 2026-12-06T01:02:21.587Z | "I can confirm that I can use Delta unattended since the roles and permissioning already let me only do what I am allowed to do." … "the 24/7 hub, I think the family desktop is a good plan but honestly we can have multiple servers that run autonomously. I have at least 98$ in credits." |
| 2026-12-06T22:47:05.022Z | "a yes, b vm, c yes, d ok", answering the four questions of the director's VM move plan: (a) an 8 vCPU, 32 GB machine; (b) the first lanes go on the VM, not in cloud sessions; (c) a second director on Fable for the note and paper area; (d) private code, notes and scrubbed handoffs may be on the Google VM. |
| 2026-12-06T23:08:10.713Z | "the directors should have the ability to start and close sessions as they need? and you can also start them with --dangerously-skip-permissions and do the trust this folder and enable remote control things too (as well as any other directors)" |
| 2026-12-06T23:16:21.252Z | "claude-school doesn't have fable so the directors probably need to be claude-bailey but opening new claude lanes can be either claude-school or claude-bailey" |
| 2026-12-06T23:45:00.061Z | "its okay to use on claude school becuase I may use claude bailey for things other than research so I don't want to run claude bailey's usage to completely empty but we can always do that for school" |
| 2026-12-06T23:58:50.557Z | "why not do the second director right now? I suppose that desk session can be the same as the personal session right? I meant it really for minerva omnifold work not reading my email in general." |
| 2026-12-07T00:18:40.951Z | "yes you can copy anything you want to the vm also you or the other director can rename sessions however you want if you ever want to or if the sessions want to rename themselves" |
| 2026-12-07T01:08:49.054Z (desk) | "we can remove my global rules that codex or agy need my permission, the only things that need permission is codex personal and claude personal and also apparently I still have the grok account even though I cancelled the plan so we can keep using that and using grok doesn't need my permission either. and we can transfer over the other accounts to the VM too or if I need to do anything just let me know." … "also we have openusage so you all can pace if you want." |

## What follows

1. **The hub VM.** The existing hub VM was resized to 8 vCPU and 32 GB and started on 2026-12-06. It is paid from
   Joseph's Google Cloud credits and nothing else; the director stops it when no session has run there for a day.
2. **Two directors, one per area.** The laptop director keeps compute, NERSC, Delta, the compute lanes, the VM itself
   and **every merge to `main`** (one merge queue). The second director, `director-note`, runs on the VM and owns the
   note and paper text and its lanes. Its charter is `~/director-tools/hub/resume/director-note-charter.md` (outside
   the repository). This replaces "one director" in the 2026-12-06 hosting answers.
3. **Accounts.** Directors run on Joseph's personal Max account, which must not be drained; lanes run on the school
   account. The `desk` session is Joseph's own front door for this project, on his personal account.
4. **Sessions on the VM.** A director may start, name, rename and close sessions there, with the permission-skipping
   flag, and may answer a new session's first-run prompts. Logins, tokens, passwords and multi-factor prompts stay
   Joseph's.
5. **What may be on the VM.** Working notes, handoffs and the repository. Never copied there or handled by any
   session: credentials, tokens, the Keychain and COVFIX secrets, ssh keys, the NERSC certificate.
6. **Reader accounts.** The school codex accounts, agy (Gemini) and Grok may be used for second reads without asking
   Joseph, paced with `openusage`; each read's receipt records the account, model and command line. The personal
   codex account and the personal Claude account still need his approval per request. A two-family read still means
   two model families.
7. **Readers on the VM.** The three reader tools are installed there (2026-12-07) and are not signed in. Joseph signs
   in himself; no login file is copied from the laptop, and the personal codex account never goes on the VM. A reader
   on the VM runs as the same user as every session there, so it is given only packets of our own text, from a
   directory of copies, in the tool's read-only mode.
8. **Delta** may be used unattended, within its own permissions. Each new host still gets a plan first, and a step
   that spends credits needs Joseph's yes.

## Not decided here

- The move of the NERSC lanes or of the laptop director to another host.
- Unattended NERSC submits, which stay under the autonomy plan and its charter.
