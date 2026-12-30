#!/bin/bash
# Starts upload.py so that nothing has to be typed but the token:   bash start.sh        the real upload
#                                                                   bash start.sh test   the rehearsal on Zenodo's test site
# A number from 1 to 12 behind it says how many files are sent at once (bash start.sh 8); without one it's three. It counts only for a new start, not for one that runs.
# It runs in a session of its own and goes on when the window is closed. The same line shows it again, or starts it again if it has ended.
# records.json and STATE.json (records-test.json, STATE-test.json) lie next to this file, and the log too. The token is in none of them.
here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd) || exit 2
what=real at_once=3 inside=""
for word in "$@"; do
    case $word in
        test | real) what=$word ;;
        [1-9] | 1[0-2]) at_once=$word ;;
        inside) inside=yes ;;
        *) echo "STOP: only \"test\" and a number from 1 to 12 can stand behind start.sh"; exit 2 ;;
    esac
done
case $what in
    real) end="" flag="" name=weights-upload ;;
    test) end="-test" flag="--sandbox" name=weights-upload-test ;;
esac
if [ ! -f "$here/records$end.json" ]; then echo "STOP: $here/records$end.json isn't there"; exit 2; fi

if [ -z "$inside" ]; then
    if command -v screen > /dev/null; then
        there=""
        while read -r line; do
            case $line in *".$name"[[:space:]]*tached*) there=yes ;; esac         # Attached or Detached, not Dead
        done <<< "$(screen -ls 2> /dev/null)"
        if [ -n "$there" ]; then exec screen -x "$name"; fi
        exec screen -S "$name" bash "$here/start.sh" "$what" "$at_once" inside
    elif command -v tmux > /dev/null; then
        exec tmux new-session -A -s "$name" bash "$here/start.sh" "$what" "$at_once" inside
    fi
    echo "This machine has neither screen nor tmux: PLEASE LEAVE THIS WINDOW OPEN until the last line says DONE."
fi

for py in /global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3 python3; do
    if "$py" -c 'import ssl, sys; sys.exit(sys.version_info < (3, 9))' 2> /dev/null; then break; fi
    py=""
done
if [ -z "$py" ]; then echo "STOP: no Python 3.9 or newer here"; read -r -p "Enter closes this window. "; exit 2; fi

echo "Upload to Zenodo ($what, $at_once files at once), on $(hostname). Once it runs you may close this window; the same line shows it again."
echo "Every minute it says \"still running\". At the end it says DONE, or what is wrong; then the same line goes on where it stopped."
trap : INT                                             # Ctrl-C stops upload.py, and its last line stays to be read
"$py" -I -B "$here/upload.py" "$here/records$end.json" "$here/STATE$end.json" "--at-once=$at_once" $flag | tee -i -a "$here/upload$end.log"
rc=${PIPESTATUS[0]}
read -r -p "Enter closes this window. "
exit "$rc"
