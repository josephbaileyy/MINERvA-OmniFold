set -o pipefail
hsi -q "get - : /home/j/josephrb/ibucovf-peta-records-20261201/ibucovf-peta-records-20261130-20261201.tar.part" < /dev/null | tar -tvf -
