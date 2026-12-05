#!/bin/sh
set -eu

script_dir=$(CDPATH= cd "$(dirname "$0")" && pwd -P)
for python_command in python3 python; do
    if command -v "$python_command" >/dev/null 2>&1 &&
        "$python_command" -c 'import sys; sys.exit(sys.version_info < (3, 11))' >/dev/null 2>&1; then
        exec "$python_command" "$script_dir/installers/interactive.py" uninstall "$@"
    fi
done
printf '%s\n' 'rd-skills requires Python 3.11 or newer on PATH.' >&2
exit 1
