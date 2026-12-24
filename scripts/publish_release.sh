#!/usr/bin/env bash
set -euo pipefail

VERSION="${1:-3.0.0}"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

if [[ "${VERSION}" != "3.0.0" ]]; then
  echo "Refusing unexpected release version: ${VERSION}" >&2
  exit 2
fi

git -C "${ROOT}" diff --check
git -C "${ROOT}" diff --quiet
git -C "${ROOT}" diff --cached --quiet
python -m pytest -q "${ROOT}/python"
(cd "${ROOT}/typescript" && npm test)
python -m build --outdir "${ROOT}/python/dist" "${ROOT}/python"
(cd "${ROOT}/typescript" && npm pack --ignore-scripts)

echo "Artifacts prepared for ${VERSION}. Review them, then publish explicitly:"
echo "  python -m twine upload ${ROOT}/python/dist/*"
echo "  (cd ${ROOT}/typescript && npm publish --access public)"
echo "  git tag -a v${VERSION} -m 'Release invcheck ${VERSION}' && git push origin v${VERSION}"
