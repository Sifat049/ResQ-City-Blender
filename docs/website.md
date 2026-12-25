# The living city on the website

Date: 25 December 2026. The website is the folder `web/`. This page says what was wrong, what is new, how it works and what is a guess.

## What was wrong and is fixed

| Was wrong | Now | How we know |
|---|---|---|
| UIU was turned by 90 degrees | The front with the stairs and the canopy looks south, the two open courts with the big sign look north to the playing field | aerial picture on united.com.bd, campus photo on uiu.ac.bd, satellite picture, outline on OpenStreetMap |
| UIU had no gate | Main gate on the south side, on UIU Entrance Road: concrete pillars, green iron leaves, guard room, fence. A small gate to UIU Road | Google Street View for the main gate. The small gate and all sizes are guesses |
| Unimart was the wrong hall | The hall with the curved green roof, about 40 m farther north, between two lanes west of UIU Road | pin and photos on Google Maps. OpenStreetMap has the name on another shed |
| You could walk through cars and trees | Cars, trees, poles, lamps, walls, fences and water stop you, and your car too | |

## What is new

- **Drive** any vehicle: car, SUV, microbus, CNG, rickshaw, bus, ambulance, police car, fire engine. Three views.
- **Traffic** drives on the left on 26.6 km of streets, waits at junctions, overtakes slow rickshaws and stops for you.
- **People** walk on the footpaths and play on the field of UIU. They step aside for you and for your car. Nobody can be hurt.
- **Go inside** UIU (13 floors), Madani Hospital (6), the police station (3), the fire station (3) and Unimart. Stairs work, lifts work.
- **Views**: through your eyes, from behind, from the driver's seat, from above.
- **Fly** has buttons for forward, back, up and down.
- **Soft music**, the engine and a horn. One button switches all of it off.

## How it works

| File in `web/js/` | What it does |
|---|---|
| `solid.js` | everything that stops you, as short lines and circles in squares of 20 m |
| `traffic.js` | all vehicles: drawing, streets as lanes, junctions, overtaking |
| `drive.js` | your vehicle: gas, brake, steering, crashes |
| `people.js` | all people. The graphics card bends their knees and elbows, so hundreds of them are cheap |
| `inside.js` | rooms, furniture, stairs, lifts. A floor is loaded when you come near |
| `walk.js` | walking, flying, and where the camera stands |
| `sound.js` | music, engine, horn |
| `main.js` | buttons, map, and the order of things in every picture |

The files come from `tools/blender/city/export_web.py`. It calls `export_live.py` for lanes, walking rings and rooms. The gate and the field are in `campus_generator.py`.

## Checks

Done in Chrome without a graphics card, on 25 December 2026:

- All stairs of all buildings, up to the top and down again; all main doors; the lifts on every floor.
- 16 tries to walk through a parked car: none worked. 12 random drives of 30 seconds: the car was never inside a house.
- 25 minutes of traffic: it keeps moving. A car that is stuck for 40 seconds far away from you is taken out and comes back somewhere else.
- Page on 1280 x 720, 1440 x 900 and on a phone screen of 390 x 844 and 844 x 390.

Not tested: how fast it is on real computers and phones, Safari, and how the music sounds on phones.

## What is a guess

- All rooms, stairs, lifts and furniture. We have no real floor plans.
- Sizes of the UIU gate, fence and guard room, the name board at the gate, the small gate, and the size of Unimart (28 x 26 m, so that it fits between the two lanes on OpenStreetMap; on the satellite picture it looks a little longer).
- Where cars drive and people walk, and how many. This is not a traffic count.
- UMCH, the masjid and ordinary houses are closed. Their models have no inside.
- At some busy junctions two cars can touch for a moment.
