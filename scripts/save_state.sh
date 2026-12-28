#!/usr/bin/env bash
# Save the pipeline state to the state repository after a refresh.
#
# Used by the scheduled workflow and by scripts/local_refresh.sh, so both save
# the same way. Each save is one parentless commit that replaces the branch;
# the five newest are kept as snapshots/* branches to roll back to. Snapshot
# names are UTC timestamps, so they sort by age whichever machine wrote them.
#
#   save_state.sh <state checkout> <review.json> <label for the commit message>
#
# STATE_DIR must be the state directory inside that checkout. Pushing uses the
# checkout's own credentials (the caller sets them up).
set -euo pipefail

checkout=${1:?state checkout directory}
report=${2:?path to review.json}
label=${3:?label for the commit message}
: "${STATE_DIR:?set STATE_DIR to the pipeline state directory}"

python3 "$(dirname "$0")/state_snapshot.py" "$STATE_DIR"

cd "$checkout"
mkdir -p report
cp "$report" report/review.json
branch=$(git symbolic-ref --short HEAD)
snapshot=$(date -u +snapshots/%Y%m%dT%H%M%SZ)
git checkout --quiet --orphan next
git add --all
git -c user.name="schedule refresh" -c user.email="noreply@github.com" \
  commit --quiet -m "State after $label"
git push --quiet --atomic --force origin "next:refs/heads/$branch" "next:refs/heads/$snapshot"
git ls-remote --heads origin 'refs/heads/snapshots/*' | cut -f2 | sort | head -n -5 |
  while read -r old; do git push --quiet origin ":$old"; done
echo "Saved as $snapshot"
