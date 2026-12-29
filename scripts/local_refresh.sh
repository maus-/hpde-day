#!/usr/bin/env bash
# The scheduled refresh, run from a machine you control instead of a hosted
# runner: restore the saved state, collect and publish, save the state, then
# push the built page to the branch that .github/workflows/deploy-page.yml
# deploys. Some organizer sites refuse hosted runners; a home connection
# reaches them.
#
# Run from a checkout kept only for this job (deploy/systemd/ updates it before
# each run). Settings come from the environment:
#
#   STATE_REPOSITORY   SSH URL of the private state repository
#   STATE_KEY          private key file allowed to write to it
#   PAGE_REPOSITORY    SSH URL of this repository
#   PAGE_KEY           private key file allowed to push to it
#   PAGE_BRANCH        branch the page is pushed to (default: published)
#   WORK_DIR           scratch space (default: ~/.local/share/schedule-refresh)
#   OPENAI_API_KEY, ENRICH, REFETCH, LLM_MAX_CALLS, LLM_BUDGET_USD,
#   ENRICHMENT_MAX_EVENTS, GOATCOUNTER_SITE   as in scripts/refresh.sh
#   PUBLISH            "false" to build and report only; nothing is saved or pushed
#
# A failure at any step stops the run before the page is pushed, so the page
# that is already live stays up.
set -euo pipefail

: "${STATE_REPOSITORY:?set STATE_REPOSITORY to the state repository SSH URL}"
: "${STATE_KEY:?set STATE_KEY to the key file for the state repository}"
: "${PAGE_REPOSITORY:?set PAGE_REPOSITORY to this repository SSH URL}"
: "${PAGE_KEY:?set PAGE_KEY to the key file for this repository}"

site=$(cd "$(dirname "$0")/.." && pwd)
work=${WORK_DIR:-$HOME/.local/share/schedule-refresh}
page_branch=${PAGE_BRANCH:-published}
mkdir -p "$work"

# One refresh at a time: two runs must never race to save state.
exec 9>"$work/refresh.lock"
if ! flock -n 9; then
  echo "Another refresh is already running; this one stops." >&2
  exit 1
fi

ssh_with() { printf 'ssh -i %q -o IdentitiesOnly=yes -o BatchMode=yes' "$1"; }

# Always start from what was last saved, never from what a failed run left behind.
rm -rf -- "$work/state"
GIT_SSH_COMMAND=$(ssh_with "$STATE_KEY") \
  git clone --quiet --depth 1 "$STATE_REPOSITORY" "$work/state"
export STATE_DIR="$work/state/cache"
export REPORT_DIR="$work/report"
if [ ! -s "$STATE_DIR/events.sqlite3" ]; then
  echo "No saved state in the state repository. Calendar IDs depend on it, so this run stops instead of starting over." >&2
  exit 1
fi
echo "Saved state restored: $(du -sh "$STATE_DIR" | cut -f1)"

cd "$site"
uv sync --frozen --quiet
scripts/refresh.sh

test -s public/index.html
if [ -n "${OPENAI_API_KEY:-}" ] &&
  grep -rqF -f <(printf '%s\n' "$OPENAI_API_KEY") public "$STATE_DIR" "$REPORT_DIR"; then
  echo "The API key appears in generated files; nothing was saved or pushed." >&2
  exit 1
fi
python3 scripts/run_summary.py "$REPORT_DIR/review.json" public | tee "$work/last-summary.md"

if [ "${PUBLISH:-true}" != "true" ]; then
  echo "PUBLISH is off: state not saved, page not pushed."
  exit 0
fi

pipeline=$(git rev-parse --short HEAD)

# State first, so a page is never live without the history behind its calendar IDs.
GIT_SSH_COMMAND=$(ssh_with "$STATE_KEY") \
  scripts/save_state.sh "$work/state" "$REPORT_DIR/review.json" \
  "local run on $(date -u +%Y-%m-%d) (pipeline $pipeline)"

# The page branch holds only the built files and the workflow that deploys them.
# A push to it runs that workflow from the pushed commit, so it travels along.
rm -rf -- "$work/page"
git init --quiet --initial-branch "$page_branch" "$work/page"
mkdir -p "$work/page/.github/workflows"
cp .github/workflows/deploy-page.yml "$work/page/.github/workflows/"
cp -r public "$work/page/public"
git -C "$work/page" add --all
git -C "$work/page" -c user.name="schedule refresh" -c user.email="noreply@github.com" \
  commit --quiet -m "Page built $(date -u +%Y-%m-%dT%H:%MZ) (pipeline $pipeline)"
GIT_SSH_COMMAND=$(ssh_with "$PAGE_KEY") \
  git -C "$work/page" push --quiet --force "$PAGE_REPOSITORY" "$page_branch:refs/heads/$page_branch"
echo "Page pushed to $page_branch; the deploy workflow publishes it."
