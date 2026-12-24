# ResQ City: the 3D city in Blender

The real area from **Notun Bazar to UIU** (Dhaka), built as a 3D city in Blender.
It is the city of our AOOP project **ResQ City**, a multiplayer emergency-response game.

Made by **Sifat**, Team Krypton, United International University.

![The city from above](tools/blender/city/renders/2_aerial.png)

| | |
|---|---|
| ![Notun Bazar](tools/blender/city/renders/4_notun_bazar.png) Notun Bazar | ![UIU](tools/blender/city/renders/5_uiu.png) UIU and Masjid Al Mustafa |
| ![Police station](tools/blender/city/renders/6_police.png) Vatara Police Station | ![Fire station](tools/blender/city/renders/7_fire_station.png) Baridhara Fire Station |
| ![Madani Hospital](tools/blender/city/renders/8_madani_hospital.png) Madani Hospital | ![Street](tools/blender/city/renders/3_street.png) Street view |

## Open it

1. Install **Blender 5.3** (the files were saved with this version).
2. Download [`tools/blender/city/resq_city.blend`](tools/blender/city/resq_city.blend) (95 MB). The pictures are packed inside, so this one file is enough.
3. Open it. For a ready view: click a camera in the collection `CAMERAS`, then **View > Cameras > Set Active Object as Camera**.

If Blender is slow, switch off the eye of `VEGETATION`, then of `BUILDING_DETAIL_NEAR`.

## What is inside

| Part | Number |
|---|---|
| Area | 3613 x 955 m |
| Buildings from OpenStreetMap | 4902 |
| Trees and bushes | 9998 and 3425 |
| Vehicles | 1635 of 11 kinds |
| Special buildings | UIU, United Medical College Hospital, Masjid Al Mustafa, Vatara Police Station, Baridhara Fire Station, Madani Hospital, Unimart |

## Folders

| Folder | What |
|---|---|
| `tools/blender/city/` | the city: `resq_city.blend`, the Python scripts that build it, map data, textures, rendered pictures |
| `tools/blender/` | scripts for the vehicles, people, and the rooms inside UIU, the stations and the hospitals |
| `src/main/resources/static/models/` | all finished models as `.glb` files for the game: city squares, buildings outside and inside, vehicles, people |
| `src/main/resources/static/img/`, `data/` | pictures and map files that belong to these models |
| `docs/` | how every stage was made and checked |

The folders have the same names as in the game project, so the scripts find their files.
Most `.glb` files are compressed (meshopt), and Blender may not import them directly. Use the `.blend` file for looking and editing.

## Build the city again

```
cd tools/blender/city
blender --background --python city_assembler.py -- --render none
```

This writes a new `resq_city.blend`. On a Mac, `blender` is `/Applications/Blender.app/Contents/MacOS/Blender`.

## What is real and what is not

- Roads, building outlines and places come from OpenStreetMap.
- The look of ordinary houses, their colours, shops and signs are invented. Most building heights and street widths are estimates.
- The police station and Madani Hospital follow photos. The fire station and the front of Unimart are invented.
- The rooms inside the buildings are invented. We do not have real floor plans.

More in [`docs/blender-city-stage2.md`](docs/blender-city-stage2.md) and [`docs/blender-city-stage3.md`](docs/blender-city-stage3.md).

## Credits and licences

- Map: © OpenStreetMap contributors, [ODbL](https://opendatacommons.org/licenses/odbl/).
- UIU, United Medical College Hospital and Masjid Al Mustafa: [UIU 3D Packs](https://github.com/mdanikhasan-me/UIU-3D-Packs) by MD Anik Hasan, [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/), changed by us. **So this city may not be used commercially.**
- Bangla font: Hind Siliguri, SIL Open Font License.

The full list is in [`CREDITS.md`](CREDITS.md). Parts of it are about the game, which is not in this repository.
