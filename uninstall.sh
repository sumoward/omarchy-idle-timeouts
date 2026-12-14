#!/bin/bash
set -euo pipefail

bin=$HOME/.local/bin/omarchy-idle-timeouts
program=$HOME/.local/share/omarchy-idle-timeouts/omarchy-idle-timeouts
plugin=sumoward.idle-timeouts

if [[ -L $bin && $(readlink -- "$bin") == "$program" ]]; then
  rm -f -- "$bin" "$program"
  rmdir -- "${program%/*}" 2>/dev/null || true
fi

if [[ -e $HOME/.config/omarchy/plugins/$plugin ]]; then
  omarchy plugin remove "$plugin" --yes
fi

printf 'Removed Omarchy Idle Timeouts. Your ~/.config/omarchy/shell.json was preserved.\n'
