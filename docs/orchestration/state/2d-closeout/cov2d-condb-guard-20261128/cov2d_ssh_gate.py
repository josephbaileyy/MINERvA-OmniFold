"""Fence gate (guard rev 11): every ssh / scp / rsync a launcher runs must not share an ssh ControlMaster.

Usage: cov2d_ssh_gate.py FILE...      Prints each finding; exit 0 iff none (CLEAR), 1 if any (STOP), 2 on a read error.

Why: ~/.ssh/config multiplexes saul*/perlmutter*/login* (ControlMaster auto, ControlPersist 12h). Concurrent windows
must not share one master: one drop would end every lane's session, and all of them would sit on one login node.
An invocation is safe if, within its own command segment (the logical line split at unquoted ; & && || | ( ) and `),
its OPTIONS make ssh use no control socket and no proxy. For ssh the options are the words before the host AND the
words between the host and the command (OpenSSH parses options after the destination too, r4); for scp every word up
to the end. Options after the first operand can make an invocation unsafe but never safe.
  - Every ControlPath given (-o ControlPath=..., -o "ControlPath ...", -oControlPath=..., ssh's -S) is "none", or none
    is given and every -F is /dev/null (no config file, so no multiplexing). ssh takes the first -o value but the last
    -S, so any mix is unsafe.
  - -J, -o ProxyJump and -o ProxyCommand other than "none" are unsafe: the jump is a second ssh without these options.
  - An -o value must be KEY=VALUE or KEY VALUE (any whitespace), else unsafe (r4: $'...'). A value that is an
    expansion is not "none", so it is unsafe for ControlPath/ProxyJump/ProxyCommand. Words that cannot be split
    (unbalanced quotes) are unsafe.
Invocations are found after comments and the literal text of quoted strings are blanked (command substitutions inside
double quotes are kept):
  - ssh, scp by any path ($HOME/bin/ssh, /bin/ssh), or a backslashed ssh, in command position (line start, or after ( | ; & ` $(
    exec nice timeout), or as a quoted command name ("ssh", "/a b/ssh") at the start of a segment;
  - rsync in command position: safe only if the value of its last -e/--rsh (read from its words; -ae clusters too)
    is an ssh by any path, or a bound string variable, whose options (the binding's, then the -e value's own) are
    safe; scp's -S must name an ssh;
  - a variable bound to ssh or scp (NAME=ssh, NAME=/usr/bin/ssh, NAME=(ssh ...), NAME="ssh ...", NAME='ssh ...'), or to
    another such variable (NAME2="$NAME -o ...", r4). A binding counts only outside quoted text (r4). Every use outside
    prose and test operands is checked as the binding's words followed by the words after the use (r4: also for a
    binding whose own options are safe: `"$SSH" -S /tmp/x host` is unsafe). An array's full words are "${A[@]}" only:
    "$A", ${A}, ${A[0]} and any other form expand to the first word (the tool alone).
Limits (stated, not hidden): ssh run from an eval'd string, from a sourced file not named, or through a function
defined elsewhere is not seen; the fence reads those launchers by hand. A ProxyJump set in an ssh config file is not
seen (the real ~/.ssh/config sets one only for nid* hosts, 2026-12-09). The gate judges each connection's options; it
does not count connections: "one connect per launcher" is the fence's own rule.
"""
import re
import shlex
import sys

POS = r"(?:^|[\s(|;&`]|\$\(|\bexec\s+|\bnice\s+(?:-n\s*-?\d+\s+)?|\btimeout\s+(?:-k\s+\S+\s+)?\S+\s+)"
TOOLP = r"\\?(?:[A-Za-z0-9_.~${}-]*/)*"   # any path to the tool (/bin/ssh, $HOME/bin/ssh, ./ssh) or \ssh, r3/r4
CMD = re.compile(POS + TOOLP + r"(ssh|scp|rsync)(?=\s|$|\))")
QCMD = re.compile(r"([\"'])((?:[^\"'\n]*/)?)(ssh|scp|rsync)\1(?=\s|$|\))")   # a quoted tool name: "ssh", "/a b/ssh"
QPRE = re.compile(r"^\s*(?:(?:exec|command|nohup|time(?:\s+-p)?|env(?:\s+-i)?|nice(?:\s+-n\s*-?\d+)?|timeout(?:\s+-k\s+\S+)?\s+\S+|[A-Za-z_]\w*=\S*)\s+)*$")
BIND = re.compile(r"(?:^|[\s;&(])([A-Za-z_][A-Za-z0-9_]*)=(?:(\(\s*[\"']?|\"|')\s*)?(?:" + TOOLP + r"|(?<=[\"'])[^\"'\n]*/)(ssh|scp)(?=[\s\"');&|]|$)")
# r4: also before ; & |. final: "NAME= ssh" is an empty assignment for one command, not a binding (whitespace only
# after an opener); NAME=("ssh" ...) and a quoted path with spaces ("/a b/ssh") are bindings
VALS = {"ssh": set("BbcDEeFIiJLlmOoPpQRSWw"), "scp": set("cDFiJlOoPSX")}
REDIR = re.compile(r"^\d*(?:<<<|<<-?|<>|<&|<|>>|>\||>&|>|&>>|&>)(.*)$")   # final: <<< and >| too


def words(text):
    try:
        return shlex.split(text, comments=False, posix=True)
    except ValueError:
        return None


def opts_safe(ws, tool, to_end=False):
    """True iff the options in ws (the words after the tool) make it use no control socket and no proxy; see the
    docstring. ssh: options, the host, options again, then stop at the command. scp, or to_end (a binding or an -e
    value, options only): every word."""
    if ws is None:
        return False
    cps, fvals, i, v, nops, ncp0, nf0 = [], [], 0, VALS[tool], 0, 0, 0
    while i < len(ws):
        w = ws[i]
        r = REDIR.match(w)
        if r:
            i += 1 if r.group(1) else 2
            continue
        if w == "--":   # final: OpenSSH stops at --: what follows is the host and the command, never options
            if nops == 0:
                ncp0, nf0, nops = len(cps), len(fvals), 1
            break
        if not w.startswith("-") or w == "-":
            if not to_end:
                if nops == 0:
                    ncp0, nf0 = len(cps), len(fvals)   # what was given before the host
                nops += 1
            if to_end or tool == "scp" or nops == 1:
                i += 1; continue
            break
        j = 1
        while j < len(w):
            ch = w[j]
            if ch in v:
                if j + 1 < len(w):
                    val = w[j + 1:]
                else:
                    i += 1
                    val = ws[i] if i < len(ws) else None
                if val is None:
                    return False
                if ch == "o":
                    m = re.fullmatch(r"([A-Za-z][A-Za-z0-9]*)(?:\s*=\s*|\s+)(.*)", val, re.S)
                    if not m:
                        return False   # r4: not KEY=VALUE or KEY VALUE ($'...' included): cannot be judged
                    key = m.group(1).lower()
                    if key == "controlpath":
                        cps.append(m.group(2))
                    elif key in ("proxyjump", "proxycommand") and m.group(2) != "none":
                        return False   # a jump/proxy connection is a second ssh that does not get these options
                elif ch == "S" and tool == "ssh":
                    cps.append(val)
                elif ch == "S" and tool == "scp" and not re.fullmatch(r"(?:.*/)?ssh", val):
                    return False   # final: scp -S names the program scp runs in place of ssh
                elif ch == "J" and val != "none":
                    return False
                elif ch == "F":
                    fvals.append(val)
                break
            j += 1
        i += 1
    # r3: every ControlPath given must be none (ssh takes the first -o but the last -S: any mix is unsafe), or none is
    # given and every -F is /dev/null
    # r4: options after the host can make it unsafe but not safe (a "none" there is not relied on)
    if nops == 0:
        ncp0, nf0 = len(cps), len(fvals)
    if cps:
        return ncp0 > 0 and all(c == "none" for c in cps)
    return nf0 > 0 and all(f == "/dev/null" for f in fvals)


def segments(b):
    """(start, end) of each command segment of a blanked line: split at unquoted ; & && || | ( ) ` (not >& or &>)."""
    cuts, i, n = [0], 0, len(b)
    while i < n:
        c = b[i]
        if c == "\\":
            i += 2; continue
        if c in ";()`" or (c == "|" and not (i > 0 and b[i - 1] == ">")) or (c == "&" and not (i > 0 and b[i - 1] in "<>") and not (i + 1 < n and b[i + 1] == ">")):
            cuts += [i, i + 1]
        i += 1
    cuts.append(n)
    return list(zip(cuts[::2], cuts[1::2]))


def seg_end(b, p):
    """End of the segment holding index p: the first ; & | ) ` at p's own nesting depth. A ( ) or $( ) after p is part
    of the segment (final: a cut at "$(" hid the options after it); backslash-escaped characters are skipped."""
    depth, i, n = 0, p, len(b)
    while i < n:
        c = b[i]
        if c == "\\":
            i += 2; continue
        if c == "(":
            depth += 1
        elif c == ")":
            if depth == 0:
                return i
            depth -= 1
        elif depth == 0 and (c in ";`" or (c == "|" and not (i > 0 and b[i - 1] == ">")) or (c == "&" and not (i > 0 and b[i - 1] in "<>") and not (i + 1 < n and b[i + 1] == ">"))):
            return i
        i += 1
    return n


def rsync_rsh(ws):
    """The value of rsync's last -e/--rsh in its words ws: a string, None if there is none, False if unreadable. In a
    short-option cluster (-ae) e takes the rest of the word or the next word; a cluster where an option that takes a
    value (B f T M @) comes before the e cannot be read (final)."""
    val, i = None, 0
    while i < len(ws):
        w = ws[i]
        if w == "--":
            break
        if w.startswith("--rsh="):
            val = w[len("--rsh="):]
        elif w == "--rsh":
            i += 1
            val = ws[i] if i < len(ws) else False
        elif w.startswith("-") and not w.startswith("--") and "e" in w[1:]:
            k = w.index("e", 1)
            if any(ch in "BfTM@" for ch in w[1:k]):
                return False
            if k + 1 < len(w):
                val = w[k + 1:]
            else:
                i += 1
                val = ws[i] if i < len(ws) else False
        i += 1
    return val

def blank(line, quotes=True):
    """Drop the comment; with quotes=True also blank quoted literal text, keeping $( ... ) and $NAME / ${...}
    references inside double quotes (they are code, not prose)."""
    out, i, n, q, depth, iq = [], 0, len(line), None, 0, None
    while i < n:
        c = line[i]
        if q is None:
            if c == "\\" and i + 1 < n:
                out.append(line[i:i + 2]); i += 2; continue
            if c == "#" and (i == 0 or line[i - 1] in " \t;&|("):
                break
            if c in "'\"":
                q = c
            out.append(c)
        elif q == "'":
            if c == "'":
                q = None
            out.append(c if (c == "'" or not quotes) else " ")
        else:  # inside double quotes
            if depth > 0 and iq is not None:   # final: a quoted string inside the $( ): its ( ) do not count
                if iq == '"' and c == "\\" and i + 1 < n:
                    out.append(line[i:i + 2]); i += 2; continue
                if c == iq:
                    iq = None
                out.append(c if (c == "'" or iq != "'" or not quotes) else " ")
                i += 1; continue
            if depth > 0 and c in "'\"":
                iq = c; out.append(c); i += 1; continue
            if depth > 0 and c == "\\" and i + 1 < n:
                out.append(line[i:i + 2]); i += 2; continue
            if depth == 0 and c == "\\" and i + 1 < n:
                out.append(line[i:i + 2] if not quotes else "  "); i += 2; continue
            if c == "$" and i + 1 < n and line[i + 1] == "(":
                depth += 1; out.append("$("); i += 2; continue
            if depth == 0 and c == "$" and i + 1 < n and (line[i + 1] == "{" or line[i + 1].isalpha() or line[i + 1] == "_"):
                j = i + 1
                if line[j] == "{":
                    k = line.find("}", j)
                    j = n if k < 0 else k + 1
                else:
                    while j < n and (line[j].isalnum() or line[j] == "_"):
                        j += 1
                out.append(line[i:j]); i = j; continue
            if depth > 0:
                if c == "(":
                    depth += 1
                elif c == ")":
                    depth -= 1
                out.append(c)
            elif c == '"':
                q = None; out.append(c)
            else:
                out.append(c if not quotes else " ")
        i += 1
    return "".join(out)


def q_state(line, p):
    """Quote state at index p: None (code: unquoted, or inside a $( ) even within double quotes), "sq" or "dq"."""
    st, sq, i = [], False, 0
    while i < p:
        c, top = line[i], (st[-1] if st else None)
        if sq:
            if c == "'":
                sq = False
        elif top == "dq":
            if c == "\\":
                i += 2; continue
            if c == '"':
                st.pop()
            elif c == "$" and line[i + 1:i + 2] == "(":
                st.append("cs"); i += 2; continue
        else:
            if c == "\\":
                i += 2; continue
            if c == "'":
                sq = True
            elif c == '"':
                st.append("dq")
            elif c == "$" and line[i + 1:i + 2] == "(":
                st.append("cs"); i += 2; continue
            elif c == "(" and top == "cs":
                st.append("cs")
            elif c == ")" and top == "cs":
                st.pop()
        i += 1
    if sq:
        return "sq"
    return "dq" if st and st[-1] == "dq" else None


def logical_lines(text):
    buf, start = "", 1
    for n, raw in enumerate(text.splitlines(), 1):
        if not buf:
            start = n
        s = raw.rstrip()
        if s.endswith("\\") and not s.endswith("\\\\"):
            buf += s[:-1] + " "
            continue
        yield start, buf + raw
        buf = ""
    if buf:
        yield start, buf


def value_words(code, q, s):
    """The words of a binding's value that starts at s, opened by q ("(", a quote, or None)."""
    if q == "(":
        e = code.find(")", s)
    elif q in ("'", '"'):
        e = code.find(q, s)
    else:
        e = s
        while e < len(code) and not code[e].isspace() and code[e] not in ";&|":
            e += 1
    if e < 0:
        return None
    return words(code[s:e])


TBIND = re.compile(r"(?:^|[\s;&(])([A-Za-z_][A-Za-z0-9_]*)=(?:(\(|\"|')\s*)?(\$(?:\{([A-Za-z_]\w*)(\[[^\]]*\])?\}|([A-Za-z_]\w*)))")


def ref_pre(m, opts, arr):
    """The words a use m of a variable contributes before the words after it, for one binding (opts, arr)."""
    braced, g1, g2 = m.group(0).startswith("${"), m.group(1), m.group(2)
    if arr:
        full = braced and g1 == "[@]" and not g2
    else:
        full = (not braced) or (not g2 and g1 in (None, "[@]", "[*]", "[0]"))
    return opts if full else []


def findings(path, text):
    out, lines = [], list(logical_lines(text))
    binds = {}   # name -> [(tool, option words after the tool or None if unparseable, is_array)]
    for n, line in lines:
        code = blank(line, quotes=False)
        for m in BIND.finditer(code):
            if q_state(line, m.start(1)) is not None:
                continue   # inside quoted text: prose, not a binding (r4)
            op = (m.group(2) or "")[:1] or None
            ws = value_words(code, op, m.start(2) + 1 if op else m.end(1) + 1)
            binds.setdefault(m.group(1), []).append((m.group(3), ws[1:] if ws else None, op == "("))
    seen = set()
    for _ in range(5):   # NAME2="$NAME ..." bindings, to a fixed point (r4)
        added = False
        for n, line in lines:
            code = blank(line, quotes=False)
            for m in TBIND.finditer(code):
                src = m.group(4) or m.group(6)
                key = (n, m.start(1))
                if key in seen or src not in binds or q_state(line, m.start(1)) is not None:
                    continue
                seen.add(key); added = True
                ws = value_words(code, m.group(2), m.start(3))
                rest = ws[1:] if ws else None
                full_arr = m.group(5) == "[@]"
                for tool, o, arr in list(binds[src]):
                    pre = o if (not arr or full_arr) else []
                    binds.setdefault(m.group(1), []).append(
                        (tool, None if (o is None or rest is None) else pre + rest, m.group(2) == "("))
        if not added:
            break
    for n, line in lines:
        b = blank(line)
        code = blank(line, quotes=False)
        if not b.strip():
            continue
        bstarts = {bm.start(3) for bm in BIND.finditer(code)}
        n0 = len(out)
        hits = [(m.start(1), m.end(), m.group(1), b[:m.start() + 1]) for m in CMD.finditer(b)]
        for q in QCMD.finditer(code):   # a quoted tool name in command position of its segment
            s0 = max([s for s, e in segments(b) if s <= q.start()] or [0])
            if QPRE.match(code[s0:q.start()]):
                hits.append((q.start(3), q.end(), q.group(3), code[:q.start()]))
        for start1, mend, tool0, pre0 in sorted(hits):
            if start1 in bstarts:
                continue  # the binding itself (at exactly this position): judged at its uses
            pre = pre0.rstrip()
            if re.search(r"(?:\bcommand\s+-v|\bwhich|\btype)$", pre) or re.search(r"(?:^|\s)(?:!=|==?)$", pre):
                continue  # a lookup (command -v ssh) or a comparison (= /usr/bin/ssh), not a run
            tool, e = tool0, seg_end(b, mend)
            seg = code[mend:e]
            if tool == "rsync":
                rv = rsync_rsh(words(seg) or [])   # final: from rsync's own words, not a text search
                ws = words(rv) if isinstance(rv, str) else None
                ok = False
                if ws:
                    vm = re.fullmatch(r"\$(?:\{([A-Za-z_]\w*)\}|([A-Za-z_]\w*))", ws[0])
                    if re.fullmatch(r"(?:.*/)?ssh", ws[0]):
                        ok = opts_safe(ws[1:], "ssh", to_end=True)
                    elif vm and binds.get(vm.group(1) or vm.group(2)):
                        # r4: the binding's words, then the rest of the -e value; a string binding to ssh only
                        ok = all(t0 == "ssh" and o is not None and not arr and opts_safe(o + ws[1:], "ssh", to_end=True)
                                 for t0, o, arr in binds[vm.group(1) or vm.group(2)])
                if not ok:
                    out.append("%s:%d: rsync without an -e ssh whose options hold ControlPath=none or -F /dev/null: %s" % (path, n, line.strip()[:160]))
                    break  # one finding per line; a safe invocation goes on to the next one
            elif not opts_safe(words(seg), tool):
                out.append("%s:%d: %s without ControlPath=none or -F /dev/null in its options: %s" % (path, n, tool, line.strip()[:160]))
                break
        for v in sorted(binds):
            if len(out) > n0:
                break   # one finding per line
            ref = re.compile(r"\$(?:\{%s(\[[^\]]*\])?((?:[^}A-Za-z0-9_\[][^}]*)?)\}|%s\b)" % (v, v))   # final: not ${NAME2}
            for m in ref.finditer(b):
                st = q_state(line, m.start())
                quoted = line[m.start() - 1:m.start()] == '"' and line[m.end():m.end() + 1] == '"'
                if st == "dq" and not quoted:
                    continue  # inside prose: "REFUSED: no $SSH", or a binding's value
                if re.search(r"(?:-[a-zA-Z]|--rsh=?|!?=|\[|\btest)\s*\"?$", b[:m.start()]):
                    continue  # a test operand: [ -x "$SSH" ]
                s = m.end() + (1 if quoted else 0)
                after = words(code[s:seg_end(b, m.end())])
                if not all(o is not None and after is not None and opts_safe(ref_pre(m, o, arr) + after, t0)
                           for t0, o, arr in binds[v]):
                    out.append("%s:%d: $%s (bound to %s) run without ControlPath=none or -F /dev/null in its options: %s" % (path, n, v, binds[v][0][0], line.strip()[:160]))
                    break
    return out

def main(argv):
    if len(argv) < 2:
        print("usage: cov2d_ssh_gate.py FILE...")
        return 2
    allf = []
    for p in argv[1:]:
        try:
            text = open(p, encoding="utf-8", errors="replace").read()
        except OSError as e:
            print("SSH GATE: cannot read %s: %s" % (p, e))
            return 2
        allf += findings(p, text)
    for f in allf:
        print("FINDING " + f)
    print("SSH GATE: %s (%d finding(s) in %d file(s))" % ("STOP" if allf else "CLEAR", len(allf), len(argv) - 1))
    return 1 if allf else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
