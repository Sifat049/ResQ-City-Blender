# ResQ City in Blender: Stage 4, inside the buildings

> **Changed on 25 December 2026:** you can go inside on the website too. Unimart has a new plan with 8 rooms and 2 doors. UIU is turned, so its corridors have new names. See [`website.md`](website.md).

Date: 25 December 2026. Stage 4 of 6. Stages 1 to 3 are kept.

**Important: all floor plans are invented.** We found no real plan of any of these buildings. Only the outer shape is from the earlier stages. Please say "estimated plan" in the report and in the viva, never "the real inside".

## What is inside now

| Building | Floors | Rooms and corridors | Stairs | Exits | Lifts |
|---|---|---|---|---|---|
| Vatara Police Station | 3 | 47 | 2 | 2 | 0 |
| Baridhara Fire Station | 3 | 22 | 2 | 3 | 0 |
| Madani Hospital | 6 | 78 | 2 | 2 | 2 |
| Unimart | 1 | 6 | 0 | 4 | 0 |
| UIU | 13 | 289 | 3 | 2 | 2 |

Every room has a use (duty officer, lock-up, dormitory, ward, operating room, class, computer lab ...), furniture, lamps and an open door. Stairs have steps, handrails and a green exit sign. At every stair door there is a fire extinguisher.

- The UIU model has 13 levels, with the open ground floor. Its floors were closed, so our script cuts openings for the stairs and lifts. This happens only in our scene; the original model file does not change.
- Parts of the UIU floors at the outer edge stay empty. Two rooms on floor 1 were left out, because the model has no floor there.
- **UMCH (the big hospital next to UIU) and the masjid have no inside.** Their models are closed blocks. A new model would be needed.
- The lifts have doors, but no cabin that moves.
- We added a back door at the police station and at Madani Hospital, so that there are two ways out. These doors are invented too.

## How to look inside in Blender

1. Open `resq_city.blend`.
2. On the right, in the list (Outliner), find **INTERIORS** and click the small screen sign next to it. They are off at the start, so that the city stays fast.
3. Each building has one folder for each floor, for example `IN_uiu_03`. Hide `LANDMARK_...` to look in from outside.
4. Or choose a camera that starts with `CAM_in_` or `CAM_cut_` and press 0 on the number keys (View > Cameras > Active Camera).

The plans as pictures: `preview/plan_<building>.png`.

## Files

- `interior_plan.py` (new): the rooms, doors and furniture as numbers -> `data/interiors.json`. To change a room, change one line here.
- `navigation_generator.py` (new): how the rooms are connected -> `data/navigation.json`.
- `interior_generator.py` (new): builds everything in Blender.
- `data/uiu_shell.npz` (new): where the UIU model has floors and columns.
- `landmark_details.py`: back doors, plaster on the inside, windows you can look out of. Only `city_assembler.py` switches this on (`INSIDE`), so the game export `export_game.py` gets the same closed buildings as before. `city_assembler.py`: cameras for the insides. `validate_city.py`: more checks, writes `data/stage4_checks.json`.

Make again: `python3 interior_plan.py`, `python3 navigation_generator.py`, `python3 city_assembler.py --render in_,cut_`.

## Checks

All ok, in `data/stage4_checks.json`:

- A person (a disc of 44 cm) can walk from every room to a stair or an exit, around walls, furniture and the UIU columns. The first try found one blocked room in the hospital (beds too close together); it is fixed.
- Every room has at least two ways out (two stairs, or a stair and an exit).
- Steps are 15.9 to 18.0 cm high and 27.7 to 29.0 cm deep. The narrowest door is 85 cm.
- All checks from Stage 2 and 3 are still ok. The file is 97 MB.

Longest way out, from the farthest corner of a room (straight lines, without the way around tables, so the real way is a bit longer):

| Building | Metres | From |
|---|---|---|
| Vatara Police Station | 46.9 | floor 2 |
| Baridhara Fire Station | 52.7 | floor 2 |
| Madani Hospital | 82.1 | floor 5 |
| Unimart | 26.6 | shop |
| UIU | 202.9 | floor 12 |

These numbers belong to our invented plans, not to the real buildings.

Not tested: speed on the MacBook with the insides switched on. The game does not use these insides yet.

## What is left

- Stage 5: rescue things (routes for vehicles, dangers, safe places, walking surface for people).
- Stage 6: make it light and export it.
