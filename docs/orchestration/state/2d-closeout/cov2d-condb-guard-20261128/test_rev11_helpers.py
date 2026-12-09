"""Tests for cov2d_ssh_gate.py and cov2d_overlap_set.py (guard rev 11). Usage: python3 -I test_rev11_helpers.py [DIR]
DIR (default: this file's dir) holds the two tools; the mutation driver points it at a mutant copy. Exit 0 iff all pass."""
import os
import subprocess
import sys
import tempfile

D = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))
GATE, OVER = os.path.join(D, "cov2d_ssh_gate.py"), os.path.join(D, "cov2d_overlap_set.py")
fails = 0


def check(name, got, want):
    global fails
    if got == want:
        print("ok   " + name)
    else:
        fails += 1
        print("FAIL %s: got %r want %r" % (name, got, want))


def gate(text):
    with tempfile.NamedTemporaryFile("w", suffix=".sh", delete=False) as f:
        f.write(text)
    r = subprocess.run([sys.executable, "-I", GATE, f.name], capture_output=True, text=True)
    os.unlink(f.name)
    return r.returncode, r.stdout.count("FINDING ")


STOP = [  # each must be found (rc 1, exactly one finding)
    ("bare ssh", "ssh saul.nersc.gov 'hostname'\n"),
    ("abs ssh", "/usr/bin/ssh -o BatchMode=yes saul.nersc.gov true\n"),
    ("scp", "scp a saul.nersc.gov:b\n"),
    ("rsync no -e", "rsync -a x saul.nersc.gov:y\n"),
    ("rsync -e without option", "rsync -e 'ssh -o BatchMode=yes' -a x y\n"),
    ("cmdsubst", "x=$(ssh saul cmd)\n"),
    ("cmdsubst in dq", 'out="$(ssh saul cmd)"\n'),
    ("exec", "exec ssh saul\n"),
    ("timeout", "timeout 60 ssh saul true\n"),
    ("timeout -k", "timeout -k 10 1500 ssh saul true\n"),
    ("nice", "nice -n 19 ssh saul true\n"),
    ("pipe", "printf x | ssh saul bash -s\n"),
    ("after &&", "true && ssh saul true\n"),
    ("continuation without option", "ssh \\\n  -o BatchMode=yes saul true\n"),
    ("var bound unsafe", "SSH=/usr/bin/ssh\n\"$SSH\" saul true\n"),
    ("var braces unsafe", "SSH=ssh\n${SSH} saul true\n"),
    ("array unsafe", "SSH=(ssh -o BatchMode=yes)\n\"${SSH[@]}\" saul true\n"),
    ("var via perl", "SSH=/usr/bin/ssh\nperl -e 'alarm 9; exec @ARGV' \"$SSH\" -T saul true\n"),
    ("option only in a comment", "ssh saul true  # -o ControlPath=none\n"),
    ("option only in a later line", "ssh saul true\necho ControlPath=none\n"),
    ("option after the host", "ssh saul -o ControlPath=none true\n"),
    ("option in another segment", "ssh saul true; echo -F /dev/null\n"),
    ("option in an earlier segment", "echo -o ControlPath=none && ssh saul true\n"),
    ("second ssh in the line", "ssh -o ControlPath=none saul true; ssh saul true\n"),
    ("other ControlPath first", "ssh -o ControlPath=/tmp/x -o ControlPath=none saul true\n"),
    ("-S path first", "ssh -S /tmp/x -F /dev/null saul true\n"),
    ("-F other file", "ssh -F ~/.ssh/config saul true\n"),
    ("ControlPath=nonesuch", "ssh -o ControlPath=nonesuch saul true\n"),
    ("quoted binding unsafe", "SSH=\"/usr/bin/ssh\"\n$SSH saul true\n"),
    ("single-quoted binding unsafe", "SSH='ssh -o BatchMode=yes'\n$SSH saul true\n"),
    ("rsync -e in another segment", "rsync -a x saul:y; echo -e 'ssh -o ControlPath=none'\n"),
    ("rsync -e unsafe, option later", "rsync -e ssh -a x saul:y -o ControlPath=none\n"),
    ("unbalanced quote after ssh", "ssh -o ControlPath=none 'saul\n"),
    ("quoted tool name", "\"ssh\" saul true\n"),
    ("quoted tool name after exec", "exec '/usr/bin/ssh' saul true\n"),
    ("binding text in prose hides nothing", "echo \"sample SSH=ssh\"; ssh saul true\n"),
    ("/bin/ssh", "/bin/ssh saul true\n"),
    ("reassigned to /bin/ssh", "SSH=(ssh -o ControlPath=none)\nSSH=(/bin/ssh)\n\"${SSH[@]}\" saul true\n"),
    ("safe array used as a scalar", "SSH=(ssh -o ControlPath=none)\n\"$SSH\" saul true\n"),
    ("rsync -e with a safe array as a scalar", "RSH=(ssh -F /dev/null)\nrsync -e \"$RSH\" -a x saul:y\n"),
    ("scp -J", "scp -J jump -o ControlPath=none a saul:b\n"),
    ("ssh -J", "ssh -o ControlPath=none -J jump saul true\n"),
    ("ProxyJump option", "ssh -o ControlPath=none -o ProxyJump=jump saul true\n"),
    ("ProxyCommand option", "ssh -F /dev/null -o 'ProxyCommand nc %h %p' saul true\n"),
    ("-S none then -S path", "ssh -S none -S /tmp/socket saul true\n"),
    ("-F /dev/null then another -F", "ssh -F /dev/null -F ~/.ssh/config saul true\n"),
    # r4 (after the r3 delta read, 2026-12-09)
    ("all -F: a non-/dev/null -F before /dev/null", "ssh -F /tmp/config -F /dev/null saul true\n"),
    ("all -o ControlPath: none then a socket", "ssh -o ControlPath=none -o ControlPath=/tmp/socket saul true\n"),
    ("one finding per line (direct + variable)", "SSH=ssh\nssh saul true; \"$SSH\" saul true\n"),
    ("rsync -e safe binding plus -S", "RSH='/bin/ssh -S none'\nrsync -e \"$RSH -S /tmp/socket\" x saul:y\n"),
    ("quoted ssh inside $( )", "x=$(\"ssh\" saul true)\n"),
    ("quoted tool path with a space", "\"/tmp/with space/ssh\" saul true\n"),
    ("array element ${SSH[0]}", "SSH=(ssh -S none)\n\"${SSH[0]}\" saul true\n"),
    ("ANSI-C -o value with a tab", "ssh -S none -o $'ProxyJump\\tjump' saul true\n"),
    ("-o value with an expansion", "ssh -o \"ControlPath=$CP\" saul true\n"),
    ("safe binding used with -S after", "SSH='ssh -S none'\n$SSH -S /tmp/socket saul true\n"),
    ("unsafe option after the host", "ssh -o ControlPath=none saul -S /tmp/socket true\n"),
    ("proxy after the host", "ssh -F /dev/null saul -J jump true\n"),
    ("$HOME/bin/ssh", "$HOME/bin/ssh saul true\n"),
    ("backslashed ssh", "\\ssh saul true\n"),
    ("binding to a binding, unsafe", "SSH='ssh -S none'\nSSH2=\"$SSH -o ControlPath=/tmp/x\"\n$SSH2 saul true\n"),
    ("binding then ; then its use", "SSH=ssh; $SSH saul true\n"),
    ("binding inside a quoted $( )", "echo \"$(SSH=ssh; $SSH saul true)\"\n"),
    # final (the r4 read's probes, codex-school 2026-12-09, cut off before its report)
    ("options after a quoted $( )", "ssh -S none -p \"$(printf 22)\" -J jump example.invalid true\n"),
    ("destination from a quoted $( ), then -J", "ssh -S none \"$(printf example.invalid)\" -J jump true\n"),
    ("rsync: -e only inside another option's value", "rsync -a x example.invalid:y --exclude=\"foo -e 'ssh -S none' bar\"\n"),
    ("rsync: the last -e wins", "rsync -e 'ssh -S none' -e ssh x example.invalid:y\n"),
    ("array with a quoted ProxyJump", "SSH=(ssh -F /dev/null -o \"ProxyJump jump\")\n${SSH[@]} example.invalid true\n"),
    ("scp -S names another program", "scp -S /tmp/wrapper -o ControlPath=none x example.invalid:y\n"),
    ("options after a redirect, after the host", "ssh -S none example.invalid > o -J jump true\n"),
    ("rsync: a cluster with a value option before e", "rsync -Te 'ssh -S none' x example.invalid:y\n"),
    # final (agy gemini-4-hydrogen-high read of r4, 2026-12-09): its reproductions, unsafe
    ("NAME= ssh: an empty assignment, then ssh runs", "SSH= ssh example.invalid true\n"),
    ("env FOO= ssh", "env FOO= ssh example.invalid true\n"),
    ("rsync: -e, then a later --rsh= wins", "rsync -e 'ssh -S none' --rsh=ssh x example.invalid:y\n"),
    ("a ')' inside a quoted $( ) does not end it", "echo \"$(echo ')'; ssh example.invalid true)\"\n"),
    ("options after a here-string", "ssh -o ControlPath=none example.invalid <<< x -J jump true\n"),
    ("options after a >| redirect", "ssh -o ControlPath=none example.invalid >| /tmp/out -J jump true\n"),
    ("a quoted binding to a path with a space", "SSH=\"/tmp/with space/ssh\"\n\"$SSH\" example.invalid true\n"),
    ("nohup before a quoted tool", "nohup \"/usr/bin/ssh\" example.invalid true &\n"),
    ("-F /dev/null after the host does not make it safe", "ssh example.invalid -F /dev/null true\n"),
    ("bindings to bindings in any order", "S3=\"$S2\"\nS2=\"$SSH\"\nSSH=ssh\n$S3 example.invalid true\n"),
    ("an array used as a scalar in a binding", "SSH=(ssh -S none)\nSSH2=\"$SSH\"\n$SSH2 example.invalid true\n"),
    ("a quoted ${A[*]} is one word, not the options", "SSH=(ssh -S none)\n\"${SSH[*]}\" example.invalid true\n"),
    ("a subshell inside a quoted $( ) keeps it code", "echo \"$( (true); SSH=ssh; $SSH example.invalid true)\"\n"),
    ("-- before the host: what follows is the command", "ssh -- example.invalid -o ControlPath=none true\n"),
    # kept fail-closed on purpose (dispositions): the fence reads these by hand
    ("kept: a remote command quoted over several lines", "ssh -F /dev/null example.invalid \"printf '%s\\n'\nhello\"\n"),
    ("kept: a bound variable used as a plain argument", "SSH=ssh\necho \"$SSH\"\n"),
    ("kept: a bound variable in the remote command", "SSH=ssh\nssh -S none example.invalid printf \"%s\" \"$SSH\"\n"),
    ("kept: a later array element as the command", "SSH=(ssh -S none)\n\"${SSH[1]}\" example.invalid true\n"),
    ("kept: an ssh line in a heredoc body", "ssh -S none example.invalid true <<'EOF'\nssh example.invalid true\nEOF\n"),
    ("kept: a re-binding keeps the first, unsafe value", "SSH=ssh\nSSH=\"$SSH -S none\"\n$SSH example.invalid true\n"),
    ("kept: an escaped quote inside a quoted binding", "SSH=\"ssh -o \\\"ControlPath=none\\\"\"\n$SSH example.invalid true\n"),
]
CLEAR = [  # each must pass (rc 0, no finding)
    ("ControlPath=none", "ssh -o ControlPath=none saul true\n"),
    ("-F /dev/null", "/usr/bin/ssh -F /dev/null saul true\n"),
    ("continuation with option", "ssh -o BatchMode=yes \\\n  -o ControlPath=none saul true\n"),
    ("rsync -e with option", "rsync -e \"ssh -o ControlPath=none\" -a x y\n"),
    ("var bound safe array", "SSH=(ssh -o ControlPath=none -o BatchMode=yes)\n\"${SSH[@]}\" saul true\n"),
    ("var unsafe but use safe", "SSH=/usr/bin/ssh\n\"$SSH\" -F /dev/null -T saul true\n"),
    ("echo prose", "echo \"ssh rc 255 during the fetch\"\n"),
    ("single-quoted prose", "msg='ssh is down'\n"),
    ("comment", "# ssh saul.nersc.gov true\n"),
    ("trailing comment", "true  # then ssh saul\n"),
    ("command -v", "[ \"$(command -v ssh)\" = /usr/bin/ssh ] || exit 3\n"),
    ("ssh-keygen", "ssh-keygen -L -f cert.pub\n"),
    ("ssh_live function", "ssh_live saul true\n"),
    ("ssh in a path", "KEY=~/.ssh/nersc\n"),
    ("unsafe var only tested", "SSH=/usr/bin/ssh\n[ -x \"$SSH\" ] || exit 3\n"),
    ("unsafe var only in prose", "SSH=/usr/bin/ssh\necho \"REFUSED: no $SSH\"\n"),
    ("-oControlPath=none", "ssh -oControlPath=none saul true\n"),
    ("-F/dev/null", "ssh -F/dev/null saul true\n"),
    ("clustered -qF /dev/null", "ssh -qF /dev/null saul true\n"),
    ("-o 'ControlPath none'", "ssh -o 'ControlPath none' saul true\n"),
    ("-S none", "ssh -S none saul true\n"),
    ("-F /dev/null then other options", "ssh -F /dev/null -T -o BatchMode=yes saul true\n"),
    ("redirect before options", "ssh < s.sh -o ControlPath=none saul bash -s\n"),
    ("quoted binding safe", "SSH='/usr/bin/ssh -o ControlPath=none'\n$SSH saul true\n"),
    ("rsync -e safe string binding", "RSH='ssh -F /dev/null'\nrsync -e \"$RSH\" -a x saul:y\n"),
    ("ProxyJump=none ProxyCommand=none", "ssh -F /dev/null -o ProxyJump=none -o ProxyCommand=none -o ControlPath=none saul true\n"),
    ("two ControlPath=none", "ssh -o ControlPath=none -S none saul true\n"),
    ("array used whole", "SSH=(/bin/ssh -o ControlPath=none)\n\"${SSH[@]}\" saul true\n"),
    ("quoted ssh as prose", "echo \"ssh\" is down\n"),
    ("two ssh, both safe", "ssh -o ControlPath=none a true && ssh -F /dev/null b true\n"),
    ("2>&1 after the host", "ssh -o ControlPath=none saul true 2>&1 | tee x\n"),
    # r4
    ("prose binding does not taint a real one", "echo \"sample RSH=(ssh -S none)\"\nRSH='ssh -S none'\nrsync -e \"$RSH\" x saul:y\n"),
    ("option none after the host, safe before", "ssh -o ControlPath=none saul -o ControlPath=none true\n"),
    ("binding to a safe binding", "SSH='ssh -S none'\nSSH2=\"$SSH -o BatchMode=yes\"\n$SSH2 saul true\n"),
    ("-o KEY<tab>VALUE literal", "ssh -o 'ControlPath\tnone' saul true\n"),
    ("safe ssh, $( ) in the quoted remote command", "ssh -o ControlPath=none saul \"ls $(printf '%q' \"$R\")\" > o\n"),
    ("ssh in quoted prose", "echo \"then ssh saul to check\"\n"),
    ("remote command with its own -S flag", "ssh -o ControlPath=none saul ls -S /tmp\n"),
    ("rsync -e safe binding plus safe option", "RSH='ssh -F /dev/null'\nrsync -e \"$RSH -o BatchMode=yes\" x saul:y\n"),
    # final
    ("escaped parentheses in an option", "ssh -p 22 -o User=alice\\(test\\) -S none example.invalid true\n"),
    ("rsync -ae cluster", "rsync -ae 'ssh -F /dev/null' x example.invalid:y\n"),
    ("rsync -e with a quoted path holding a space", "rsync -e \"'/tmp/with space/ssh' -S none\" x example.invalid:y\n"),
    ("rsync --rsh=", "rsync --rsh='ssh -S none' x example.invalid:y\n"),
    ("scp -S an ssh", "scp -S /usr/bin/ssh -o ControlPath=none x example.invalid:y\n"),
    ("array unquoted under IFS=:", "IFS=:\nSSH=(ssh -o ControlPath=none)\n${SSH[@]} example.invalid true\n"),
    ("${SSH:-ssh} with its own options", "SSH=ssh\n\"${SSH:-ssh}\" -S none example.invalid true\n"),
    ("nested quoted $( ) with a safe ssh", "x=\"$(printf '%s' \"$(ssh -S none example.invalid true)\")\"\n"),
    ("ssh -M with -F /dev/null", "ssh -M -F /dev/null example.invalid true\n"),
    ("a parenthesis in a quoted remote command", "ssh -S none example.invalid \"(printf x)\"\n"),
    ("binding with an embedded quoted option", "SSH='ssh -o \"ControlPath none\"'\nrsync -e \"$SSH\" x example.invalid:y\n"),
    ("a $( ) holding the remote command", "ssh -o ControlPath=none saul \"$(printf '%s' ls)\" > o\n"),
    ("a lone escaped ) before the options", "ssh -o User=a\\) -S none example.invalid true\n"),
    # final (agy read of r4): safe inputs r4 refused
    ("${SSH2}, a longer name, is not $SSH", "SSH=\"ssh -S none\"\nSSH2=\"$SSH -o BatchMode=yes\"\n\"${SSH2}\" example.invalid true\n"),
    ("${SSH_HOST} as the host", "SSH=\"ssh -S none\"\nSSH_HOST=example.invalid\nssh -S none \"${SSH_HOST}\" true\n"),
    ("${SSH_HOST} in prose", "SSH=\"ssh -S none\"\nprintf '%s\\n' \"${SSH_HOST}\"\n"),
    ("rsync --rsh \"$RSH\" with rsync's own -o", "RSH=\"ssh -F /dev/null\"\nrsync --rsh \"$RSH\" -o -a x example.invalid:y\n"),
    ("rsync --rsh \"$RSH\" with rsync's own -S", "RSH=\"ssh -F /dev/null\"\nrsync --rsh \"$RSH\" -S x example.invalid:y\n"),
    ("-- before the host", "ssh -o ControlPath=none -- example.invalid -J jump\n"),
    ("-- after the host", "ssh -o ControlPath=none example.invalid -- -S /tmp/x\n"),
    ("an array of one quoted path", "SSH=(\"/usr/bin/ssh\")\n\"${SSH[@]}\" -S none example.invalid true\n"),
    ("an -o keyword with a digit", "ssh -o ControlPath=none -o PKCS11Provider=none example.invalid true\n"),
    ("${A[0]} of a string, unquoted, splits", "SSH='ssh -S none'\n${SSH[0]} example.invalid true\n"),
    ("an escaped ( before a quoted word", "echo a\\(\"ssh\" example.invalid\n"),
]
for name, text in STOP:
    check("gate STOP: " + name, gate(text), (1, 1))
for name, text in CLEAR:
    check("gate CLEAR: " + name, gate(text), (0, 0))
r = subprocess.run([sys.executable, "-I", GATE, "/nonexistent/x.sh"], capture_output=True, text=True)
check("gate unreadable file -> 2", r.returncode, 2)
r = subprocess.run([sys.executable, "-I", GATE], capture_output=True, text=True)
check("gate no args -> 2", r.returncode, 2)


def over(ledger, t0, t1):
    with tempfile.NamedTemporaryFile("w", suffix=".tsv", delete=False) as f:
        f.write(ledger)
    r = subprocess.run([sys.executable, "-I", OVER, f.name, t0, t1], capture_output=True, text=True)
    os.unlink(f.name)
    return r.returncode, [l for l in r.stdout.splitlines()[1:]] if r.returncode == 0 else r.stdout


A, B = "ACK-COV2D-A-1", "ACK-COV2D-B-2"
L = "\n".join([
    "2026-12-09T01:00:00Z\tOPEN\t%s\tlane=x" % A,
    "2026-12-09T01:00:05Z\tHELD\t%s\tlaunch_by=x" % A,
    "2026-12-09T01:30:00Z\tOPEN\t%s\tlane=y" % B,
    "2026-12-09T01:40:00Z\tREGISTER\t%s\t62899491:enspilot_main" % A,
    "2026-12-09T01:40:01Z\tRELEASE\t%s\t-" % A,
    "2026-12-09T01:50:00Z\tDROPPED\t%s\t-" % B,
    "2026-12-09T03:00:00Z\tTERMINAL\t-\t62899491:enspilot_main",
]) + "\n"
W_A = "window %s 2026-12-09T01:00:00Z..2026-12-09T01:40:01Z" % A
W_B = "window %s 2026-12-09T01:30:00Z..2026-12-09T01:50:00Z" % B
J = "job 62899491:enspilot_main 2026-12-09T01:00:00Z..2026-12-09T03:00:00Z"   # from its token's OPEN
check("overlap: all three", over(L, "2026-12-09T00:00:00Z", "2026-12-09T04:00:00Z"), (0, [W_A, W_B, J]))
check("overlap: only the job after both windows", over(L, "2026-12-09T02:00:00Z", "2026-12-09T02:10:00Z"), (0, [J]))
check("overlap: before everything", over(L, "2026-12-08T00:00:00Z", "2026-12-08T23:00:00Z"), (0, []))
check("overlap: touching an end counts", over(L, "2026-12-09T01:50:00Z", "2026-12-09T01:50:00Z"), (0, [W_B, J]))
check("overlap: touching a start counts (the job starts at its token's OPEN)", over(L, "2026-12-08T00:00:00Z", "2026-12-09T01:00:00Z"), (0, [W_A, J]))
check("overlap: after the job ended", over(L, "2026-12-09T03:00:01Z", "2026-12-09T05:00:00Z"), (0, []))
L_open = L.rsplit("2026-12-09T03:00:00Z", 1)[0]
check("overlap: a job not terminal stays open", over(L_open, "2026-12-10T00:00:00Z", "2026-12-10T01:00:00Z"),
      (0, ["job 62899491:enspilot_main 2026-12-09T01:00:00Z..open"]))
L_held = "2026-12-09T01:00:00Z\tOPEN\t%s\tlane=x\n" % A
check("overlap: a window never released stays open", over(L_held, "2026-12-11T00:00:00Z", "2026-12-11T00:00:00Z"),
      (0, ["window %s 2026-12-09T01:00:00Z..open" % A]))
L_retry = ("2026-12-09T01:00:00Z\tOPEN\t%s\t-\n2026-12-09T01:01:00Z\tREGISTER\t%s\t1:x\n"
           "2026-12-09T01:02:00Z\tREGISTER\t%s\t1:x\n2026-12-09T01:02:01Z\tRELEASE\t%s\t-\n" % (A, A, A, A))
check("overlap: a retried release's repeated REGISTER is kept once", over(L_retry, "2026-12-09T05:00:00Z", "2026-12-09T05:00:00Z"),
      (0, ["job 1:x 2026-12-09T01:00:00Z..open"]))
BAD = [
    ("3 fields", "2026-12-09T01:00:00Z\tOPEN\t%s\n" % A),
    ("bad event", "2026-12-09T01:00:00Z\tSTART\t%s\t-\n" % A),
    ("bad time", "2026-12-09 01:00:00\tOPEN\t%s\t-\n" % A),
    ("bad token", "2026-12-09T01:00:00Z\tOPEN\tACK-X\t-\n"),
    ("opened twice", "2026-12-09T01:00:00Z\tOPEN\t%s\t-\n2026-12-09T01:01:00Z\tOPEN\t%s\t-\n" % (A, A)),
    ("release unopened", "2026-12-09T01:00:00Z\tRELEASE\t%s\t-\n" % A),
    ("released twice", "2026-12-09T01:00:00Z\tOPEN\t%s\t-\n2026-12-09T01:01:00Z\tRELEASE\t%s\t-\n2026-12-09T01:02:00Z\tDROPPED\t%s\t-\n" % (A, A, A)),
    ("terminal unregistered", "2026-12-09T01:00:00Z\tTERMINAL\t-\t1:x\n"),
    ("register outside any window", "2026-12-09T01:00:00Z\tREGISTER\t%s\t1:x\n" % A),
    ("register after its release", "2026-12-09T01:00:00Z\tOPEN\t%s\t-\n2026-12-09T01:01:00Z\tRELEASE\t%s\t-\n2026-12-09T01:02:00Z\tREGISTER\t%s\t1:x\n" % (A, A, A)),
    ("same id under another token", "2026-12-09T01:00:00Z\tOPEN\t%s\t-\n2026-12-09T01:00:01Z\tOPEN\t%s\t-\n2026-12-09T01:01:00Z\tREGISTER\t%s\t1:x\n2026-12-09T01:02:00Z\tREGISTER\t%s\t1:x\n" % (A, B, A, B)),
    ("same id another name", "2026-12-09T01:00:00Z\tOPEN\t%s\t-\n2026-12-09T01:01:00Z\tREGISTER\t%s\t1:x\n2026-12-09T01:02:00Z\tREGISTER\t%s\t1:y\n" % (A, A, A)),
    ("register bad pair", "2026-12-09T01:00:00Z\tOPEN\t%s\t-\n2026-12-09T01:00:01Z\tREGISTER\t%s\t1:X\n" % (A, A)),
    ("terminal twice", "2026-12-09T01:00:00Z\tOPEN\t%s\t-\n2026-12-09T01:01:00Z\tREGISTER\t%s\t1:x\n2026-12-09T01:02:00Z\tTERMINAL\t-\t1:x\n2026-12-09T01:03:00Z\tTERMINAL\t-\t1:x\n" % (A, A)),
    ("back in time", "2026-12-09T02:00:00Z\tOPEN\t%s\t-\n2026-12-09T01:00:00Z\tOPEN\t%s\t-\n" % (A, B)),
    ("held unopened", "2026-12-09T01:00:00Z\tHELD\t%s\t-\n" % A),
]
for name, text in BAD:
    check("overlap refuses: " + name, over(text, "2026-12-09T00:00:00Z", "2026-12-10T00:00:00Z")[0], 2)
check("overlap refuses T0 > T1", over(L, "2026-12-10T00:00:00Z", "2026-12-09T00:00:00Z")[0], 2)
check("overlap refuses a bad T0", over(L, "2026-12-09", "2026-12-10T00:00:00Z")[0], 2)
r = subprocess.run([sys.executable, "-I", OVER, "/nonexistent.tsv", "2026-12-09T00:00:00Z", "2026-12-10T00:00:00Z"], capture_output=True, text=True)
check("overlap unreadable ledger -> 2", r.returncode, 2)
print("ALL PASS" if fails == 0 else "SOME FAILED (%d)" % fails)
sys.exit(1 if fails else 0)
