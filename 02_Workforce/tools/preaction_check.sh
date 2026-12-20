#!/bin/sh
# AUTONUITY pre-action check (Claude Code PreToolUse hook).
# If the check itself cannot run, actions by agents, shell commands, web access and agent starts are blocked (fail closed).
IN=$(cat)
OUT=$(printf '%s' "$IN" | /usr/bin/python3 -I "$(dirname "$0")/preaction_check.py" 2>/dev/null)
RC=$?
if [ "$RC" -eq 0 ]; then
  [ -n "$OUT" ] && printf '%s\n' "$OUT"
  exit 0
fi
if printf '%s' "$IN" | grep -Eq '"agent_type"[[:space:]]*:[[:space:]]*"|"tool_name"[[:space:]]*:[[:space:]]*"(Bash|Agent|Task|WebFetch|WebSearch)"'; then
  echo "AUTONUITY pre-action check could not run, so this action is blocked (fail closed)." >&2
  exit 2
fi
exit 0
