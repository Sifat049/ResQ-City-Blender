# The Blender city in the game

The city made in Blender (`tools/blender/city`, `resq_city.blend`) is now the city of the game: streets, footpaths, houses, trees, poles,
lamps, foot bridges and signs stand where they stand in Blender. The `.blend` file and the plan are not changed.

## How it works

1. `tools/blender/city/city_to_map.py` writes the outlines of the houses into `map.json`. The **Java server** and the browser both read this
   file, so a wall that you see is also a wall for the police cars that the server drives.
2. `tools/blender/city/export_game.py` runs the same Python generators that made the `.blend` file and writes small web files:
   - `models/city/ground.glb`: ground, asphalt, road lines, footpaths, dividers, water, foot bridges
   - `models/city/<column>_<row>.glb`: the houses, one file for every 250 m square (56 files)
   - `models/city/lm_police.glb`, `lm_fire.glb`, `lm_madani.glb`: the Stage 3 models of the police station, the fire station and Madani Hospital
   - `models/city/props.glb` and `data/city_props.json`: palms, poles, lamps, benches and where they stand
3. `js/world/city.js` loads a square when the camera comes near. Before that, and far away, plain blocks with the same paint are shown.
   If a file is missing, the plain blocks and plain streets stay and the game goes on.

| Graphics | Blender houses until | Balconies, signs until | Full trees until |
|---|---|---|---|
| Low | 220 m | never | never (light trees) |
| Medium | 420 m | 70 m | 40 m |
| High | 800 m | 170 m | 130 m |

## What is different from the Blender file, and why

`tools/blender/city/game_plan.py` changes three things for the game:

- Many side streets were 2.8 m wide between the houses. A fire truck is 2.45 m wide. So 1013 houses are cut back a little, 47 very small ones
  are left out, and streets for trucks are 5.8 m wide.
- The two streets at the corner of Madani Hospital are 2 to 3 m farther from its wall.
- UIU and United Medical College Hospital stood on the corner of a street. They moved 13 m and 10 m.
- Things that stood on a street are moved to its edge or taken out.

Not in the game: mirrors and soft light of Blender, normal maps, and the parked cars (the game has its own moving cars).
The fire station moved to its real place, opposite the police station.

## Make it again

```
pip install bpy numpy opencv-python-headless pillow "shapely>=2.1"
python tools/blender/city/city_to_map.py
python tools/blender/city/export_game.py  <path of gltfpack/cli.js>
python tools/blender/make_stations.py     <path of gltfpack/cli.js>
```

For the Bangla sign boards of the two small clinics, set `BANGLA_FONT` to a Bangla font file first. Do not run `place_models.py` any more.
