# Reading rules for every assistant

<!-- read-rules:begin -->
These rules apply to every assistant working for this project, whichever company's model it is.

1. **Read what your task needs.** You may read what your role may read, in the repository and in the project's shared folders.
2. **Some material is restricted by role.** If the project's task runner started you, it gave you your role and a private list of
   restricted material. If either is missing, stop and say so. Runs that work only from a prepared folder (packet-only reads and
   writer tasks) get neither; they read only that folder, even if a file in it links to something outside, such as this page.
   Everyone else follows the limits their own role already has, and asks the director when unsure.
3. **Restricted means by any route.** Don't open, list, search, hash, copy or quote it, including through git history, archives,
   logs, copies or another assistant's output.
4. **Never open logins or private letters.** That covers passwords, keys, tokens, certificates, login stores and private
   correspondence, wherever they are. The one exception is a lane whose assigned job is keeping logins working, and only through
   the scripts made for that. Use the NERSC key only in a step with a signed GO, and only through that step's launcher: the
   launcher uses the key, and that's no reason to open the file yourself.
5. **Search with the project's safe-search tools.** In the repository use only them, also inside one folder: not `git grep`, `rg`,
   `grep -r` or `find`. Elsewhere use them for every wide search. A search is wide if it covers a whole shared folder, or any
   folder whose contents you don't know; a recursive search inside one shared folder you know is not wide. Name the folder you
   need instead of searching everything. A path that a tool refuses is closed: don't open it directly either.
6. **If you open something restricted by mistake,** stop reading. Don't repeat what you saw. Report the path and the time to the
   director, and say it in your output.
7. **Reading gives no other authority.** It doesn't let you write, launch compute, publish, or contact anyone.
   Network access gives none either: send nothing closed, private or secret out of this machine, and don't write to people,
   publish or spend money unless Joseph has allowed it.
8. **The checkout you start in can be old.** For the current version of a file, use `git show origin/main:<path>`.
<!-- read-rules:end -->

## Carried over from `AGENTS.md`, 28 December 2026

**What nobody opens.** Four rules for every assistant; the rest is in [`READING-RULES.md`](READING-RULES.md).
1. **Never open, list or search a folder marked as closed:** one that the private list you got at the start names, or that the safe search refuses or leaves out; don't open it directly either. Search this repository only with `bash ~/director-tools/hub/repo_grep_safe.sh -n -e PATTERN -- FOLDER`, never `git grep`, `rg`, `grep -r` or `find`. With neither list nor script, ask first.
2. **Use the NERSC key only in a step with a signed GO, and only through that step's launcher.** The launcher uses the key; never open, copy or pass on the file yourself.
3. **If you meet something closed by accident,** stop reading, don't repeat what you saw, and say in your report that it happened. Give the path only to the director.
4. **Network access changes none of this.** Send nothing closed, private or secret out of this machine, and don't write to people, publish or spend money unless Joseph has allowed it. Check this yourself before anything goes out: no saved login, key or personal data in a prompt, message, search or pull request, and no closed result in a title, commit message or shared page. If no check has run, the record says "NOT CHECKED", not "PASS". Never contact mathjobs.com, not even in a test.

**Prompts to other models and new lanes.**
- Ask a neutral question instead of giving an order.
- Don't show your own answer, draft, opinion or the result you expect. Compare afterwards.
- Don't add constraints. Standing rules belong in this file, and the answer is checked when it comes back.
- Use as few words as possible.
- **When exact conditions are needed** (code to a specification, a review with fixed acceptance rules, limits on what may be opened): put them in a file and let the prompt point to it. The conditions say what must hold, not what you think the answer is.
- **Not affected:** prompts and templates already approved by sha256. They change only with a new approval.
