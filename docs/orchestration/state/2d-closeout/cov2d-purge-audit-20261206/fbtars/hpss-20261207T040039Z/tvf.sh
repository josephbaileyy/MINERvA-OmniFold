set -o pipefail
hsi -q "get - : /home/j/josephrb/ibucovf-fetchbulk-tars-20261206/fetch-bulk-tars-20261206T235621Z.tar.part" < /dev/null | tar -tvf -
