#!/usr/bin/env bash
# Copy the pre-collected Quillmoor evidence (tests/fixtures/quillmoor/workspace) into the run's workspace.
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cp -R "$here/../../tests/fixtures/quillmoor/workspace/." .
