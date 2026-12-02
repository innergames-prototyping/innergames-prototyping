#!/usr/bin/env bash
# Runs every run-*/run.sh in a game folder in parallel, non-interactively and in auto mode, with the
# same prompt as the manual runs. Session output (cost, time, final reply) and available memory go to
# <game>/logs/. A run still going after three hours is stopped, so an unattended batch always ends.
game=$(realpath "$1")
prompt='please extract the pdfs in this folder, store the results and mention an estimation of the cost (orchestration + subagents) at the end. Good luck!'
mkdir -p "$game/logs"
pids=()
for r in "$game"/run-*/; do
  n=$(basename "$r")
  (
    date -Is > "$game/logs/$n.start"
    timeout --kill-after=60 3h "$r/run.sh" -p "$prompt" --permission-mode auto --output-format json \
      > "$game/logs/$n.json" 2> "$game/logs/$n.err" < /dev/null
    echo $? > "$game/logs/$n.exit"
    date -Is > "$game/logs/$n.end"
  ) &
  pids+=($!)
done
while sleep 10; do echo "$(date +%T) $(free -m | awk 'NR==2{print $7}')" >> "$game/logs/mem.txt"; done &
logger=$!
wait "${pids[@]}"
kill $logger
