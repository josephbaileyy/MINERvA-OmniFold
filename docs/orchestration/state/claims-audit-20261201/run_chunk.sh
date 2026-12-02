#!/bin/bash
C=$1
cd "$C" && ~/.grok/bin/grok --cwd "$C" -m grok-4.7 --reasoning-effort high --permission-mode bypassPermissions --sandbox read-only -p "$(cat $C/prompt.txt)" > $C/out.txt 2> $C/stderr.txt
echo "rc=$?" > $C/rc.txt
