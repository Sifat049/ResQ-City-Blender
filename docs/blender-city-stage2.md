# Blender city, Stage 2: city layout and environment

> **Changed on 25 December 2026:** UIU was turned 90 degrees wrong here. It is right now, see [`website.md`](website.md).

State: 2026-12-24. Files are in `tools/blender/city/`. Stage 1 files are still there. The game itself (`src/`) was **not** changed.

![Notun Bazar](../tools/blender/city/renders/4_notun_bazar.png)

## Open it

`tools/blender/city/resq_city.blend`, made with Blender 5.3. Pictures are packed inside, nothing else is needed.

| You want | Do this |
|---|---|
| Look from one of the 5 cameras | click a camera in `CAMERAS`, then View > Cameras > Set Active Object as Camera |
| Real-time colours | shading button "Rendered" (Eevee is already set) |
| It is slow | switch off the eye of `VEGETATION`, then of `BUILDING_DETAIL_NEAR` |
| Best pictures | Render Engine > Cycles, F12. Or `city_assembler.py -- --open` |

## What is in the scene

| Part | Number | Where it comes from |
|---|---|---|
| Buildings | 4902 from OSM + the fire station | outline: OSM. Look: invented |
| Landmark models | UIU, United Medical College Hospital, Masjid Al Mustafa | UIU 3D Packs by MD Anik Hasan, CC BY-NC 4.0 |
| Streets | every OSM road that a vehicle can use | middle line: OSM. Width: mostly estimated |
| Foot bridges over Pragati Sarani | 2 | line and stairs: OSM. Height 5.8 m: estimated |
| Trees and bushes | 9998 and 3425 | decoration. Only 14 trees are from OSM |
| Lamps, electric poles, benches, bins | 233, 1192, 140, 183 | decoration |
| Bus shelters, traffic signals, speed signs | 3, 3, 10 | bus stops, signal junction and speed limits: OSM |
| Vehicles | 1635 of 11 kinds | our own models from `make_vehicles.py`. We drive on the left |

Collections: `CITY_GROUND`, `ROAD_NETWORK` (`MAIN_ROADS`, `SECONDARY_ROADS`, `SIDEWALKS`), `BUILDING_FOOTPRINTS` (`BUILDING_WALLS`, `BUILDING_ROOFS`, `BUILDING_DETAIL_NEAR`), `IMPORTANT_LANDMARKS`, `VEGETATION`, `STREET_ASSETS`, `BASIC_VEHICLES`, `LIGHTING`, `CAMERAS`, `ASSET_LIBRARY`.

## Checked against OpenStreetMap

`validate_city.py` measures the finished Blender file, not the plan. All numbers are in `data/stage2_checks.json`.

| Check | Result |
|---|---|
| OSM road lines that lie on our asphalt | 100 % |
| Notun Bazar to UIU, and fire station to UIU, on asphalt all the way | 100 % |
| Asphalt in one connected piece | 97.2 % (the rest are streets that are cut off at the border) |
| Building outline the same as on OSM | 4506 of 4902 |
| Building outline cut, because it stood on a road or in a neighbour | 396 |
| Middle of a building, distance to OSM | half: 0 m, 95 %: under 0.6 m, worst: 7.1 m |
| Buildings inside each other, or on asphalt | 0 |
| UIU, UMCH, Masjid: middle of the model to the verified place | 7.6 m, 3.1 m, 2.3 m |
| Police station to UIU | 2636 m in Blender, 2633 m on the globe |

**Careful:** this shows that we follow OSM. It does not show that OSM is right everywhere.

## Estimated or missing (please read before the viva)

| What | State |
|---|---|
| Floors of buildings | real for **7** (OSM). 4710 use the estimate that the game already has, 157 are guessed from the size, 28 low halls next to UIU Road and the fire station were judged by eye on a satellite picture |
| Facades, colours, shops, signs | invented. Shop signs only have general words (pharmacy, tea stall). Real names only on landmarks |
| Road width | real for 2 OSM roads. 21.5 of 48.8 km of small streets were made narrower, so that they fit between the houses |
| 70 OSM buildings | left out: they lie on a road or are too small after the cut |
| Notun Bazar junction | on OSM the divider of Pragati Sarani is closed there. We kept it like that. Please check at the place |
| Fire station outline | not on OSM. Drawn by eye, about 28 x 18 m |
| Most of the UMCH complex | not on OSM. We use the 3D model instead |
| Height of the land | flat. Water lies 1.2 m lower (estimate) |
| Canal next to UIU | line from OSM, width 20 m by eye |
| Metro building site, walls, gates | not in the scene |
| Outside the boundary | empty land, we have no data there |

## Size and speed

| | |
|---|---|
| `resq_city.blend` | 94 MB |
| Triangles stored | 3.0 million |
| Triangles with all copies | 12.8 million in the viewport, 32.3 million in a picture |
| Building the whole city | about 25 s in our test |

How it stays small: one facade picture for all houses, copies instead of real trees and cars, squares of 250 m, simple trees and cars in the viewport, balconies and shop signs only along Madani Avenue, at Notun Bazar and at UIU (943 buildings).
**Not measured:** frames per second on the MacBook Air M4. We had no graphics card for the test. Eevee was tested with a small part of the city: it works and looks right.

## Scripts

| Script | Does | Needs |
|---|---|---|
| `city_layout.py` | the exact plan in 2D | numpy, shapely |
| `make_textures.py` | paints all pictures | numpy, opencv, cairocffi, pillow |
| `city_kit.py` | shared tools | Blender |
| `terrain_generator.py`, `road_generator.py`, `building_generator.py`, `landmark_generator.py`, `environment_generator.py` | one part each | Blender |
| `city_assembler.py` | puts all together, light, cameras, pictures, saves | Blender |
| `validate_city.py` | the checks above | bpy, numpy, shapely |

```
cd tools/blender/city
/Applications/Blender.app/Contents/MacOS/Blender --background --python city_assembler.py -- --render none
```

The first two scripts only have to run again when the map or the pictures change. Their results are saved in `data/` and `assets/`.
`landmark_generator.py` is here earlier than planned, but it only places the three models. New landmark models come in Stage 3.

## Next: Stage 3

Own models for the police station, the fire station, Madani Hospital and Unimart. For this we need photos: front, side, gate. Then UIU and UMCH can also be moved in the game.

## Credits and files

- Map: © OpenStreetMap contributors, ODbL. Font on the signs: Hind Siliguri, SIL Open Font License (`assets/fonts`). Landmark models: UIU 3D Packs by MD Anik Hasan, CC BY-NC 4.0, so no commercial use. Everything else is made by our scripts. Please add the font to `CREDITS.md`.
- GitHub: `resq_city.blend` is 94 MB and GitHub does not take files over 100 MB. Better do not push it. Everybody can make it again with `city_assembler.py`.
