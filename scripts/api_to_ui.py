#!/usr/bin/env python3
"""Turn the API-format workflows into ones ComfyUI's editor can open.

The graphs in `workflows/api/` are what `run_workflow.py` posts to
`/prompt`.  That format is a flat dict of nodes keyed by id, with inputs
named -- which is exactly what a machine wants and exactly what the web
editor cannot open.  The editor wants the *UI* format: a node list with
positions, a link list, and widget values as a **positional array**.

That positional array is the whole reason this is a script and not a
hand-edit.  The order is the order the node declares its inputs in, and
it is only knowable from the running server's `/object_info` -- so this
reads it from there rather than guessing.  Two traps live in it:

- An input wired to another node is a *slot*, not a widget, and takes no
  place in the array.  Getting that wrong shifts every value after it,
  and the graph loads with the steps in the cfg box.
- An INT flagged `control_after_generate`, and any INT named `seed` or
  `noise_seed` whether flagged or not, is followed in the array by an
  extra value the backend never sees -- the editor's randomise dropdown.
  Miss it and everything after the seed shifts by one.  See has_control.

Written into `workflows/default/workflows/`.  A source-build service (the
`comfy` and `comfy-local` profiles) mounts `workflows/` at `/app/user`, so
there it is ComfyUI's own user workflow folder and the graphs appear in the
editor's sidebar with no import step.  The `packaged` service mounts nothing
there: its `/app/user` is the `comfy-user` volume, which the entrypoint seeds
from the copy of the workflows baked into the image, and after that it only
adds a graph whose file name the volume lacks.  A file regenerated here
does not replace the one that editor already shows; open it there by hand.

    scripts/api_to_ui.py                 # convert them all
    scripts/api_to_ui.py txt2img_qwen    # or just one
    scripts/api_to_ui.py --check         # convert, write, then verify
    scripts/api_to_ui.py --dry-run       # verify in memory, write nothing

Only a file whose content changed is rewritten, so a run that changes
nothing leaves every file, and its mtime, as it was.  The server is
$COMFY_URL, or http://127.0.0.1:8188 when that is unset.
"""

import argparse
import json
import os
import pathlib
import sys
import textwrap
import urllib.error
import urllib.request

HERE = pathlib.Path(__file__).resolve().parent.parent
API_DIR = HERE / "workflows" / "api"
UI_DIR = HERE / "workflows" / "default" / "workflows"
SERVER = os.environ.get("COMFY_URL", "http://127.0.0.1:8188").rstrip("/")

# Laid out left to right in dependency order.  Generous, because the
# Comfy3D nodes carry a dozen widgets and overlapping nodes are the
# first thing that makes a graph look broken.
COL_W = 460
ROW_H = 320
MARGIN_X = 420          # room for the note at the left

# A short word on each graph, dropped in as a Note node at the top left
# so the editor is self-documenting.  Everything here was learned the
# hard way and is written up at length in ../README.md.
NOTES = {
    "txt2img_qwen": """CHARACTER CONCEPT -- Qwen-Image, 20 steps (~130s)

Edit the two CLIPTextEncode boxes: the top one is the prompt, the
bottom one is the negative.  This is the graph to use when the brief
is long -- it runs at cfg 4.0, so the negative actually steers.

What a prompt that reconstructs into 3D looks like:
  Full body head-to-toe view of a single <subject> standing upright,
  the entire figure visible with space above and below, three-quarter
  view.  <materials, colours, details, in plain sentences>.  Even flat
  studio lighting, plain neutral grey background, no cast shadow.
  Painted game asset concept art, crisp readable silhouette.

Write SENTENCES, not comma-separated tags.  Qwen is a text model and
tag soup wastes it.

Naming a thing in the positive SUMMONS it -- "no tattered hems" puts
tattered hems in the picture.  Unwanted things go in the negative box.

1104x1472 is Qwen's 3:4 and the default for a standing figure.  A
square crops at mid-thigh, and a cropped concept makes a cropped mesh.
1328x1328 is fine for a prop.""",
    "txt2img_qwen_fast": """CHARACTER CONCEPT -- 4-step Lightning, ~30s

For rolling through ideas.  Change the seed in KSampler to reroll.

THE NEGATIVE BOX DOES NOTHING HERE.  The distilled 4-step model runs at
cfg 1.0, where there is no classifier-free guidance to steer with --
so the second CLIPTextEncode is inert whatever you type in it.  Put
everything in the positive, or switch to txt2img_qwen for a real one.""",
    "txt2img_krea2": """CONCEPT -- Krea 2 Turbo, 8 steps (22.3s measured)

LICENCE FIRST.  The Krea 2 Community License allows commercial use of
what this makes only while your company, affiliates included, earns
under $1,000,000 a year.  Past that you must stop commercial use of
the model AND its outputs until Krea grants an enterprise licence; it
makes no exception for images made earlier.  Krea can
also end the licence on 30 days' notice, and it requires content
filtering: review every image before it ships.  docs/guide/licensing.

Write sentences, not tags.  cfg is 1, so there is no negative: the
empty negative is a ConditioningZeroOut, and everything goes in the
prompt.  Change the seed in KSampler to reroll.

ONE TAKE AT A TIME on a 16 GB card.  The int8 weights load whole
and leave little room: 864x1152 peaked at 15,786 MiB of 16,066, and
1104x1472, or a batch of two, ran out of memory (2026-10-10).  Keep
to about a megapixel: 864x1152 for a figure, 1024x1024 for a prop.

Needs:  scripts/fetch_models.py --download --group krea2""",
    "txt2img_krea2_style": """CONCEPT IN A GIVEN STYLE -- Krea 2 Turbo + style reference

DOES NOT FIT A 16 GB CARD AS WIRED.  On 2026-10-10 it ran out of
GPU memory in the sampler at 864x1152 and at 672x896: the reference
adds about a megapixel of latent to every step.  --reserve-vram 2
and 4 did not help: the model then loads in part, and merging the
LoRA into its int8 weights runs out of memory instead.  The fp8
weights fail in the same merge.

Put an image whose LOOK you want in Style Reference.  The prompt says
what to draw; the reference says how it is painted.  It is not an
edit: nothing of the reference's content is kept on purpose.

Same licence as txt2img_krea2: commercial use only under $1,000,000
company revenue a year, revocable on 30 days' notice, content
filtering required.  The LoRA is ostris's, under the same licence.

ModelSamplingFlux's width and height should match the latent's.
More references go in image2 and image3 on the Prompt node.

Needs:  scripts/fetch_models.py --download --group krea2""",
    "txt2img_moss": """CONCEPT WITH TEXT IN IT -- MOSS-Image SFT, 50 steps (85s measured)

Apache-2.0 end to end: weights, text encoder, VAE and node pack.  No
revenue cap, no territory clause, nothing to review before an image
ships.

What it is for: rendered text and layout.  Put the sign, the label or
the poster copy in double quotes inside the prompt and it is drawn as
written, English or Chinese; a line break in the prompt is a line
break in the picture.  To place things in boxes, the prompt can be
the JSON layout that OpenMOSS's USERGUIDE.md describes.

Sentences work, and so do tag sequences in OpenMOSS's order: quality,
score, meta, year, character, series, artist, general.  Do not be
brief: cfg 3 is their setting for a long prompt, and a short one
wants more, up to 6.  The negative holds the tags they recommend, and
it steers, because cfg is above 1.

Shift 5 comes from the ModelSamplingSD3 node, and the skip-layer node
must stay after it.  Skipping layer 22 on the negative pass is their
recommendation; 24 and 26 also work, and none at all looks more
photographic but can lose detail.  Change the seed in KSampler to
reroll.

On the 16 GB card, 864x1152 took 84.9 s with every load included,
the 50 steps at 1.57 s each, and peaked at 11,208 MiB (2026-10-24).
The DiT is read from OpenMOSS's own transformer folder, in bf16, by
the HF DiT node: Comfy-Org's single-file repacks fuse q, k and v
for ComfyUI's native model and this pack cannot read them.

Needs:  scripts/fetch_models.py --download --group moss""",
    "img_edit_qwen": """CHARACTER EDIT -- Qwen-Image-Edit 2509

Load the image to change in LoadImage, then say what to change in the
TextEncodeQwenImageEditPlus 'prompt' box -- an instruction, not a
description: "replace the pauldron on the left of the image with a plain
steel pauldron", not "a figure with a steel pauldron".

Denoise is a cliff, not a slider.  Below about 0.75 nothing moves;
above it the whole figure is redrawn.  If the edit will not take, it is
usually the prompt, not the number.""",
    "img2mesh_hunyuan3d21": """CONCEPT -> MESH -- Hunyuan3D 2.1 ShapeGen (~50s)

Shape only, no colour: it comes out grey clay.  It removes the
background itself, so a plain concept render is the right input.

LICENCE: Hunyuan3D's terms exclude the EU, the UK and South Korea.
Use img2mesh_trellis (MIT, no territory clause) for anything shipping
worldwide.  It removes the background itself too.

Decimate Mesh's target is a CEILING, not a target: a simpler mesh
stays simpler.""",
    "img2mesh_trellis": """CONCEPT -> MESH: TRELLIS, StableGen branch (29s measured)

Shape only.  The one for an asset that ships worldwide: TRELLIS is MIT
with no territory clause, unlike Hunyuan3D.

No cut-out needed.  It runs rembg with u2net itself, so a plain grey
background concept goes straight into LoadImage.  Measured: a 1104x1472
character concept on grey came out as a clean 48,000-face mesh in 29
seconds.

That 48,000 is Decimate Mesh's target, not TRELLIS's choice.
mesh_simplify is a KEEP ratio: 0.95 keeps 95% of the faces.

Plain TRELLIS can colour a mesh, but its texture bake runs through two
libraries licensed for research and evaluation only.  A reading of
this graph's code path found no call into either; that was not a
runtime check.

Same seed, same input, different bytes on each fresh run: GPU
nondeterminism.  Compare renders, not hashes.

Needs the trellis weight group:
  scripts/fetch_models.py --download --group trellis
Measured figures and the licence text: docs/guide/trellis.md""",
    "img2mesh_triposg": """CONCEPT -> MESH -- TripoSG.  DO NOT USE FOR NOW.

In this install it returns a cage of fragments instead of the subject,
whatever the input: grey or white background, a transparent cut-out,
square framing and the non-flash decoder all fail the same way.

Use img2mesh_trellis instead (MIT, no territory clause, removes the
background itself).""",
    "img2mesh_triposr": """CONCEPT -> MESH -- TripoSR.  DOES NOT WORK AS WIRED.

LoadImage's mask is 1 - alpha, and TripoSR uses it as the alpha
channel, so a cut-out's subject is greyed out and an image with no
alpha fails.  It would need an InvertMask between LoadImage slot 1
and reference_mask, plus a cut-out.  Read from the node source, not
yet run.""",
    "mesh_texture_hunyuan3d21": """MESH -> TEXTURED MESH -- Hunyuan3D 2.1 TexGen

mesh_path is a path INSIDE THE CONTAINER: /app/output/mesh/<name>.glb.
The image is the same concept the shape was generated from.

Run this as its own pass, after the shape.  3D-Pack pins its pipelines
outside ComfyUI's model management, so shape and texture in one queue
run each other out of VRAM on 16GB -- all the shapes, then restart,
then all the textures.""",
    "mesh_render_sprites": """MESH -> TURNTABLE, for looking at

Renders 8 flat unlit frames.  Good enough to check a silhouette; for
form, use scripts/render_sheet.py, which lights it and puts a grey
clay on anything untextured.

mesh_file_path is a CONTAINER path: /app/output/mesh/<name>.glb""",
    "mesh_rig_unirig": """MESH -> RIGGED FBX -- UniRig

UniRigLoadMesh offers a combo of files that existed when the node was
scanned, so a typed path must be on that list.  A WIRED path skips the
list: the server checks a value against the list only when it is
typed in, and the node joins the path onto the source folder, where an
absolute path wins.  asset_workflow.json rigs that way, straight off
the Mesh stage (run 2026-10-02).  source_folder is 'output' and a
typed file_path is relative to it.

GLB in, FBX out.  FBX is what carries a skeleton; OBJ cannot carry one
at all.

MIA is better than mixamo for humanoids, and much faster.""",
    "rig_apply_animation": """RIGGED FBX + CLIP -> ANIMATED FBX

MIXAMO-NAMED RIGS ONLY.  It copies curves by mixamorig: bone name and
refuses an articulationxl rig, whose bones are bone_N: "Model does not
have mixamorig: bone names!" (run 2026-09-30).  Rig with the mixamo
template to use it.

model_fbx_path must be an absolute container path, such as
/app/output/rigged/name.fbx.  The node runs in UniRig's own
environment, where a relative path is not found.

UniRig ships five Mixamo clips and none of them are game cycles.  For
idle/walk/attack, drop clips into input/animation_templates/mixamo/ or
use mesh2motion's 176 CC0 clips.  scripts/list_animations.py prints
both libraries.""",
    "img2video_wan22": """CONCEPT -> VIDEO -- Wan 2.2 image to video, 14B (604.7s measured)

Five seconds (81 frames at 16 fps) of the start image moving, as a
WEBM and an animated WEBP under output/video/, plus the last frame as
a PNG.  Two fp8 experts take turns: high noise for the first ten
steps, low noise for the last ten.

The defaults are what ran on the reference 16 GB card on 2026-10-02:
480x640, 20 steps, cfg 3.5, the lightx2v 4-step LoRAs in the graph at
strength 0, which the server skips.  At strength 1 (then set both
samplers to 4 steps, cfg 1, split at step 2) that card ran out of GPU
memory four times: merging a LoRA into fp8 weights needs float copies
of each weight on the card, and there was no room.

The start image is squeezed to width x height.  480x640 keeps the 3:4
of a 1104x1472 concept; square would flatten a standing figure, and
624x832 with the LoRAs on ran out of memory in the forward pass
(without them, not tried).

Write the MOTION in the prompt, not the subject again: what moves, how
fast, and that the camera and background stay put.

This makes a video.  Nothing in this image turns it into a clip for a
rig: docs/reference/video-mocap.md is the state of that.""",
    "txt2mesh_qwen_hunyuan3d21": """CHARACTER, END TO END -- prompt in, mesh out

One queue: Qwen paints the concept, Hunyuan3D turns it into a mesh.
Both the picture and the mesh are saved, so a good concept is not lost
if the mesh comes out badly.

Convenient, but it commits: the mesh is generated whether or not the
concept was worth it, and a bad concept is the usual reason a mesh
comes out as twenty disconnected pieces.  Use txt2img_qwen_fast to
find the picture first, then img2mesh_hunyuan3d21 on the one you like.

Same licence caveat as img2mesh_hunyuan3d21.""",
    "txt2mesh_sdxl_hunyuan3d21": """CHARACTER, END TO END -- the SDXL version

Kept for comparison.  SDXL base is a photo model: it renders a person
wearing a costume and drops most of a long brief.  Prefer
txt2mesh_qwen_hunyuan3d21.""",
    "img_refine_sdxl": """IMG2IMG REFINE -- SDXL

A second pass over a concept at low denoise.  Superseded by
img_edit_qwen for anything instruction-shaped.""",
    "txt2img_sdxl": """CONCEPT -- SDXL base

Kept, not recommended.  It renders "a person wearing a costume,
photographed in a studio" and drops most of a seven-clause brief.
Use txt2img_qwen.""",
    "txt2music_acestep15": """MUSIC: caption in, instrumental FLAC out, ACE-Step 1.5 turbo

MIT, and its model card allows commercial use of the music it makes.

In TextEncodeAceStepAudio1.5, 'tags' is the caption: a genre label,
then a sentence or two on mood, instruments and pace.  'lyrics' holds
[Instrumental].  There is no negative prompt, so say only what the
track should be.  Leave "no vocals" out of the caption: naming a thing
summons it.

'duration' there and 'seconds' in EmptyAceStep1.5LatentAudio are
separate inputs that nothing ties together.  Set both to the same
length.

THE PLANNER IS OFF ('generate_audio_codes').  Off, ambient beds held
up.  Turn it on for anything with a tune: a menu theme, a chamber
piece and two battle tracks made without it were rejected by ear.  It
runs on the CPU here, about 4.5 minutes for a 150-second take, and
holds the queue the whole time.

KEEP THE TEXT ENCODERS ON THE CPU (DualCLIPLoader, device cpu).  On
this image's PyTorch 2.6 the planner's sampling on the GPU gave NaN
probabilities, and the CUDA assert aborted the whole ComfyUI server,
taking every queued job with it (Comfy-Org/ComfyUI#12274).

A folder of tracks, and seamless loops: scripts/generate_music.py.
Measured figures: docs/guide/music.md""",
}


def object_info():
    try:
        with urllib.request.urlopen(f"{SERVER}/object_info", timeout=30) as r:
            return json.load(r)
    except (urllib.error.URLError, OSError) as e:
        sys.exit(
            f"cannot reach ComfyUI at {SERVER} ({e}).\n"
            "The widget order can only be read from the running server. "
            "Start it with `docker compose --profile packaged up -d` for the "
            "published image, or `docker compose --profile comfy up -d` for a "
            "source build, and wait for /object_info to answer 200.  Set "
            "COMFY_URL if the server is somewhere else."
        )


def declared_inputs(spec):
    """Every input the node declares, in order, as (name, type, options)."""
    got = []
    for group in ("required", "optional"):
        for name, decl in (spec.get("input", {}).get(group) or {}).items():
            typ = decl[0] if isinstance(decl, list) and decl else decl
            opts = decl[1] if isinstance(decl, list) and len(decl) > 1 else {}
            got.append((name, typ, opts if isinstance(opts, dict) else {}))
    return got


#: Types you type into or pick from, rather than wire up.  "COMBO" is
#: the newer schema's way of declaring a dropdown -- the older one
#: inlines the choices as a list, and the UniRig pack uses the new one.
#: Reading it as a wire is what silently dropped five of its widgets.
WIDGET_TYPES = ("INT", "FLOAT", "STRING", "BOOLEAN", "COMBO")


def is_slot(typ):
    """A connection, rather than something you type or pick."""
    if isinstance(typ, list):
        return False        # an inline list of choices: a combo widget
    return typ not in WIDGET_TYPES


def has_control(iname, typ, opts):
    """Whether the editor puts its randomise dropdown after this widget.

    Not only when the node asks for one.  The editor's INT widget (frontend
    1.47.12) adds it when `control_after_generate ?? ['seed',
    'noise_seed'].includes(name)`, so an INT named seed gets one unless the
    node says false.  3D-Pack's TRELLIS and Hunyuan3D nodes never set the
    flag, and reading the flag alone put every value after their seed one
    widget early: TRELLIS ran with 0 structured-latent steps (queued from the
    editor, 2026-09-30).  The round trip below could not see it, because it
    read the array back with the same mistake."""
    flag = opts.get("control_after_generate")
    if flag is not None:
        return bool(flag)
    return typ == "INT" and iname in ("seed", "noise_seed")


def build_node(nid, node, spec, pos, order):
    """One API node as an editor node, with each wired input's source left
    in a `_wire` key for the caller to turn into a link.

    Shared with build_asset_workflow.py, so the widget order is worked out in
    exactly one place."""
    ctype = node["class_type"]
    inputs, widgets = [], []
    for iname, typ, opts in declared_inputs(spec):
        wired = node["inputs"].get(iname)
        if is_slot(typ):
            inputs.append({"name": iname, "type": typ, "link": None,
                           "_wire": wired})
            continue
        if isinstance(wired, list) and len(wired) == 2:
            # A widget that has been wired up instead of typed in: it
            # becomes a slot and drops out of the value array.  The
            # editor finds the widget it stands in for by "widget".
            inputs.append({"name": iname, "type": typ if isinstance(typ, str)
                           else "COMBO", "widget": {"name": iname},
                           "link": None, "_wire": wired})
            continue
        if iname in node["inputs"]:
            widgets.append(node["inputs"][iname])
        elif "default" in opts:
            widgets.append(opts["default"])
        elif isinstance(typ, list) and typ:
            widgets.append(typ[0])
        elif opts.get("options"):
            widgets.append(opts["options"][0])
        else:
            widgets.append("")
        # The editor's randomise dropdown rides along behind a seed.
        if has_control(iname, typ, opts):
            widgets.append("fixed")

    outs = []
    for i, (otype, oname) in enumerate(
            zip(spec.get("output", []), spec.get("output_name", []))):
        outs.append({"name": oname, "type": otype, "links": [],
                     "slot_index": i})

    return {
        "id": int(nid),
        "type": ctype,
        "pos": pos,
        "size": [400, 120],
        "flags": {},
        "order": order,
        "mode": 0,
        "inputs": inputs,
        "outputs": outs,
        "properties": {"Node name for S&R": ctype},
        "widgets_values": widgets,
    }


def convert(api, info, name):
    nodes_in = {k: v for k, v in api.items() if not k.startswith("_")}

    # Depth of each node = longest path from a node with no wired inputs,
    # which is what puts loaders on the left and the save on the right.
    depth = {}

    def depth_of(nid, seen=()):
        if nid in depth:
            return depth[nid]
        if nid in seen:
            return 0
        d = 0
        for v in nodes_in[nid]["inputs"].values():
            if isinstance(v, list) and len(v) == 2 and str(v[0]) in nodes_in:
                d = max(d, depth_of(str(v[0]), seen + (nid,)) + 1)
        depth[nid] = d
        return d

    for nid in nodes_in:
        depth_of(nid)

    order = sorted(nodes_in, key=lambda n: (depth[n], int(n)))
    row = {}
    nodes, links = [], []
    next_link = [1]
    # Where each (node, output slot) is, so a consumer can find it.
    produced = {}

    for nid in order:
        node = nodes_in[nid]
        ctype = node["class_type"]
        spec = info.get(ctype)
        if spec is None:
            sys.exit(
                f"{name}: the server does not know the node '{ctype}'.\n"
                "Either a node pack failed to load or the graph is stale -- "
                "check `docker compose logs comfyui` before converting."
            )
        col = depth[nid]
        row[col] = row.get(col, 0) + 1
        pos = [MARGIN_X + col * COL_W, 60 + (row[col] - 1) * ROW_H]

        built = build_node(nid, node, spec, pos, order.index(nid))
        for i in range(len(built["outputs"])):
            produced[(nid, i)] = None
        nodes.append(built)

    by_id = {str(n["id"]): n for n in nodes}
    for n in nodes:
        for slot in n["inputs"]:
            wire = slot.pop("_wire", None)
            if not (isinstance(wire, list) and len(wire) == 2):
                continue
            src_id, src_slot = str(wire[0]), int(wire[1])
            src = by_id.get(src_id)
            if src is None:
                continue
            lid = next_link[0]
            next_link[0] += 1
            slot["link"] = lid
            src["outputs"][src_slot]["links"].append(lid)
            links.append([lid, int(src_id), src_slot, n["id"],
                          n["inputs"].index(slot), slot["type"]])

    last_id = max(int(n) for n in nodes_in) if nodes_in else 0

    note = NOTES.get(name)
    if note:
        text = api.get("_comment", "")
        body = note if not text else f"{note}\n\n---\n\n" + "\n".join(
            textwrap.wrap(text, 64))
        last_id += 1
        nodes.insert(0, {
            "id": last_id,
            "type": "Note",
            "pos": [-20, 60],
            "size": [400, 600],
            "flags": {},
            "order": -1,
            "mode": 0,
            "title": "Read me",
            "properties": {"text": ""},
            "widgets_values": [body],
            "color": "#432",
            "bgcolor": "#653",
        })

    return {
        "id": name,
        "revision": 0,
        "last_node_id": last_id,
        "last_link_id": next_link[0] - 1,
        "nodes": nodes,
        "links": links,
        "groups": [],
        "config": {},
        "extra": {},
        "version": 0.4,
    }


def back_to_api(ui, info):
    """The UI graph read back the way ComfyUI reads it, for checking.

    The point of this is the widget array.  A misordered one produces a
    graph that opens, looks right, and runs with the steps in the cfg
    box -- so the only honest check is to put the values back on their
    names and compare with the graph we started from.
    """
    api = {}
    link_src = {l[0]: (str(l[1]), l[2]) for l in ui["links"]}
    for n in ui["nodes"]:
        if n["type"] == "Note":
            continue
        spec = info[n["type"]]
        wired = {i["name"]: i.get("link") for i in n["inputs"]}
        vals = list(n.get("widgets_values", []))
        inputs, at = {}, 0
        for iname, typ, opts in declared_inputs(spec):
            if iname in wired:
                link = wired[iname]
                if link is not None:
                    src, slot = link_src[link]
                    inputs[iname] = [src, slot]
                continue
            if at < len(vals):
                inputs[iname] = vals[at]
                at += 1
                if has_control(iname, typ, opts):
                    at += 1
        api[str(n["id"])] = {"class_type": n["type"], "inputs": inputs}
    return api


def check(name, info, text):
    """Compare `text`, the converted graph exactly as it is (or would be)
    written to disk, with the API original it came from."""
    src = json.loads((API_DIR / f"{name}.json").read_text())
    want = {k: v for k, v in src.items() if not k.startswith("_")}
    got = back_to_api(json.loads(text), info)
    bad = []
    for nid, node in want.items():
        mine = got.get(nid)
        if mine is None:
            bad.append(f"node {nid} ({node['class_type']}) is missing")
            continue
        if mine["class_type"] != node["class_type"]:
            bad.append(f"node {nid} became {mine['class_type']}")
            continue
        for iname, val in node["inputs"].items():
            back = mine["inputs"].get(iname, "<absent>")
            if isinstance(val, list) and len(val) == 2:
                val = [str(val[0]), val[1]]
            if isinstance(back, list) and len(back) == 2:
                back = [str(back[0]), back[1]]
            if back != val:
                bad.append(
                    f"node {nid} ({node['class_type']}) .{iname}: "
                    f"{val!r} came back as {back!r}")
    return bad


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("names", nargs="*",
                    help="workflow names to convert (default: all)")
    ap.add_argument("--out", default=str(UI_DIR))
    ap.add_argument("--check", action="store_true",
                    help="convert and WRITE each graph as a plain run does "
                         "(a file whose content would not change is left "
                         "alone), then compare it with the API original, "
                         "value by value. A graph that fails is still "
                         "written. Use --dry-run to verify without writing")
    ap.add_argument("--dry-run", action="store_true",
                    help="convert and compare in memory, exactly as --check "
                         "does, and write nothing")
    args = ap.parse_args()
    verify = args.check or args.dry_run

    info = object_info()
    out = pathlib.Path(args.out)
    if not args.dry_run:
        out.mkdir(parents=True, exist_ok=True)

    wanted = args.names or sorted(p.stem for p in API_DIR.glob("*.json"))
    failed = 0
    written = unchanged = 0
    for name in wanted:
        src = API_DIR / f"{name}.json"
        if not src.exists():
            sys.exit(f"no such workflow: {src}")
        ui = convert(json.loads(src.read_text()), info, name)
        text = json.dumps(ui, indent=1)
        if not args.dry_run:
            # Rewrite only what changed, so a run that changes nothing
            # leaves every mtime alone and a diff shows only real changes.
            dest = out / f"{name}.json"
            if dest.is_file() and dest.read_text() == text:
                unchanged += 1
            else:
                dest.write_text(text)
                written += 1
        widgets = sum(len(n.get("widgets_values", [])) for n in ui["nodes"])
        note = ""
        if verify:
            bad = check(name, info, text)
            failed += bool(bad)
            note = "  OK" if not bad else "  MISMATCH\n    " + \
                "\n    ".join(bad)
        print(f"{name:32s} {len(ui['nodes']):2d} nodes  "
              f"{len(ui['links']):2d} links  {widgets:3d} widget values{note}")
    if failed:
        sys.exit(f"\n{failed} workflow(s) did not survive the round trip -- "
                 "do not open these, the widget order is wrong")
    if args.dry_run:
        print(f"\n--dry-run: nothing written to {out}")
        return
    print(f"\n{out}: {written} written, {unchanged} already up to date")
    print(f"Open ComfyUI at {SERVER}. A source build (the comfy or "
          "comfy-local profile) "
          "lists them in the sidebar under Workflows. The packaged service "
          "keeps its own copies in the comfy-user volume and does not "
          "replace them, so open a changed graph there by hand.")


if __name__ == "__main__":
    main()
