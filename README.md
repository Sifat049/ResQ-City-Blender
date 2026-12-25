# ResQ City: the 3D city in Blender

The real area from **Notun Bazar to UIU** (Dhaka), built as a 3D city in Blender, and a website where everybody can walk, drive or fly through it and go inside six buildings, by day and by night.

Made by **Sifat**, Team Krypton, United International University. The city belongs to our AOOP project ResQ City.

![The city from above](tools/blender/city/renders/2_aerial.png)

| | |
|---|---|
| ![Notun Bazar](tools/blender/city/renders/4_notun_bazar.png) Notun Bazar | ![UIU](tools/blender/city/renders/5_uiu.png) UIU from the south, with the main gate |
| ![UIU from its field](tools/blender/city/renders/5b_uiu_field.png) UIU from its playing field | ![Unimart](tools/blender/city/renders/9_unimart.png) Unimart Metro |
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
| walk, drive, fly | the buttons at the top |
| move | W A S D, or the left thumb on a phone. When you fly, W goes where you look |
| look around | drag, or the right thumb |
| faster | Shift |
| get in or out of a car, go inside a building, use the lift | E, or the green button. When you fly: Enter |
| change the view (your eyes, from behind, driver's seat, from above) | V |
| other vehicle, horn | C, H |
| up and down (fly) | E and Q, or the buttons |
| time of day: morning, noon, afternoon, evening, night, or automatic | T, or the button with the sun |
| music on or off | M |
| go to a place | click it on the map, or **Places** |
| move the map | drag it to any place, or choose a place in **Settings** |

What is alive in it: about 1,000 vehicles that drive by themselves on the left side, keep their distance and stop for you, about 6,800 people on the footpaths, students in the classrooms, people in the mosque, soft music, and a day that turns into evening and night: street lamps, windows and head lamps go on. How it works: [`docs/website.md`](docs/website.md).

If the city is slow: **Settings > Graphics > Low**.

One house shines in gold: the home of the maker. Which house it is stands in one line of [`web/js/home.js`](web/js/home.js); `show: false` takes it away.

## The Blender file

1. Install **Blender 5.3** (the files were saved with this version).
2. Open [`tools/blender/city/resq_city.blend`](tools/blender/city/resq_city.blend) (99 MB). The pictures are packed inside, so this one file is enough.
3. **View > Navigation > Walk Navigation**, then W A S D and the mouse.

If Blender is slow, switch off the eye of `VEGETATION`, then of `BUILDING_DETAIL_NEAR`. How to see the rooms inside: [`docs/blender-city-stage4.md`](docs/blender-city-stage4.md).

## What is inside

| Part | Number |
|---|---|
| Area | 3613 x 955 m |
| Buildings | 4904 (4902 from OpenStreetMap, the fire station and Unimart by eye from pictures) |
| Trees | about 10,000 |
| Vehicles in the Blender file | 1657 of 11 kinds |
| Special buildings | UIU, United Medical College Hospital, Masjid Al Mustafa, Vatara Police Station, Baridhara Fire Station, Madani Hospital, Unimart |
| With rooms inside | UIU, Vatara Police Station, Baridhara Fire Station, Madani Hospital, Unimart; on the website also Masjid Al Mustafa |

## Folders

| Folder | What |
|---|---|
| `web/` | the website: page, 3D files, pictures |
| `tools/blender/city/` | the city: `resq_city.blend`, the Python scripts that build it, map data, textures, rendered pictures |
| `tools/blender/` | scripts for the vehicles, the leaves and the UIU models |
| `tools/music/` | the script that makes the music of the website |
| `docs/` | how every stage was made and checked |

After a change in the city, make the files of the website again:

```
pip install bpy numpy opencv-python-headless pillow shapely
npm install gltfpack
python tools/blender/city/export_web.py node_modules/gltfpack/cli.js
```

Then raise the number in `NEW` in `web/js/scene.js`, so that browsers load the new files.

## What is real and what is not

- Roads, building outlines and places come from OpenStreetMap.
- The look of ordinary houses, their colours, shops and signs are invented. Most building heights and street widths are estimates.
- UIU, its main gate, Unimart, the police station and Madani Hospital follow photos. Sizes of the gate, the fence and Unimart are estimates. The fire station is invented.
- All rooms inside the buildings are invented. We do not have real floor plans. The hall of Masjid Al Mustafa follows photos (blue carpet, open circle under the dome, mihrab), but every size, the stairs and the lift are guesses.
- Cars and people are invented too. No real person is shown.

## Credits and licences

- Map: © OpenStreetMap contributors, [ODbL](https://opendatacommons.org/licenses/odbl/).
- UIU, United Medical College Hospital and Masjid Al Mustafa: [UIU 3D Packs](https://github.com/mdanikhasan-me/UIU-3D-Packs) by MD Anik Hasan, [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/), changed by us. **So this city may not be used commercially.**
- People: made from the CC0 body of MakeHuman. Music: our own.
- Fonts: Hind Siliguri, and Noto Kufi Arabic for the writing in the mosque, SIL Open Font License. 3D in the browser: three.js, MIT.

The full list is in [`CREDITS.md`](CREDITS.md).
