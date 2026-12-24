# Stations, clinics and the look of the city

> New: the outsides of the police station, the fire station and Madani Hospital, and all houses and streets, now come from the Blender city: [blender-city-in-game.md](blender-city-in-game.md). `make_stations.py` builds only Ma O Shishu Clinic and Farazy Hospital. The insides below did not change.

## What is new
| Part | Before | Now |
|---|---|---|
| Police station | a plain box, suspect handed over on the street | own building, rooms inside, the suspect goes into the lockup |
| Fire station, 3 small hospitals | plain boxes | own buildings, rooms inside |
| Big hospital (UMCH) | one simple room | reception, emergency, doctor, pharmacy, wards, ICU, operation room |
| Ordinary houses | small drawn windows | 6 fronts and 4 shops rendered in Blender |
| Trees, ground, sky | balls, flat colours | leaves with shadows, road and paving pictures, sky with clouds |
| Place names | seen through houses | only what you can see, at most 6 |

The rooms are invented. We do not have the real plans of these buildings, and the inside of UIU is invented too.

## How it works
- `tools/blender/make_city.py` renders the fronts. The alpha channel says where the wall is painted, so one picture serves many house colours (`world/buildings.js`, `core/cutaway.js`).
- `tools/blender/make_stations.py` makes the outsides and writes the list `own` into `map.json`. Run it again after `place_models.py`, because the numbers of the buildings can change.
- `tools/blender/make_places_inside.py` makes the rooms. The light is calculated in Blender and stored in the file, so it costs little in the game. `data/places_inside.json` has the walls, furniture and things to do.
- `interiors/uiu-inside.js` walks through all of these buildings; `interiors/stations.js` has what you can do there.

## Who decides
- **Lockup:** `PoliceRules` accepts the hand-over only inside the station (12.5 m from its middle, on foot). The street in front is refused. Test: `RoleRulesTest`.
- **Treatment:** `CareRules` heals only at a hospital, on foot, and not twice in 20 s. Test: `RoleRulesTest.onlyAHospitalTreatsAHurtPlayer`.

## Bug found on the way
After a reload the new page sent its start position before the server had given the old place back, so the player sometimes stood at the start. Now the page waits for the answer (`NET.wait` in `net/net.js`), and the server always answers a key. Test: `SeatAndLobbyTest.aBrowserWithAnOldKeyIsAlwaysAnswered`.
