# Credits

This repo is scripts, prompts, documentation and glue. Almost all of the actual
capability comes from other people's work. Here is whose.

## The node packs this is built on

- **[ComfyUI-3D-Pack](https://github.com/MrForExample/ComfyUI-3D-Pack)** by
  MrForExample. MIT for the pack's own code. Image to 3D, mesh handling,
  decimation, orbit rendering, and the wheel builds that make CUDA extensions
  installable at all. This is the foundation of the whole mesh side of the
  pipeline. Note that the root MIT licence does not cover everything it vendors:
  several bundled modules carry Tencent licences with a territorial exclusion.
- **[ComfyUI-UniRig](https://github.com/PozzettiAndrea/ComfyUI-UniRig)** by
  Andrea Pozzetti. GPL-3.0. Automatic skeleton extraction and skinning, wrapped
  so it can be driven from a graph. Everything on the rigging pages here is
  downstream of this.
- **[ComfyUI-mesh2motion](https://github.com/jtydhr88/ComfyUI-mesh2motion)** by
  jtydhr88, itself a fork of Mesh2Motion by Scott Petrovic. MIT, declared in
  project metadata. An interactive rigging and animation editor embedded in a
  node, and the source of the 176 CC0 animation clips, including every non
  humanoid skeleton available here.
- **ComfyUI-CameraPack**, pulled in as a declared dependency of UniRig.
- **[rgthree-comfy](https://github.com/rgthree/rgthree-comfy)** by rgthree
  (Regis Gaughan, III). MIT. The group muters, switches and LoRA loader that
  `complete_workflow.json` is built around.
- **[cg-use-everywhere](https://github.com/chrisgoringe/cg-use-everywhere)** by
  chrisgoringe. Apache-2.0. Sends one model, CLIP and VAE to every node that
  needs them.
- **[cg-image-filter](https://github.com/chrisgoringe/cg-image-filter)** by
  chrisgoringe. Apache-2.0. Pauses a queue while you pick the take to carry on
  with. Added for a pick step between the stages of `asset_workflow.json`,
  which is not built yet.
- **[comfyui_controlnet_aux](https://github.com/Fannovel16/comfyui_controlnet_aux)**
  by Fannovel16. Apache-2.0 for the pack. The DWPose code it vendors carries
  CMU's non-commercial OpenPose licence, covered in the licensing guide. It draws
  the pose skeleton for Pose Transfer. Not in the image: the container fetches it
  at start-up.
- **[ComfyUI-GGUF](https://github.com/city96/ComfyUI-GGUF)** by city96.
  Apache-2.0. Loads quantised diffusion models.
- **[Comfyui-QwenEditUtils](https://github.com/lrzjason/Comfyui-QwenEditUtils)**
  by lrzjason. Apache-2.0. A Qwen edit encoder with its own resizing.
- **[moss-image](https://github.com/OpenMOSS/MOSS-Image/tree/main/comfyui/moss-image)**
  by OpenMOSS. Apache-2.0. Their own loader nodes for MOSS-Image, carried because
  the ComfyUI pinned here predates its native support; `scripts/patch_nodes.py`
  changes two lines of it for that ComfyUI and says so in the file.

And **[ComfyUI](https://github.com/comfyanonymous/ComfyUI)** by comfyanonymous,
which all of the above extends.

## Research and models

- **UniRig**, the automatic rigging method (SIGGRAPH 2025), and
  **Make-it-Animatable** for humanoids.
- **Hunyuan3D 2 and 2.1** by Tencent. The best mesh generation in this stack.
  Territorially limited licence, covered in the licensing guide.
- **TripoSG** and **TripoSR** by Tripo AI and Stability AI. MIT upstream. The
  TripoSG module vendored in ComfyUI-3D-Pack ships a Tencent Hunyuan FlashVDM
  licence file instead, which is unresolved; see the licensing guide.
- **TRELLIS** by Microsoft. MIT.
- **Qwen-Image** and **Qwen-Image-Edit** by Alibaba. Apache 2.0, and the default
  concept generator here.
- **Qwen-Image-Edit Rapid AIO** by Phr00t, and its GGUF quants by Novice25.
  Licence unsettled; see the licensing guide.
- **Anything2Real** by lrzjason. Licence unsettled, treated as non-commercial.
- **Wan 2.2** by Alibaba's Wan team, with Google's **umT5** text encoder and the
  **Wan2.2-Lightning** LoRAs by LightX2V. Apache 2.0. Image to video.
- **Krea 2** by Krea, repackaged for ComfyUI by Comfy-Org, and the **Krea 2
  style reference** LoRA by ostris. Krea 2 Community License: free for
  commercial use only under 1 million dollars of company revenue a year,
  outputs included; see the licensing guide.
- **MOSS-Image SFT** by OpenMOSS, with Alibaba's **Qwen3.5-9B** as its text
  encoder and Black Forest Labs' **FLUX.2 VAE** with their small decoder, those
  two from Comfy-Org's ComfyUI repack. Apache 2.0, all three. Text to image,
  with rendered text and layout control.
- **DWPose** by IDEA Research, with **YOLOX** by Megvii. Apache 2.0.
- **Stable Diffusion XL** and **SD 1.5** by Stability AI.
- **InstantMesh**, **Zero123++**, **MV-Adapter**, **Unique3D**, **CharacterGen**,
  **LGM**, **CRM**, **TriplaneGaussian**, **PartCrafter**, **StableFast3D**.
- **rembg** (MIT) and its **u2net** model (Apache 2.0), for background removal.

## Animation

- **mesh2motion's clip library**, released CC0 by its author, who wrote: "The art
  assets (3d models, rigs, animations) are all licensed under CC0. I tried making
  everything as open as possible to remix, change, and build upon." That is the
  cleanest source in this stack.
- **Carnegie Mellon motion capture**, via
  [RancidMilk](https://rancidmilk.itch.io/free-character-animations).
- **[Mixamo](https://www.mixamo.com)** by Adobe.

## Tools

- **[Blender](https://www.blender.org)** and its `bpy` module. Every sprite
  sheet, pose, decimation measurement and weight transfer here runs through it.
- **[VitePress](https://vitepress.dev)** for the documentation site.
- **[Rhubarb Lip Sync](https://github.com/DanielSWolf/rhubarb-lip-sync)** by
  Daniel Wolf, version 1.14.0. MIT for its own code, with the components it
  bundles under the notices in its
  [LICENSE.md](https://github.com/DanielSWolf/rhubarb-lip-sync/blob/v1.14.0/LICENSE.md).
  It times the mouth shapes of a talking portrait. `scripts/fetch_tools.py`
  downloads it into the gitignored `tools/`, so neither this repository nor the
  image redistributes it; [the licensing guide](https://parareal-systems.github.io/game-asset-engine/guide/licensing#lip-sync) has the details.
- **[MPFB 2](https://github.com/makehumancommunity/mpfb2)**, the MakeHuman
  add-on for Blender, and the MakeHuman community's viseme and face unit packs.
  GPL-3.0-or-later for its code and CC0 1.0 for its bundled assets, per its
  [LICENSE.md](https://github.com/makehumancommunity/mpfb2/blob/master/LICENSE.md)
  as read on 2026-09-15 at v2.0.17; the packs are CC0, as MakeHuman's asset
  index lists them. `scripts/mpfb_probe.py` downloads version 2.0.17 and the
  packs into the gitignored `input/_devtools/mpfb2/` for a probe; nothing of it
  is committed or in the image.
- **Pillow**, **NumPy**, **trimesh**.

## Licences

This repository is Apache-2.0. See `LICENSE`, and `NOTICE` for what that does and
does not cover.

Every dependency keeps its own licence. The ones with conditions that affect a
shipped game are listed with their exact terms in
[the licensing guide](https://parareal-systems.github.io/game-asset-engine/guide/licensing),
and `scripts/fetch_models.py --licenses` prints the current set.

If you are credited here and want the wording changed or the entry removed, open
an issue.
