#!/bin/bash
while [ "$1" != "--" ]; do
  [ "$1" = "--chdir" ] && cd "$2"
  shift
done
shift
exec "$@"
