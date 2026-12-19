# Installing it for Claude

This repo is a Claude Code plugin. It ships ten skills that drive the pipeline
and the MCP server definitions that go with them.

## Install

First add the repo as a marketplace, then install the plugin.

**In Claude Code:**

```
/plugin marketplace add Parareal-Systems/game-asset-engine
/plugin install game-asset-engine@game-asset-engine
```

**Or from the command line:**

```sh
claude plugin marketplace add Parareal-Systems/game-asset-engine
claude plugin install game-asset-engine@game-asset-engine --scope user
```

`--scope` can be `user` (just you, in every project), `project` (committed to
this repo, so collaborators get it too), or `local` (just you, in this repo
only).

**Or skip installing and load it straight from disk.** From the repo root:

```sh
claude --plugin-dir .
```

It loads the plugin for that session only. This is better while you're still
editing the repo, since you always test what is on disk.

Installing the plugin gives you the skills, which drive the pipeline from a
shell. Driving it from a client that has no shell, or one that is not on this
machine, is a separate registration and is not part of the plugin: see
[the MCP server](/guide/mcp).

::: tip Private repos need working git credentials
`marketplace add` clones the repo with your git credentials. If GitHub CLI or
SSH auth is already set up, a private repo installs fine. If not, the add fails
at the clone step, and the error says nothing about permissions.
:::

## Check it took

```sh
claude plugin list
claude plugin details game-asset-engine@game-asset-engine
```

The second prints the component inventory and what each skill costs in tokens:

```
Component inventory
  Skills (10)  asset-cleanup, asset-pipeline, character-source, concept-edit, daz-figure, game-music, ground-texture, lip-sync, mesh-budget, pose-sheet
  MCP servers (1)  meshy

Projected token cost
  Always-on:   ~1,265 tok   added to every session
```

Skills are discovered from `skills/<name>/SKILL.md`. You do not list them in
`plugin.json`.

## If you are packaging your own

Two manifests, and missing the second is the one that bites:

- `.claude-plugin/plugin.json` describes the plugin.
- `.claude-plugin/marketplace.json` is what makes the repo installable **from
  GitHub**. Without it, `marketplace add` fails with `Marketplace file not found`
  even though the plugin itself is perfectly valid.

Check both before pushing:

```sh
claude plugin validate .
claude plugin validate .claude-plugin/marketplace.json
```

Pointed at `.claude-plugin/plugin.json` instead, the check also passes, with
one warning: `CLAUDE.md at the plugin root is not loaded as project context`
(run on 2026-09-16). That is intended in this repo. `CLAUDE.md` holds the rules
for editing the repo and is read only by Claude working in the repo root, so
installers should not get it.

## You do not invoke skills by name

Skills are selected from their `description` frontmatter, so you describe what
you want in ordinary language and the right one is chosen.

| Say something like | Runs |
|---|---|
| "make me a mossy stone golem for the map" | `asset-pipeline` |
| "use that one but swap the shoulder pauldron" | `concept-edit` |
| "render walk and attack sheets for the golem" | `pose-sheet` |
| "I need a tileable swamp ground texture" | `ground-texture` |
| "I need a looping battle theme for the boss fight" | `game-music` |
| "make this portrait talk", "lip sync this line" | `lip-sync` |
| "I downloaded Genesis 9 from Daz", "render a Genesis character's visemes" | `daz-figure` |
| "how many faces should this be", "rig this 600k mesh" | `mesh-budget` |
| "tidy up, I'm done with this asset" | `asset-cleanup` |
| "can I use my Character Creator character in my game", "is Character Generator output mine" | `character-source` |

That is why the descriptions are written from your side rather than the
implementation's. If you add a skill, write its description as the words someone
would actually say.

## What happens first, every time

Every skill runs `scripts/doctor.py` before doing anything.

It's not ceremony. Almost every confusing failure is something ordinary that
the health check looks at: Docker, the GPU runtime, `.env`, the image, the
container, the server, the node packs, Blender, sparse convolution, the weights
and the output folders. Each surfaces much later disguised as a broken
workflow. Checking first removes the guessing. If something is missing, the
skill walks you through fixing it instead of trying to work around it.

## How the skills are meant to behave

**One stage per turn.** Concept art is shown and approved before a mesh is built,
and the mesh before a rig. The gates are deliberate: a rejected mesh three stages
later costs far more than a rerolled image, which takes thirty seconds. If Claude
runs two stages without asking, that is a bug, not efficiency.

**It shows you the picture.** Every generated image is read back into the
conversation. A printed file path is not a result, and a skill that reports one
has skipped the only check that matters. The one exception is `daz-figure`:
whether a Daz render may go into a chat model is open under Daz's AI clause, so
you open its sheets yourself and Claude gives their pixel counts
([Daz figures](/guide/daz-figures#what-was-not-tested)).

**It checks instead of assuming.** Face counts, body counts, bone names and node
availability are read off the running server and the real files. Nothing is
described from memory. The commands to do that are written into each skill, so
you can run them yourself.

**It says what it chose and why.** Which generator, which camera angle, what it
added to your prompt. Generator choice in particular has licensing consequences,
so it should never be silent.

## Bring your own art direction

The prompt library ships **technique**, not a look.

Each `prompts/*/_style.txt` carries the clauses that make an image convert cleanly
to 3D: one subject, whole thing in frame, plain background, even lighting, large
readable shapes, clean hems. Every one of those is preventing a specific failure.
In the middle sits an `<<< ART DIRECTION: ... >>>` slot.

Put your project's style in that one phrase and change nothing else. The style is
composed with the subject when a generation runs, so it is genuinely one file.

`prompts/examples/` holds one project's filled-in version, so you can see what a
finished art direction looks like. Nothing in the default path reads from it.

::: tip This is the part worth getting right
A shared style file is the highest-leverage place to contaminate a whole asset
set. Bake a house style into the default and every generation silently carries
it. That is why the technique and the art direction are separated here rather
than written as one paragraph.
:::

## MCP servers

This repo's own pipeline is served as MCP tools by `mcp/server.py`, which is
registered by hand rather than shipped here, because it needs the Docker socket
and a plugin's servers start for every installer with no per-server opt out.
[The MCP server](/guide/mcp) covers it.

What the plugin does ship is `.mcp.json`. Keys come from the environment, never
from the repo:

```sh
export MESHY_API_KEY=...
```

Meshy is a hosted service, so it complements this pipeline rather than being part
of it. It is useful when you want a mesh without a local GPU, or to compare a
hosted generator against the local one. Checked on 2026-09-16 against the
[Meshy MCP server README](https://github.com/meshy-dev/meshy-mcp-server#readme)
and the 0.5.1 package:

- **The API key needs a Pro plan or above**, and most tools cost credits. The
  README lists the price of each.
- **Downloads are saved to `meshy_output/`** under the directory the server runs
  in, which Claude Code sets to the project you opened. If you installed the
  plugin, that is your own game repo, so add `meshy_output/` to its ignore file.
- **The face count can be set.** An export can be photogrammetry scale, often
  around two million triangles, far more than anything here produces. Smart
  topology takes a configurable polycount, and remeshing takes a
  `target_polycount` from 100 to 300,000. See
  [face counts and decimation](/guide/decimation) before importing one.
- **The version is not pinned.** `.mcp.json` runs
  `npx -y @meshy-ai/meshy-mcp-server` with no version, so each start can pick
  up a new release. 0.5.1 was current on 2026-09-16.

## The skills

| Skill | For |
|---|---|
| `asset-pipeline` | Prompt to rigged model, with a gate at every stage |
| `concept-edit` | Change one element of an approved image without redrawing it |
| `pose-sheet` | Sprite sheets, facing sheets, and authoring bone poses |
| `ground-texture` | Tileable terrain, and fixing seams |
| `game-music` | Licence-clear instrumental music, looped without a seam |
| `lip-sync` | Talking portraits: mouth shapes timed to voice lines, with a preview |
| `daz-figure` | Daz Genesis figures: installed outside the repo, imported into Blender and their visemes rendered; only the renders may ship |
| `character-source` | Characters from commercial tools: what may ship, stated before any file is touched, and kept out of the AI stages |
| `mesh-budget` | Face counts, decimation, rigging heavy meshes |
| `asset-cleanup` | Curate the keepers, sweep the rest |

## Writing your own

Put it in `skills/<name>/SKILL.md` with frontmatter:

```markdown
---
name: my-skill
description: What it does, and the phrases someone would use when they want it.
---
```

Two things make a skill work here. Start the body with the health check, the way
every skill in this repo does. And write the description from the user's side:
name the problem and the words they would say, not the implementation.
