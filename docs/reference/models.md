# Models and weights

Weights live outside the repo and outside the image. `MODELS_DIR` in `.env` says
where. Expect about 274GB for `--all`, which leaves out the `gated` and
`noncommercial` groups and refuses any model marked non-commercial. That figure
is the fetcher's own file list summed against the Hub's sizes on 2026-09-30, in
the units it prints.

```sh
scripts/fetch_models.py                       # check the core group
scripts/fetch_models.py --all                 # check all but two groups (above)
scripts/fetch_models.py --download            # fetch the missing core models
scripts/fetch_models.py --download --group qwen --group trellis --group hunyuan
scripts/fetch_models.py --list-groups
scripts/fetch_models.py --licenses
```

Only `--download` fetches weights, but a check still writes to disk. Every mode
except `--licenses` and `--list-groups` first creates `MODELS_DIR` if it is
missing and copies in any config files it lacks, as described
[below](#the-configs-the-pack-expects-to-already-exist).

The [first asset walkthrough](/guide/first-asset) needs `qwen`, `trellis` and
`hunyuan`, which is the fourth line above. `core` holds SDXL, TripoSR and
TripoSG, and the walkthrough uses none of them.

`models.json` is the manifest. The container reads it on boot and names anything
missing **before** the server starts, rather than letting it turn up as a red
node an hour later.

## Groups

| Group | What it buys you | Size |
|---|---|---|
| `core` | SDXL, TripoSR, TripoSG | ~20GB |
| `qwen` | Qwen-Image, plus the 4 step Lightning LoRA and a pre-merged 4 step copy. Apache 2.0, the default concept generator | ~48GB |
| `qwen_edit` | Qwen-Image-Edit, for changing one part of an image | ~19GB |
| `qwen_rapid` | For `complete_workflow.json`: Phr00t's Qwen-Image-Edit Rapid AIO merge and a GGUF quant of it, the Anything2Real LoRA and the DWPose weights. Licences unsettled, and Anything2Real needs `--accept-noncommercial` | ~40GB |
| `wan_i2v` | Wan 2.2 image to video 14B, both experts in fp8, with its text encoder, VAE and 4 step LoRAs. Apache 2.0 | ~35GB |
| `krea2` | Krea 2 Turbo, text to image, for `txt2img_krea2.json`, `txt2img_krea2_style.json` and `krea_workflow.json`: the int8 weights, the Qwen3-VL 4B encoder, a style reference LoRA and the Qwen VAE. Free for commercial use only under 1 million dollars of company revenue a year, outputs included | ~18GB |
| `moss` | MOSS-Image SFT, text to image, for `txt2img_moss.json` and the Concept stage of `moss_workflow.json`: the bf16 transformer from OpenMOSS's own repository, the Qwen3.5 9B encoder in int8 and the FLUX.2 VAE with the small decoder. Apache 2.0, all three. Rendered text and layout control are what OpenMOSS built it for | ~20GB |
| `hunyuan` | Hunyuan3D 2.1 shape generation and texturing. Best meshes. Territory limited licence | ~24GB |
| `instantmesh` | Zero123++ multiview into InstantMesh | ~10GB |
| `trellis` | TRELLIS image to 3D, both branches | ~9GB |
| `mvadapter` | Multiview and texturing over SDXL | ~17GB |
| `unique3d` | Unique3D and CharacterGen chain | ~23GB |
| `extra` | LGM, CRM, TriplaneGaussian, PartCrafter | ~21GB |
| `music` | ACE-Step 1.5 turbo, text to music. MIT, and its model card allows commercial use of the music | ~10GB |
| `gated` | StableFast3D. Accept the licence on the hub first | ~4GB |
| `noncommercial` | Excluded from `--all`, needs an explicit flag | under 1GB |

## Size matching, not existence checks

A file counts as present only when its size matches what the hub reports. A
partial download is fetched again, rather than loaded without warning and then
crashing. Downloads resume.

Set `HF_TOKEN` for the gated group.

## The configs the pack expects to already exist

The fetcher also seeds a config skeleton of 231 JSON and YAML files into
`$MODELS_DIR/3d_checkpoints`.

This matters because the 3D pack downloads **weights** only and expects the
configs to be on disk already. The compose file mounts our directory over the
pack's own checkpoints tree, which would otherwise hide the configs it ships. The
pack hardcodes that path inside its node directory, which is why the mount exists
at all.

## Licences in one line each

Run `scripts/fetch_models.py --licenses` for the authoritative list. Every model
not listed below is MIT, Apache 2.0 or BSD. The seven that are not, or are not
settled:

- **Hunyuan3D 2 and 2.1**: royalty free but territorially limited. Does not apply
  in the EU, UK or South Korea.
- **StableFast3D**: free under 1 million dollars annual revenue.
- **Krea 2 Turbo, its text encoder and the style reference LoRA**: the Krea 2
  Community License. Commercial use of the model and of what it makes only while
  your company, affiliates included, earns under 1 million dollars a year. Krea
  may end it on 30 days' notice, and it requires content filtering.
- **RMBG-1.4**: non commercial without a paid agreement. Not needed. Hunyuan3D
  and TRELLIS remove backgrounds internally with rembg (MIT) and its u2net model
  (Apache 2.0).
- **SDXL and SD 1.5**: OpenRAIL-M (OpenRAIL++-M for SDXL). Commercial use of the
  images is permitted. The use restrictions travel with the model.
- **Qwen-Image-Edit Rapid AIO and its GGUF quant**: unsettled. The merge's card
  declares Apache-2.0 but folds in community LoRAs with no stated licence, and
  the quant declares none.
- **Anything2Real**: unsettled, and treated as non-commercial. Apache-2.0 on the
  Hub, but the author's Civitai page for the same file allows no commercial use
  and no derivatives. Refused without `--accept-noncommercial`.

The DWPose weights are Apache 2.0, but the comfyui_controlnet_aux code that runs
them carries CMU's non-commercial OpenPose licence. See
[licensing](/guide/licensing#the-licences-of-the-tools-themselves).

TripoSG is listed as MIT, and it is MIT upstream. But its copy in this pack
ships a Tencent licence file with the same EU, UK and South Korea exclusion, and
which licence governs it is unresolved. See
[licensing](/guide/licensing#the-licences-of-the-tools-themselves).

Full detail, including why rendering to 2D does not sidestep a territory clause,
is in [licensing](/guide/licensing).
