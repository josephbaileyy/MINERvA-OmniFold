set -e
hsi -q "mv /home/j/josephrb/ibucovf-fetchbulk-tars-20261206/fetch-bulk-tars-20261206T235621Z.tar.part /home/j/josephrb/ibucovf-fetchbulk-tars-20261206/fetch-bulk-tars-20261206T235621Z.tar" < /dev/null
hsi -q "ls -l /home/j/josephrb/ibucovf-fetchbulk-tars-20261206/fetch-bulk-tars-20261206T235621Z.tar" < /dev/null
hpssquota < /dev/null
echo MV-DONE
