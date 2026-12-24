# DECISION 2026-12-24: Codex and agy get no locks that Claude doesn't have

**Recorded by** director-note, from Joseph's own messages in director-note's session on 2026-12-24, between about 05:00Z and 05:20Z.

This repository is public, so this file doesn't say where logins, keys or closed results lie.

## What Joseph said
1. **agy like the others:** "why are agy sessions only single tasks? agy should be the same as codex and claude too"
2. **No limits in code, rules in AGENTS.md:** "again we shouldn't restrict agy from anything just like we don't for codex, and any of the things we absolutely have to do should just be AGENTS.md"
3. **The two locks that were left** (1: logins and the NERSC key; 2: folders with closed results; director-note had recommended keeping the first and named the risks of both): "codex and agy locks: 1. claude doesn't have these so I don't think codex and agy should either 2. I think these should move to AGENTS.md"
4. **When:** "until we do the future changes I think we can just remove all locks for now"
5. **The NERSC key,** after seeing NERSC's advice not to give private keys to outside AI services: "for the nersc keys, I think its fine to just have them in agents.md but up to you guys"

## What follows
- **Logins:** no lock in code for Codex or agy that Claude doesn't have. AGENTS.md says that nobody reads, copies or lists them.
- **Closed results:** the lock goes. The rule and the list stand in AGENTS.md or a file it names, for all three.
- **The command check stays.** Joseph had asked for it earlier the same day: "for codex and agy, we should reuse the same small program for only commands before they run and no other checks should exist". Claude's version refuses commands on closed results; Codex and agy get the same one with the same list.
- **The NERSC key:** Joseph left this to us. The director decided: a rule for everybody, and one row in the command check for all three. If that row gets in the way of the jobs, only the rule stays, for all three.
- **The web:** nothing of ours is uploaded or pasted anywhere on the web. This is a sentence in AGENTS.md for all three (director).
- **New limits:** one that affects only Codex or agy isn't built in without asking Joseph first. The director may still close a folder of blinded results to everybody, Claude included.

## Planned dates (ops-director, 24 December)
| What | Codex | agy |
|---|---|---|
| Locks off, rules in AGENTS.md | done, 24 December, 05:57Z | done, 24 December, 06:12Z |
| Command check | 25 December, 20:00Z | 26 December, 20:00Z |
| Open internet | open already | 26 December, 20:00Z, after the check runs |

The rules go into AGENTS.md before or together with removing the locks.
