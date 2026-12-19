#!/usr/bin/env bash
# Build the preconfigured image and push it to GHCR.
#
#     scripts/publish_image.sh 0.1.2          # build, tag, push
#     scripts/publish_image.sh 0.1.2 --dry    # build and tag, push nothing
#
# GitHub builds and pushes it too (.github/workflows/images.yml): `edge` from
# main, a version and `latest` from a tag like v0.1.13. This script is for
# building one here, and for pushing one without GitHub.
#
# Log in first, once:
#
#     echo "$GITHUB_TOKEN" | docker login ghcr.io -u <you> --password-stdin
#
# The token needs `write:packages`. A classic PAT works; the `gh` CLI's own
# token does not carry that scope by default.
set -euo pipefail
cd "$(dirname "$0")/.."

IMAGE="${ASSET_ENGINE_IMAGE_REPO:-ghcr.io/parareal-systems/game-asset-engine-comfy}"
VERSION="${1:-}"
DRY="${2:-}"

if [ -z "$VERSION" ]; then
    echo "usage: $0 <version> [--dry]" >&2
    echo "e.g.:  $0 0.1.2" >&2
    exit 2
fi

mkdir -p logs
LOG="logs/publish-$(date +%Y%m%d-%H%M%S).log"
exec > >(tee -a "$LOG") 2>&1
echo "logging to $LOG"

echo "== build =="
# BuildKit does not run build steps under the nvidia runtime, so there is no
# GPU here. That is fine and expected: the one step that needs to know about
# CUDA without a device to query is diso, and the Dockerfile sets FORCE_CUDA=1
# and TORCH_CUDA_ARCH_LIST for exactly that.
# The OCI labels are build args, not literals in the Dockerfile, so that
# version/revision/created describe THIS build rather than whenever someone last
# edited the file. An image whose labels lie about its provenance is worse than
# one with no labels, because the lie is machine-readable.
docker build \
    --build-arg IMAGE_VERSION="$VERSION" \
    --build-arg VCS_REF="$(git rev-parse --short HEAD 2>/dev/null || echo unknown)" \
    --build-arg BUILD_DATE="$(date -u +%Y-%m-%dT%H:%M:%SZ)" \
    -t "$IMAGE:$VERSION" -t "$IMAGE:latest" .

echo
echo "== what came out =="
docker images --format '{{.Repository}}:{{.Tag}}\t{{.Size}}' | grep "^$IMAGE" || true

echo
echo "== smoke test =="
docker run --rm --entrypoint bash "$IMAGE:$VERSION" /opt/asset-engine/scripts/check_image.sh

if [ "$DRY" = "--dry" ]; then
    echo
    echo "built and tagged; --dry, so nothing pushed."
    exit 0
fi

echo
echo "== push =="
echo "About 17GB to upload once compressed; this takes a while and resumes badly, so let it finish."
docker push "$IMAGE:$VERSION"
docker push "$IMAGE:latest"

echo
echo "published $IMAGE:$VERSION"
echo "  docker compose --profile packaged up -d"
echo
PKG="${IMAGE#ghcr.io/}"
echo "The package starts PRIVATE. Make it public if you want it pullable without"
echo "a token: open the package, then Package settings, then Change visibility."
echo "  https://github.com/${PKG%%/*}?tab=packages   (package: ${PKG#*/})"
