#!/usr/bin/env bash
# testrunner.sh - prints progress lines with a percentage, then asks for input.

set -euo pipefail

for i in 1 10 25 50 75 90 100; do
    printf '[%3d%%] step %s ...\n' "$i" "$i"
    sleep 0.3
done

echo
# `|| answer=""` keeps the script alive when stdin is closed/EOF (e.g. cancelled)
read -rp "Type something (or just press Enter to skip): " answer || answer=""

if [[ -n "$answer" ]]; then
    echo "You said: $answer"
else
    echo "No input given - all done!"
fi
