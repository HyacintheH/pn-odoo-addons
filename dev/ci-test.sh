#!/usr/bin/env bash
# Install the shipped modules on an empty database and run the tests of ours.
set -euo pipefail
cd "$(dirname "$0")/.."

modules="base,l10n_fr,auditlog,web_environment_ribbon"
own=$(find addons -mindepth 2 -maxdepth 2 -name __manifest__.py -printf '%h\n' | xargs -r -n1 basename | sort)
test_args=()
if [ -n "$own" ]; then
  modules="$modules,$(echo "$own" | paste -sd,)"
  test_args=(--test-enable "--test-tags=$(echo "$own" | sed 's|^|/|' | paste -sd,)")
fi

compose=(docker compose -f dev/compose.yml)
trap '"${compose[@]}" down -v' EXIT

"${compose[@]}" run --rm -T odoo odoo --addons-path=/opt/pn/addons -d test -i "$modules" \
  "${test_args[@]}" --stop-after-init --no-http 2>&1 | tee odoo-test.log

# Odoo only warns about unknown modules and still exits 0.
if grep -q "invalid module names" odoo-test.log; then
  echo "A module could not be found" >&2
  exit 1
fi
