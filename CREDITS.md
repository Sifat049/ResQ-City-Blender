# Credits and licences

Made by **Sifat**, Team Krypton, United International University (AOOP project).

| What | Where it is used | Source and licence |
|---|---|---|
| 3D vehicles: fire truck, ambulance, police car, sedan, hatchback, microbus, SUV, bus, CNG, battery auto, rickshaw | `src/main/resources/static/models/vehicles.glb` | Our own work. Made with Blender by our script `tools/blender/make_vehicles.py`; no downloaded model is used. |
| 3D buildings: UIU Main Building, United Medical College Hospital, Masjid Al Mustafa | `static/models/uiu*.glb`, `umch*.glb`, `masjid*.glb` | UIU 3D Packs by MD Anik Hasan ([mdanikhasan.com](https://mdanikhasan.com)), [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/), converted and optimised for the web. [Original files](https://github.com/mdanikhasan-me/UIU-3D-Packs). **Not for commercial use.** |
| Inside of UIU: rooms, furniture, light | `static/models/uiu_in_*.glb` | Rooms and furniture are our own work (`tools/blender/make_uiu_inside.py`). The pictures for brick, stone, steel and the notice boards come from UIU 3D Packs by MD Anik Hasan, CC BY-NC 4.0, with changed colours and size. **Not for commercial use.** |
| Police station, fire station, hospitals: outside | `static/models/city/lm_*.glb`, `out_*.glb` | Our own work (`tools/blender/city/landmark_details.py`, `tools/blender/make_stations.py`). Only the names are real, the look is invented. Bangla letters on the signs: Noto Sans Bengali, SIL Open Font License. |
| Police station, fire station, clinics, big hospital: inside | `static/models/in_*.glb` | Rooms and furniture are our own work (`tools/blender/make_places_inside.py`). The stone and steel pictures come from UIU 3D Packs by MD Anik Hasan, CC BY-NC 4.0. |
| The city: ground, streets, houses, trees, poles, lamps, signs | `static/models/city/*.glb`, `static/img/city_*.webp`, `static/data/city_props.json` | Our own work, made with Blender by the scripts in `tools/blender/city/`. Places come from OpenStreetMap (© contributors, ODbL). Shop names are invented. Bangla letters: Hind Siliguri, SIL Open Font License. |
| Leaves and the pictures of the plain far houses | other `static/img/*.webp` | Our own work, rendered with Blender (`tools/blender/make_city.py`). |
| People | `static/models/people.glb` | Our own work, made by `tools/blender/make_people.py`. |
| Sounds: engine, horn, siren, tyres, alarm | `js/audio/` | Our own work. Made by the Web Audio API while the game runs; no sound files. |
| Map: roads, buildings, places, hydrants | `static/data/map.json` | © OpenStreetMap contributors, Open Database License (ODbL). Heights, staff and incidents are simulated. |
| three.js r128 (`three.min.js`, `BufferGeometryUtils.js`, `GLTFLoader.js`) | `static/lib/` | © three.js authors, MIT License |
| meshoptimizer decoder (`meshopt_decoder.js`) | `static/lib/` | © Arseny Kapoulkine, MIT License. The models were compressed with his `gltfpack` (MIT). |
| Spring Boot | server | Apache License 2.0 |
| H2 Database | server, `data/` folder | MPL 2.0 or EPL 1.0 |
| PostgreSQL JDBC driver (optional) | server | BSD 2-Clause |
| JUnit 5 | tests only | EPL 2.0 |

Blender itself (GPL) is only a tool here: files made with Blender belong to who made them.

What we changed in the UIU 3D Packs models: triangles that nobody can see are removed, plain colours are joined into one picture, pictures are smaller, a simple far version is added, and the files are compressed (`tools/blender/export_models.py`).
