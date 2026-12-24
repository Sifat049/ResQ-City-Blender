# Blender city, Stage 1: geographic research

State: 2026-12-24. Files are in `tools/blender/city/`. The game itself was **not** changed in this stage.

![Map](../tools/blender/city/preview/stage1_overview.png)

## Boundary

| | |
|---|---|
| Latitude, longitude | 23.79489 to 23.80353 N, 90.42169 to 90.45716 E |
| Size | 3613 x 955 m |
| Middle point (0, 0) | 23.79921 N, 90.439425 E. x = east, y = north, metres |

This is the same area, middle point and formula as `static/data/map.json`. Everything we make in Blender fits into the game without moving it.

## Where the data comes from

| Source | Used for | Licence |
|---|---|---|
| OpenStreetMap, file of 2026-12-07 | roads, building outlines, places | ODbL, credit needed |
| Google Maps | only to compare the place of 8 landmarks | nothing copied into our files |
| Esri World Imagery (satellite) | looked at by eye: UIU, UMCH, Notun Bazar | no picture saved |
| News and official pages | name and facts of landmarks | links in `data/landmarks.json` |

## What we have

| Thing | Number | Remark |
|---|---|---|
| Buildings (outlines) | 4979 | 25 have a name |
| Buildings with floors or height | **7** | the biggest gap, see below |
| Roads | 460 (464 pieces after cutting) | 63.1 km that vehicles or people can use |
| Roads with a real width | **2** | all other widths are estimates, the same as in the game |
| Junctions (3 or more arms) | 412 | |
| Traffic signals, bus stops, crossings | 1, 3, 1 | OSM has very few of them |
| Road network | 1546 of 1584 points are connected | the rest are short pieces cut at the border |

Notun Bazar to UIU by road: 4103 m with the one-way rule, 3105 m without. Madani Avenue has two one-way lines on OSM, so a car from Notun Bazar passes UIU Road and turns back at the next U-turn. For a fire truck this matters: fire station to UIU is 3930 m, or 2932 m if it may cross the divider at UIU Road.

## Landmarks

"Verified" means: OSM and at least one independent source show the same place. All links are in `data/landmarks.json`.

| # | Landmark | Latitude, longitude | Status |
|---|---|---|---|
| 1 | Notun Bazar (junction and market area) | 23.798294, 90.423971 | verified |
| 2 | Vatara Police Station | 23.797444, 90.424010 | verified |
| 3 | Baridhara Fire Station | about 23.79811, 90.42411 | **corrected**: confirmed by the team, middle by eye |
| 4 | Madani Hospital Ltd | 23.798826, 90.426220 | verified |
| 5 | United Medical College Hospital | about 23.79812, 90.44677 | **corrected**, by eye |
| 6 | United International University | 23.797790, 90.449888 | verified |
| 7 | Unimart Metro ("UIU Unimart") | 23.797128, 90.448797 | **check**: area is sure, exact shed is not |
| 11 | Masjid Al Mustafa | 23.799594, 90.448193 | verified |
| 13 | Farazy Hospital, Notun Bazar | 23.797989, 90.427767 | verified |

Only on OSM, not checked with a second source: UITS, Solmaid School, Jamia Madania, Khandker Super Market, Ashraf Tower, Shwapno, Chef's Table Courtside, Ma O Shishu Clinic, DESCO.

## What we found out

1. **UIU stands in the wrong place in the game.** `place_models.py` has it at x 1040, y -47, the middle of the whole campus. That is the playing field. The real building is about 110 m farther south, around x 1060, y -152. OSM has its outline (way 499850413), so the sentence "UIU has no outline on OpenStreetMap" in `phase4-real-buildings.md` is not right. The 3D model fits this outline in size.
2. **UMCH stands in the wrong place too**, about 87 m too far west. OSM has the name on a small building of 28 x 22 m. The real complex is about 115 x 95 m, and its front is on the south side.
3. **The fire station is wrong on OSM and in the game.** It is opposite the police station, a little to the left, on the north side of Madani Avenue. The team confirmed it, and Google Maps and a banglanews24 report say the same. OSM has the name about 120 m farther south. The real building has no outline on OSM.
4. **Outlines touch roads.** 1261 outlines overlap a road that has our estimated width, 301 of them by more than 30 %. Stage 2 must make those roads narrower or cut the outlines.
5. **OSM is not complete in United City.** Most of the UMCH complex has no outline.
6. The metro (MRT Line 5) is being built at Notun Bazar. We leave it out for now.

## Building heights

Without a height source, the height of 4972 buildings is a guess. The best free source we found is Google Open Buildings 2.5D Temporal (2016 to 2023, about 4 m resolution, CC BY 4.0 or ODbL). It has to be downloaded with a Google Earth Engine account. If we do not use it, Stage 2 marks every height as "estimated".

## Plan for the next stages

| Stage | Scripts | Result |
|---|---|---|
| 1 | `geographic_data.py`, `osm_importer.py` | done |
| 2 City layout | `road_generator.py`, `building_generator.py` (walls only) | roads with footpath and divider, all buildings with height, UIU and UMCH at the right place |
| 3 Landmarks | `landmark_generator.py` | police, fire station, Madani Hospital, Unimart. UIU, UMCH and the masjid already have models (UIU 3D Packs, CC BY-NC 4.0), they are only moved |
| 4 Interiors | `interior_generator.py` | rooms, corridors, stairs, exits. UIU already has six floors inside. All plans are invented and marked so |
| 5 Rescue | `navigation_generator.py`, `rescue_environment.py` | walking areas, exits, routes, safe zones, hazards. Our 11 Blender vehicles are used again |
| 6 Together | `city_assembler.py` | one scene in tiles, near and far versions, `.glb` files for the three.js game, speed test |

How it gets into the game: Blender writes `.glb` files, three.js loads them like the models of Phase 4. The Java server keeps using `map.json`, so walls and doors stay the same on both sides.

## Run it yourself

```
cd tools/blender/city
python3 geographic_data.py
/Applications/Blender.app/Contents/MacOS/Blender --background --python osm_importer.py
```

Then open `stage1_map.blend` (made with Blender 5.3; an older Blender may not open it, but the script makes a new one).

## Tested

`osm_importer.py` ran with Blender 5.3.1 without errors. Its own checks passed: 4979 outlines, ground area, 460 roads, 18 landmarks. Police station to UIU is 2636 m in Blender and 2633 m on the globe.
**Not tested:** Blender on the Mac. Nobody has been at the place to compare.
