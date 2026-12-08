set -e
hsi -q "mv /home/j/josephrb/ibucovf-peta-records-20261201/ibucovf-peta-records-20261130-20261201.tar.part /home/j/josephrb/ibucovf-peta-records-20261201/ibucovf-peta-records-20261130-20261201.tar" < /dev/null
hsi -q "ls -l /home/j/josephrb/ibucovf-peta-records-20261201/ibucovf-peta-records-20261130-20261201.tar" < /dev/null
hpssquota < /dev/null
echo MV-DONE
