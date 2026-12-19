# Docker and versions

Every version here is pinned, and they depend on each other. Change one and the
next breaks. This page explains the chain so you can make deliberate changes
instead of accidental ones.

## The dependency chain

**The host driver determines CUDA.** A 550-series driver caps out at CUDA 12.4,
because consumer cards get no forward compatibility.

**CUDA determines Python and PyTorch.** The 3D node pack doesn't compile its
CUDA extensions. It downloads prebuilt wheels from a separate wheel repository,
picking the set that matches your operating system, Python, torch and CUDA
version. The only set for Linux and CUDA 12.4 in that repository is for
Python 3.11 and torch 2.6.0.

So we use **Python 3.11, torch 2.6.0, CUDA 12.4**, not the torch 2.7.0 and
CUDA 12.8 that the pack's build config asks for by default. Those need a newer
driver, so the Dockerfile rewrites that config during the build.

If you change any of these three, the installer silently falls back to
compiling several large CUDA libraries from source, which takes an hour. That's
why the base image is a development image with the CUDA compiler in it.

**PyTorch determines the ComfyUI version.** We use ComfyUI v0.30.2, not the
latest. A dependency (`comfy-kitchen`) uses type hints that torch 2.6 rejects,
so the server dies on start-up before a single node loads:

```
ValueError: infer_schema(func): Parameter kernel_size has unsupported type list[int]
```

The last `comfy-kitchen` release that runs on torch 2.6 is 0.2.26. It is pinned
in the constraints file next to torch, so no later `pip install` can move it.
v0.30.2 is the newest ComfyUI release that pins that version, and it still has
the API the rigging nodes need.

## How to escape the pin

In order of likelihood:

1. The wheel repository publishes a Linux CUDA 12.4 set for a newer torch.
2. The host driver reaches 580 or above, the whole stack moves to CUDA 12.8, the
   Python 3.12 and torch 2.7.0 wheel set becomes available, and ComfyUI can track
   master again.

## Profiles

| Profile | For |
|---|---|
| `packaged` | The published image. Mounts no source. |
| `comfy` | Built from source. Node source lives on the host and is bind mounted. |
| `comfy-local` | The same, offline. DNS is blackholed and dependencies are baked in. |

```sh
docker compose --profile packaged up -d
docker compose --profile comfy up -d
docker compose --profile comfy logs -f
```

::: warning A mounted host folder hides what the image has
Mounting an empty `./custom_nodes` folder hides the nodes baked into the image.
The packaged profile doesn't mount source at all. Under the `comfy` profile, the
start-up script copies the baked nodes in only when the folder is empty, so a
fresh checkout works and your edits are never overwritten.
:::

## Node packs

Under the `comfy` profile, `custom_nodes/` is mounted from the host. The image
holds each pack's **compiled dependencies**, and the host holds the **source
code** ComfyUI imports. Keep the node pack commits in the Dockerfile and
`setup.sh` the same. If they drift, you get import errors that don't point to
the real problem.

The rigging pack has its own bundled Blender in an isolated environment. That's
why it's installed by `postinstall.sh` in the **running container**, not during
image build. If it were built at image time, the host mount would hide it. Its
first run is slow and needs network access.

## Publishing the image

GitHub builds it (`.github/workflows/images.yml`), checks it with
`scripts/check_image.sh`, and pushes it when the check passes:

| What you do | Tags |
|---|---|
| Push to `main` | `edge`, `sha-<commit>` |
| Push a tag like `v0.1.13` | `0.1.13`, `0.1` and `latest` |
| Open a pull request | None: it builds and checks, and pushes nothing |

The image is about 28GB (`docker images`, 0.1.12, 2026-10-24, 28,038,336,114 bytes by `docker inspect`).

To build it on your own machine:

```sh
scripts/publish_image.sh 0.1.2 --dry    # build and check
scripts/publish_image.sh 0.1.2          # and push
```

On the reference machine, the 0.1.5 build from a warm cache took 10 minutes, 0.1.6 and 0.1.7, which each changed one graph, built, smoke-tested and pushed in 5 minutes, 0.1.9, which changed the last layers, in 7, 0.1.10, which rebuilt the layers from the node patches on, in 7, 0.1.12, which added a node pack after the clone loop, built and smoke-tested in 36 s from a warm cache, with the push of its changed layers taking 6 minutes, 2026-10-24, and 0.1.13, which changed only the entrypoint, built and smoke-tested in 7 s from a warm cache, 2026-10-25.

To push from your machine, log in once first. The token needs package write permission:

```sh
echo "$GITHUB_TOKEN" | docker login ghcr.io -u <you> --password-stdin
```

Two things to know about the build:

**Finish editing before you build.** The build reads all files when it starts.
Changes made during the build don't make it in, even if the copy instruction is
near the end. The first shipped image had an outdated start-up script for exactly
this reason.

**A named volume is not a mounted host folder.** Docker fills an empty named
volume from the image on first use, so the packaged profile's workflows arrive
even if the start-up script's seeding is broken. A host folder gets no such
help. It hides the image's copy, and only the start-up script fills an empty one
or adds what a non-empty one lacks. Test three shapes, because the named volume
runs none of that code: an empty host folder, one holding every pack but the
newest, and one holding only the `ComfyUI-3D-Pack/Checkpoints` mount point
Docker creates. Image 0.1.12 passed the first and failed the other two
(2026-10-25).

## Environment

`.env`, never committed:

| Variable | For |
|---|---|
| `MODELS_DIR` | Where weights live. Resolved relative to the compose file, like any relative bind mount. |
| `PUID`, `PGID` | Your `id -u` and `id -g`. Get these wrong and output lands owned by root. |
| `COMFY_URL` | Where the server answers. Defaults to `http://127.0.0.1:8188`. |
| `HF_TOKEN` | For the gated weight group. |
| `ASSET_ENGINE_FETCH_MODELS` | Set to 1 to have the container fetch missing weights on boot. |
| `ASSET_ENGINE_FETCH_GROUPS` | The `models.json` groups the boot check covers, and fetches when `ASSET_ENGINE_FETCH_MODELS` is 1, separated by spaces or commas. `core` when unset. Name a group only if you accept its models' licences, which bind you from download: `core krea2` takes Krea 2 on its revenue-capped terms. A name `fetch_models.py` does not know is refused. Image 0.1.11 and later. |
| `ASSET_ENGINE_CONTROLNET_AUX` | 1 by default: fetch comfyui_controlnet_aux from GitHub on boot, since the image may not carry it. 0 skips it, and Pose Transfer with it. |
| `ASSET_ENGINE_UNIRIG_ENV` | 1 by default: build UniRig's own environment on boot if it is missing or fails its check, about 10GB into the `unirig-home` volume. 0 skips it, and every UniRig node with it. |

## Port 8188 answers anyone who can reach it

Checked on 2026-09-16 against `docker-compose.yml` and the running
`comfyui-packaged` container.

**Every profile publishes the port on every interface.** The shared service
block and the packaged service both publish `"8188:8188"`
(`docker-compose.yml:14` and `:88`), and both start ComfyUI with
`--listen 0.0.0.0` (`:65` and `:95`). On the reference machine,
`docker port comfyui-packaged` printed `0.0.0.0:8188` and `[::]:8188`.

**Nothing on that port asks who is calling.** ComfyUI has no login, and
neither has ComfyUI-Manager, which `--enable-manager` loads into the same
server. Anyone who can reach the host on 8188 can queue jobs, upload images,
interrupt a run, clear the queue and download what the server wrote.

Manager does check a security level. Its `config.ini` in that container
(`/app/user/__manager/config.ini`) says `security_level = normal` and
`network_mode = public`. In the Manager 4.2.2 code in the image, those
settings refuse node pack and model installs while ComfyUI listens on an
address that is not loopback. Updating, enabling, disabling and uninstalling
node packs still go through at those settings, and so does rebooting the
server, which ends every job on it.

The compose default stays as it is, because other machines can reach the
server only through a port published beyond loopback. If yours should answer
only this machine, publish the port on loopback. A plain second `ports` entry
in an override file is added to the first rather than replacing it, so use
Compose's `!override` tag. Compose reads `docker-compose.override.yml` next to
`docker-compose.yml` on its own:

```yaml
# docker-compose.override.yml
services:
  comfyui-packaged:
    ports: !override
      - "127.0.0.1:8188:8188"
  comfyui:
    ports: !override
      - "127.0.0.1:8188:8188"
  comfyui-local:
    ports: !override
      - "127.0.0.1:8188:8188"
```

With Docker Compose 2.32.4, `docker compose --profile <profile> config`
showed `host_ip: 127.0.0.1` for each of the three profiles with this file.
Without the tag it showed two port entries for the packaged service. Port
bindings are fixed when a container is created, so the file applies from the
next recreate, and a recreate ends every job on the server too.

Leave `--listen 0.0.0.0` inside the container alone. A published port reaches
the container on its network interface, not on its own loopback.

**A host firewall may not cover it.** Docker's
[packet filtering page](https://docs.docker.com/engine/network/packet-filtering-firewalls/),
read on 2026-09-16, says that when you publish a port, "traffic to and from
that container gets diverted before it goes through the ufw firewall
settings". To keep the port published but limit who reaches it, Docker's
[iptables page](https://docs.docker.com/engine/network/firewall-iptables/)
says to "insert a negated rule at the top of the DOCKER-USER filter chain",
for example `iptables -I DOCKER-USER -i ext_if ! -s 192.0.2.0/24 -j DROP`,
with `ext_if` changed to the host's external interface. That example is IPv4,
and the port here is bound on `[::]` as well.
