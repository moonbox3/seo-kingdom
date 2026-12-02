#!/usr/bin/env bash
# Symlink every skills/<name> into Codex as seo-<name>. Safe to re-run.
# Claude Code loads these skills through the seo-kingdom plugin instead
# (see README), which gives them the /seo-kingdom:<name> prefix.
set -euo pipefail
K="$(cd "$(dirname "$0")/.." && pwd)"
dest="$HOME/.codex/skills"
mkdir -p "$dest"
for s in "$K"/skills/*/; do
  name="seo-$(basename "$s")"
  link="$dest/$name"
  if [ -e "$link" ] && [ ! -L "$link" ]; then
    echo "skip  $link (exists and is not a symlink)"; continue
  fi
  ln -sfn "${s%/}" "$link"
  echo "link  $link -> ${s%/}"
done
