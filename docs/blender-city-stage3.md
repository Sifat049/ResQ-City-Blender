# ResQ City in Blender: Stage 3, the important buildings

> **Changed on 25 December 2026:** Unimart was in the wrong hall and its front was invented. It is now at the right place and follows photos, see [`website.md`](website.md).

Date: 24 December 2026. Stage 3 of 6. Stage 1 (map data) and Stage 2 (city) are kept; the same `resq_city.blend` now has better buildings.

## What is new

Four places had only a general building in Stage 2. Now each has its own model, with window openings, frames, steel grills, doors, signs and a roof.

| Place | Look comes from | What we made |
|---|---|---|
| Vatara Police Station | photos: Wikimedia Commons, a news video | cream walls, 3 floors, long windows with grills, porch with the green sign, gate with the long white sign, yard, courtyard with round balconies |
| Madani Hospital | photos: madanihospital.com, archhms.com | blue glass front, shops and black steps below, white-green sign, brick sides, wide tin roof on top |
| Baridhara Fire Station | **no photo found: the look is invented** | 4 vehicle doors (one open), 3 floors, tower, red and white, sign |
| Unimart | hall with tin roof: satellite picture. **Front: invented** | glass front, sign, small roof at the door, carts |

UIU, the UMCH hospital and the masjid already had their own models (UIU 3D Packs). They did not change.

## What is a guess (please check)

- **Fire station**: which building it is, its size, its height and its whole look. Only the place "opposite the police station, a bit left" is from you.
- **Police station**: 3 floors is from the photos. The height in metres, the number of windows and the exact place of the gate are guesses. The courtyard size is a guess too.
- **Madani Hospital**: 6 floors of 3.3 m is counted by eye from the photo (Stage 2 had guessed 8). That the front looks south is a guess from the map. Windows on the sides are a guess.
- **Unimart**: which hall it is, the height and the front.
- Police and hospital emblems are left out on purpose. The signs have only words.

Because of this, do not say that these four buildings are exact copies. Place and outline are from OpenStreetMap for the police station, the hospital and Unimart.

## Files

- `landmark_details.py` (new): the four models. `building_generator.py` does not make the old general ones any more.
- `environment_generator.py`: no decoration trees in front of gates and signs; the police cars now stand in the yard.
- `make_textures.py`: new picture `assets/textures/signs_landmarks.jpg`.
- `city_assembler.py`: cameras 6 to 9. `validate_city.py`: also checks the new models, writes `data/stage3_checks.json`. The Stage 2 result stays in `data/stage2_checks.json`.

Make everything again: `python3 city_assembler.py --render all` (or in Blender: `blender -b -P city_assembler.py -- --render all`).

## Checks (24 December 2026)

All ok, in `data/stage3_checks.json`:

- The police station, hospital and Unimart models stand exactly on the plan outline (0.0 m off).
- The fire station model is smaller than the plan outline (one corner 4.6 m inside), because the plan there goes around the madrasa.
- Building outlines standing in each other: 0. On asphalt: 0.
- 45,636 new triangles for the four models. The file is 95 MB.

Not tested: speed (FPS) on the MacBook, and the insides, which do not exist yet.

## What is left

- Stage 4: insides (floors, rooms, stairs, lifts, exits). No real floor plans were found so far, so they will be made up and marked so.
- Stage 5: rescue things (routes, safe places, dangers, walk map).
- Stage 6: make it light and export it.
