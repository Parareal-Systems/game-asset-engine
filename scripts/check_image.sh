#!/usr/bin/env bash
# Checks the pipeline image from the inside: proof that the thing the image is
# for is in it. Not a GPU run.
#
#     docker run --rm --entrypoint bash <image> /opt/asset-engine/scripts/check_image.sh
#
# scripts/publish_image.sh and .github/workflows/images.yml both run it.
set -euo pipefail

# The node packs, their patches, the compiled extension, and the graphs.
ls /app/custom_nodes | sed "s/^/  node pack: /"
COMFY_CUSTOM_NODES=/app/custom_nodes python3 /opt/asset-engine/scripts/patch_nodes.py --check
ls /app/custom_nodes/ComfyUI-3D-Pack/Gen_3D_Modules/Hunyuan3D_2_1/hy3dpaint/DifferentiableRenderer/mesh_inpaint_processor*.so >/dev/null
echo "  mesh_inpaint_processor: built"
echo "  api graphs:    $(ls /opt/asset-engine/workflows/api/*.json | wc -l)"
echo "  editor graphs: $(ls /app/user/default/workflows/*.json | wc -l)"
echo "  seed:          $(du -sh /opt/asset-engine/seed | cut -f1)"
python3 -c 'import torch; assert torch.__version__.startswith("2.6.0"), torch.__version__; print("  torch", torch.__version__)'

# The server runs as the host user, not root (compose's PUID/PGID), and the node
# packs are root's. A prestartup script that writes into its own pack fails at
# every start with only a line in the log; UniRig's did up to 0.1.8. Run each one
# as a non-root user, with ComfyUI on the path as it is when the server runs them.
cd /app
log="$(mktemp)"
for s in /app/custom_nodes/*/prestartup_script.py; do
    if PYTHONPATH=/app setpriv --reuid 1000 --regid 1000 --clear-groups python3 "$s" >"$log" 2>&1; then
        echo "  prestartup as uid 1000: ok   ${s#/app/custom_nodes/}"
    else
        echo "  prestartup as uid 1000: FAILED ${s#/app/custom_nodes/}"
        tail -3 "$log"
        exit 1
    fi
done
