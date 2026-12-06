#!/usr/bin/env bash
# The browser test for measurement, on this site with its switch on in a test build (the charity's
# family/MEASUREMENT.md, "Tests"; docs/DECISIONS.md, 51). CI's "measurement" job runs it; so can a maintainer:
#
#   uv sync --frozen && bash scripts/measure-ci.sh
#
# The site refuses to start with the switch on while the measurement privacy notice
# (web/partials/privacy-measurement.html, with the family kit's blocks it includes from
# web/partials/privacy/measurement/) still says NNNNNNN or "(draft". So the notice is finished in a copy of the
# partials, in a folder of the test's own that the site is pointed at ([site] partials, in a settings.local.toml
# in the test's data folder): the charity number in the copy of the kit's "Data controller" block, the date in the
# copy of the notice. The site is then started on a made-up tag with no data, and
# scripts/measure-check.mjs is run against the privacy notice and the home page: nothing goes to Google before
# "Accept", the two buttons look the same, "Reject" stores only the choice, and withdrawing deletes Google's
# cookies. The test answers every request to Google itself, so nothing leaves this computer. Needs Node 22 and
# Playwright with Chromium. Nothing in the repository is changed.
set -euo pipefail
cd "$(dirname "$0")/.."
PORT="${MEASURE_PORT:-8022}"
work="$(mktemp -d)"
cleanup() {
  [[ -n "${server:-}" ]] && kill "$server" 2>/dev/null || true
  rm -rf "$work"
}
trap cleanup EXIT

mkdir -p "$work/data"
cp -R web/partials "$work/partials"
notice="$work/partials/privacy-measurement.html"
blocks="$work/partials/privacy/measurement"
sed -i -e 's/NNNNNNN/1234567/g' "$blocks/controller.html"
sed -i -e 's/ (draft, for when measurement is turned on)//' "$notice"
if grep -Eq 'NNNNNNN|\(draft' "$notice" "$blocks"/*.html; then
  echo "the test's copy of the measurement notice is still a draft: scripts/measure-ci.sh must finish it" >&2
  exit 2
fi
printf '[site]\npartials = "%s"\n' "$work/partials" > "$work/data/settings.local.toml"

# Started with the environment's own program where there is one, not through `uv run`: a `uv run` left in the
# background holds uv's cache (.github/workflows/ci.yml, the accessibility job).
wcs=.venv/bin/wcs
[[ -x "$wcs" ]] || wcs="uv run wcs"
WCS_DATA_DIR="$work/data" WCS_ADS_MEASUREMENT=1 WCS_ADS_TAG=AW-123456789 \
  $wcs serve --host 127.0.0.1 --port "$PORT" >"$work/serve.log" 2>&1 &
server=$!
for _ in $(seq 1 60); do
  curl -fsS "http://127.0.0.1:$PORT/api/health" >/dev/null 2>&1 && break
  kill -0 "$server" 2>/dev/null || { cat "$work/serve.log" >&2; exit 1; }
  sleep 1
done
curl -fsS "http://127.0.0.1:$PORT/api/health" >/dev/null || { cat "$work/serve.log" >&2; exit 1; }
# the switch is on in this build, and the notice served is the measurement version, finished
curl -fsS "http://127.0.0.1:$PORT/privacy" | grep -q 'id="measurement"' \
  || { echo "the site started without its measurement switch on" >&2; exit 1; }
curl -fsS "http://127.0.0.1:$PORT/privacy" | grep -q 'charity number 1234567' \
  || { echo "the notice served is not the test's finished copy" >&2; exit 1; }

failed=0
for page in /privacy /; do
  node scripts/measure-check.mjs "http://127.0.0.1:$PORT$page" || failed=1
  echo
done
exit "$failed"
