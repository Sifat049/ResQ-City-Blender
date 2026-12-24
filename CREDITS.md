# Credits and licences

Made by **Sifat**, Team Krypton, United International University (AOOP project).

| What | Where it is | Source and licence |
|---|---|---|
| The city: ground, streets, houses, trees, poles, lamps, signs | `tools/blender/city/`, `web/models/city/`, `web/img/` | Our own work, made with Blender by the scripts in `tools/blender/city/`. Shop names are invented. |
| Map: roads, building outlines, places | `tools/blender/city/data/`, `web/data/city.json` | © OpenStreetMap contributors, [Open Database License (ODbL)](https://opendatacommons.org/licenses/odbl/). Most heights and widths are estimates. |
| UIU Main Building, United Medical College Hospital, Masjid Al Mustafa | `resq_city.blend`, `assets/models/landmarks.blend`, `web/models/uiu*.glb`, `umch*.glb`, `masjid*.glb` | [UIU 3D Packs](https://github.com/mdanikhasan-me/UIU-3D-Packs) by MD Anik Hasan ([mdanikhasan.com](https://mdanikhasan.com)), [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/). **Not for commercial use.** |
| Police station, fire station, Madani Hospital, Unimart | `web/models/city/lm_*.glb` | Our own work (`landmark_details.py`). Only the names are real; the fire station and the front of Unimart are invented. |
| Vehicles | `web/models/vehicles.glb` | Our own work (`tools/blender/make_vehicles.py`); no downloaded model is used. |
| Font Hind Siliguri | `tools/blender/city/assets/fonts/`, `web/fonts/` | SIL Open Font License |
| three.js, meshoptimizer decoder | `web/lib/three.bundle.js` | © three.js authors, MIT License; © Arseny Kapoulkine, MIT License. The models were compressed with his `gltfpack` (MIT). |

What we changed in the UIU 3D Packs models: triangles that nobody can see are removed, plain colours are joined into one picture, pictures are smaller, a simple far version is added, and the files are compressed (`tools/blender/export_models.py`). In `resq_city.blend`, openings for stairs and lifts are cut into the floors of UIU.
