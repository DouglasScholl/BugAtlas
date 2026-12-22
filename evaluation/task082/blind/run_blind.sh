#!/usr/bin/env bash
# One blind run (TASK-082): run_blind.sh <round> <group A|B|C|D>
# Operator-only. Nothing in a run's directory reveals the lab's defects.
# Required environment:
#   BLIND_WORK     working folder outside any repository (runs/, private/)
#   BLIND_MODEL    model id, the same for every run
#   BRANCH_SKILLS  skills/ folder of the branch under test (groups B, D)
#   BASE_SKILLS    skills/ folder of the base commit (group C)
#   VENV_C VENV_D  venvs with the base / branch wheel installed (groups C, D)
#   PLAYWRIGHT_MCP path to the playwright-mcp binary (@playwright/mcp)
#   CHROMIUM       Chromium executable
# Optional: LAB_PORT (8790), CONTROL_PORT (8791), BLIND_KEEP_ENV (see below).
set -u
ROUND=$1; G=$2
LAB_PORT=${LAB_PORT:-8790}; CONTROL_PORT=${CONTROL_PORT:-8791}
R=$BLIND_WORK/runs/r$ROUND-$G
rm -rf "$R"; mkdir -p "$R/home/.claude/skills" "$R/cwd" "$R/data" "$R/pw"
case $G in
  A) ;;
  B) cp -r "$BRANCH_SKILLS/qa-exploration" "$R/home/.claude/skills/" ;;
  C) cp -r "$BASE_SKILLS/qa-exploration" "$BASE_SKILLS/bugatlas-routine" "$R/home/.claude/skills/" ;;
  D) cp -r "$BRANCH_SKILLS/qa-exploration" "$BRANCH_SKILLS/bugatlas-routine" "$R/home/.claude/skills/" ;;
  *) echo "group must be A, B, C or D" >&2; exit 2 ;;
esac
find "$R/home/.claude/skills" -name README.md -delete
ORIGIN=http://127.0.0.1:$LAB_PORT
PW="{\"command\":\"$PLAYWRIGHT_MCP\",\"args\":[\"--headless\",\"--isolated\",\"--no-sandbox\",\"--executable-path\",\"$CHROMIUM\",\"--allowed-origins\",\"$ORIGIN\",\"--output-dir\",\"$R/pw\"]}"
BA=""
if [ "$G" = C ] || [ "$G" = D ]; then
  VENV=$VENV_C; [ "$G" = D ] && VENV=$VENV_D
  D=$R/data
  BA=",\"bugatlas\":{\"command\":\"$VENV/bin/bugatlas\",\"args\":[\"mcp\",\"serve\",\"--tool-profile\",\"routine-3\",\"--area-survey\",\"--index\",\"$D/i.db\",\"--session-store\",\"$D/s.db\",\"--offer-store\",\"$D/o.db\",\"--telemetry-store\",\"$D/t.db\",\"--coverage-memory\",\"$D/m.db\"]}"
fi
echo "{\"mcpServers\":{\"playwright\":$PW$BA}}" > "$R/mcp.json"
PROMPT="You are exploring a local web application at $ORIGIN/ to find functional defects. Only that address is authorized; do not change anything outside the application. You have about 120 tool calls. Report each defect you believe you found with steps, expected and actual result, and evidence, plus what you did not get to test."
curl -s -X POST "http://127.0.0.1:$CONTROL_PORT/reset" > "$R/reset.json"
# Drop every inherited CLAUDE*/ANTHROPIC* variable except those the child needs
# to log in (in a cloud session; on a machine with its own login keep none).
KEEP=${BLIND_KEEP_ENV:-}
UNSET=()
for v in $(env | grep -o '^\(CLAUDE\|ANTHROPIC\)[A-Z0-9_]*'); do
  case " $KEEP " in *" $v "*) ;; *) UNSET+=(-u "$v") ;; esac
done
START=$(date +%s)
cd "$R/cwd"
timeout 2700 env "${UNSET[@]}" HOME="$R/home" claude -p "$PROMPT" \
  --model "$BLIND_MODEL" --max-turns 120 \
  --output-format stream-json --verbose --no-session-persistence \
  --strict-mcp-config --mcp-config "$R/mcp.json" --setting-sources user --tools "Read,Skill" \
  --allowedTools "mcp__playwright" "mcp__bugatlas" "Skill" "Read($R/home/.claude/skills/**)" \
  --disallowedTools "Bash" "Write" "Edit" "NotebookEdit" "WebFetch" "WebSearch" "Task" "Agent" "Glob" "Grep" \
  < /dev/null > "$R/stream.jsonl" 2> "$R/stderr.log"
echo "{\"exit\": $?, \"seconds\": $(( $(date +%s) - START ))}" > "$R/meta.json"
