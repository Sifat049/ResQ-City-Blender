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

## Second update on the same day

- **Masjid Al Mustafa is open.** Entrance hall with shoe shelves, the large hall with a blue carpet, the mihrab, three galleries round the open circle under the dome, two stairs, a lift, places for ablution and a reading room. The music goes away softly inside.
- **Time of day.** Auto (a whole day in about six minutes), the clock of Dhaka, morning, noon, afternoon, evening, night, or any hour with the slider. Sun, moon, stars, sky, haze and shadows change. In the dark, street lamps, windows, shop signs and head lamps give light.
- **The map is at the top** and can be dragged to any place. Settings has six fixed places, three sizes and "Hide the map". The page remembers it.
- **Settings**: hour, map, music and its loudness, graphics, the keys on the screen.
- **One house shines in gold**, the home of the maker (`home.js`). To choose another house, open the website with `?home=set` at the end of the address, fly to the house and click on it: the page shows the two numbers for `home.js`.

## How it works

| File in `web/js/` | What it does |
|---|---|
| `solid.js` | everything that stops you, as short lines and circles in squares of 20 m |
| `traffic.js` | all vehicles: drawing, streets as lanes, junctions, overtaking |
| `drive.js` | your vehicle: gas, brake, steering, crashes |
| `people.js` | all people. The graphics card bends their knees and elbows, so hundreds of them are cheap |
| `inside.js` | rooms, furniture, stairs, lifts. A floor is loaded when you come near |
| `day.js` | the hour: sun, moon, colours, street lamps. Their light is one small picture from above, so hundreds of lamps cost almost nothing |
| `settings.js` | the settings, and where the map and everything beside it stand |
| `home.js` | the house that shines |
| `walk.js` | walking, flying, and where the camera stands |
| `sound.js` | music, engine, horn |
| `main.js` | buttons, map, and the order of things in every picture |

The files come from `tools/blender/city/export_web.py`. It calls `export_live.py` for lanes, walking rings and rooms. The gate and the field are in `campus_generator.py`, the inside of the mosque is in `masjid_interior.py`. The model of the mosque is closed; `materials.js` leaves out what stands in the middle of the hall, but only when the rooms are loaded.

## Checks

Done in Chrome without a graphics card, on 25 December 2026:

- All stairs of all buildings, up to the top and down again; all main doors; the lifts on every floor.
- 16 tries to walk through a parked car: none worked. 12 random drives of 30 seconds: the car was never inside a house.
- The mosque on foot: up the steps, through the door, to the mihrab and out again, both stairs up to gallery 3 and down, the lift on all floors. Closed walls hold from inside and outside, and nobody falls through the open circle.
- A whole automatic day, every button of the settings, and the map in all places and sizes: nothing lies on top of something else (1280 x 720).
- 25 minutes of traffic: it keeps moving. A car that is stuck for 40 seconds far away from you is taken out and comes back somewhere else.
- Page on 1280 x 720, 1440 x 900 and on a phone screen of 390 x 844 and 844 x 390.

Not tested: how fast it is on real computers and phones, Safari, and how the music sounds on phones.

## What is a guess

- All rooms, stairs, lifts and furniture. We have no real floor plans.
- Sizes of the UIU gate, fence and guard room, the name board at the gate, the small gate, and the size of Unimart (28 x 26 m, so that it fits between the two lanes on OpenStreetMap; on the satellite picture it looks a little longer).
- Where cars drive and people walk, and how many. This is not a traffic count.
- UMCH and ordinary houses are closed. Their models have no inside.
- The mosque: sizes, stairs, lift, ablution places, reading room and the lamps are guesses. Carpet, open circle, glass walls and mihrab follow photos. The rooms are only on the website, not in `resq_city.blend`.
- Lamps on every second electric pole in the lanes, and which windows have light.
- The place of the home that shines. The address is not on OpenStreetMap or Google Maps, so the house was chosen by eye in the right area.
- At some busy junctions two cars can touch for a moment.
