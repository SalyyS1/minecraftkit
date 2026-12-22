#!/bin/bash
# Healthy = the server answers a real server list ping. An open port alone also exists while Paper hangs.
exec 3<>"/dev/tcp/127.0.0.1/${INNER_PORT:-25565}" || exit 1
# Handshake (protocol -1, host "localhost", next state 1) followed by a status request.
printf '\x13\x00\xff\xff\xff\xff\x0f\x09localhost\x63\xdd\x01\x01\x00' >&3
head -c 40 <&3 | grep -aq '{"'
