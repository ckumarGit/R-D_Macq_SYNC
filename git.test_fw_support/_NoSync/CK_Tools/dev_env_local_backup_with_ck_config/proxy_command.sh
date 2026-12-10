#!/bin/bash
function get_bastion() {
  
if [[ ! -z $(echo $1 | grep "^.*\.non.\c1\.macquarie\.com$") ]]
then
   echo bastion.core.`echo $1 | awk -F. '{print $(NF-4)}'`.non.c1.macquarie.com
elif [[ ! -z $(echo $1 | grep "^.*\.c1\.macquarie\.com$") ]]
then
  echo bastion.core.`echo $1 | awk -F. '{print $(NF-3)}'`.c1.macquarie.com
else
   awk -v ip=$1 '
       function aton(addr)
       {
           split(addr,parts,".")
           parts[1]
           n = 0
           for (i = 1; i <=4;i++)
               n = n*256 + parts[i]
           return n
       }
       BEGIN { ipasn=aton(ip) }
       ipasn >= aton($1) && ipasn <= aton($2) { printf "%s",$3 }
   ' << END_CONFIG
   10.160.0.1 10.160.127.254 bastion.core.syd.c1.macquarie.com
   172.18.0.1 172.18.0.254 bastion.core.syd.c1.macquarie.com
   10.160.128.1 10.160.255.254 bastion.core.syd.non.c1.macquarie.com
   172.18.2.1 172.18.2.254 bastion.core.syd.non.c1.macquarie.com
   10.161.0.1 10.161.127.254 bastion.core.syd.c1.macquarie.com
   172.18.4.1 172.18.4.254 bastion.core.syd.c1.macquarie.com
   10.161.128.1 10.161.255.254 bastion.core.syd.non.c1.macquarie.com
   10.164.128.1 10.164.255.254 bastion.core.syd.non.c1.macquarie.com
   172.18.6.1 172.18.6.254 bastion.core.syd.non.c1.macquarie.com
   10.162.0.1 10.162.127.254 bastion.core.iad.c1.macquarie.com
   172.18.8.1 172.18.8.254 bastion.core.iad.c1.macquarie.com
   10.162.128.1 10.162.255.254 bastion.core.iad.non.c1.macquarie.com
   172.18.10.1 172.18.10.254 bastion.core.iad.non.c1.macquarie.com
   10.163.0.1 10.163.127.254 bastion.core.iad.c1.macquarie.com
   172.18.12.1 172.18.12.254 bastion.core.iad.c1.macquarie.com
   10.163.128.1 10.163.255.254 bastion.core.iad.non.c1.macquarie.com
   172.18.18.1 172.18.18.254 bastion.core.iad.non.c1.macquarie.com
   10.166.0.1 10.166.127.254 bastion.core.dub.c1.macquarie.com
   172.18.24.1 172.18.24.254 bastion.core.dub.c1.macquarie.com
   10.166.128.1 10.166.255.254 bastion.core.dub.non.c1.macquarie.com
   172.18.26.1 172.18.26.254 bastion.core.dub.non.c1.macquarie.com
   10.167.0.1 10.167.127.254 bastion.core.dub.c1.macquarie.com
   172.18.28.1 172.18.28.254 bastion.core.dub.c1.macquarie.com
   10.167.128.1 10.167.255.254 bastion.core.dub.non.c1.macquarie.com
   172.18.30.1 172.18.30.254 bastion.core.dub.non.c1.macquarie.com
   10.165.0.1 10.165.127.254 bastion.core.syd.c1.macquarie.com
   10.165.128.1 10.165.255.254 bastion.core.syd.non.c1.macquarie.com
END_CONFIG
fi
}
HOST=$1
PORT=$2
  
if [ "${3}" != "" ]; then
  ARTURO_SERVICE="${3}"
elif [ -z "${ARTURO_SERVICE}" ]; then
 echo 'ARTURO_SERVICE variable is not defined' >&2
 exit 1
fi
  
BASTION=$(get_bastion "$HOST")
COMMAND="ssh -q $ARTURO_SERVICE@$BASTION nc ${HOST} ${PORT}"
echo "${COMMAND}" >&2
exec $COMMAND

