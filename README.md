# ResQ City: the 3D city in Blender

The real area from **Notun Bazar to UIU** (Dhaka), built as a 3D city in Blender, and a website where everybody can walk through it.

Made by **Sifat**, Team Krypton, United International University. The city belongs to our AOOP project ResQ City.

![The city from above](tools/blender/city/renders/2_aerial.png)

| | |
|---|---|
| ![Notun Bazar](tools/blender/city/renders/4_notun_bazar.png) Notun Bazar | ![UIU](tools/blender/city/renders/5_uiu.png) UIU and Masjid Al Mustafa |
| ![Police station](tools/blender/city/renders/6_police.png) Vatara Police Station | ![Fire station](tools/blender/city/renders/7_fire_station.png) Baridhara Fire Station |
| ![Madani Hospital](tools/blender/city/renders/8_madani_hospital.png) Madani Hospital | ![A lab in UIU](tools/blender/city/renders/in_uiu_lab.png) A lab in UIU (invented plan) |

## The website

The folder `web/` is a finished website. It needs no build step.

**Put it online with Vercel:** import this repository on [vercel.com/new](https://vercel.com/new) and press **Deploy**. `vercel.json` already says that only `web/` goes online. After that, every push updates the website.

**Look at it on your own computer:**

```
cd web
python3 -m http.server 8000
```

Then open http://localhost:8000. Opening `index.html` with a double-click does not work, because browsers do not load 3D files that way.

| Do this | With |
|---|---|
| move | W A S D, or the left thumb on a phone |
| look around | drag, or the right thumb |
| faster | Shift |
| up and down (fly) | E and Q |
| change between walk and fly | F |
| go to a place | click it on the map |

If the city is slow: **About > Graphics > Low**.

## The Blender file

1. Install **Blender 5.3** (the files were saved with this version).
2. Open [`tools/blender/city/resq_city.blend`](tools/blender/city/resq_city.blend) (97 MB). The pictures are packed inside, so this one file is enough.
3. **View > Navigation > Walk Navigation**, then W A S D and the mouse.

If Blender is slow, switch off the eye of `VEGETATION`, then of `BUILDING_DETAIL_NEAR`. How to see the rooms inside: [`docs/blender-city-stage4.md`](docs/blender-city-stage4.md).

## What is inside

| Part | Number |
|---|---|
| Area | 3613 x 955 m |
| Buildings from OpenStreetMap | 4902 |
| Trees | about 10,000 |
| Vehicles | 1635 of 11 kinds |
| Special buildings | UIU, United Medical College Hospital, Masjid Al Mustafa, Vatara Police Station, Baridhara Fire Station, Madani Hospital, Unimart |
| With rooms inside (only in Blender) | UIU, Vatara Police Station, Baridhara Fire Station, Madani Hospital, Unimart |

## Folders

| Folder | What |
|---|---|
| `web/` | the website: page, 3D files, pictures |
| `tools/blender/city/` | the city: `resq_city.blend`, the Python scripts that build it, map data, textures, rendered pictures |
| `tools/blender/` | scripts for the vehicles, the leaves and the UIU models |
| `docs/` | how every stage was made and checked |

After a change in the city, make the files of the website again:

```
pip install bpy numpy opencv-python-headless pillow
npm install gltfpack
python tools/blender/city/export_web.py node_modules/gltfpack/cli.js
```

## What is real and what is not

- Roads, building outlines and places come from OpenStreetMap.
- The look of ordinary houses, their colours, shops and signs are invented. Most building heights and street widths are estimates.
- The police station and Madani Hospital follow photos. The fire station and the front of Unimart are invented.
- All rooms inside the buildings are invented. We do not have real floor plans.

## Credits and licences

- Map: © OpenStreetMap contributors, [ODbL](https://opendatacommons.org/licenses/odbl/).
- UIU, United Medical College Hospital and Masjid Al Mustafa: [UIU 3D Packs](https://github.com/mdanikhasan-me/UIU-3D-Packs) by MD Anik Hasan, [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/), changed by us. **So this city may not be used commercially.**
- Font: Hind Siliguri, SIL Open Font License. 3D in the browser: three.js, MIT.

The full list is in [`CREDITS.md`](CREDITS.md).
