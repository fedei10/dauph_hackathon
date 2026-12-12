# Kelma design assets

Next.js serves everything here from `/assets/...`, for example `/assets/pictograms/colour/water.svg`.

## palettes
- `palettes.css`: CSS variables. Set `data-palette="kelma"` (or another id) on an element.
- `palettes.json`: the same colours with names, status and the lowest text contrast on a word tile.
- `preview.svg`: all palettes side by side.

`kelma` is the recommended palette, with `kelma-quiet`, `kelma-strong` and `kelma-night` as per-child modes. The shortlist is `sage`, `jasmine`, `sea` and `playroom`. The final palette is not chosen yet.

The `kelma` palettes have no `success` colour: show success with a check mark.

The six word colours have fixed meanings: people, actions, describing, things, social, feelings. Never use colour alone to carry the meaning.

## pictograms
158 words in Tunisian Derja. `index.json` lists each `id`, its `derja` label, `class` (word colour), `group` and `files`.

For each name in `files`:
- `colour/<name>.svg` and `black-white/<name>.svg`
- `colour/<name>-small.svg` and `black-white/<name>-small.svg`, for about 32 px

Most pictures with a child have a `-boy` and a `-girl` file. `mama` has `-no-scarf` and `-scarf`.

A speech therapist and native Derja speakers still need to review the words and pictures.

## mascots
- `playful-fennec`: the latest version. Eight poses and an app icon.
- `first-options`: fennec, turtle, cat and the logo letter, in four poses.
- `realistic-fennec`: PNG only, because the SVG files are about 2 MB each.

The mascot never appears on the talking board, never points to an answer in a game and never looks sad. Use `alt=""`.
