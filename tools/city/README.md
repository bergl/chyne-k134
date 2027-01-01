# The village in 3D: data pipeline

Offline steps that make the files the app loads for everything beyond the garden:

| file | what | from |
|---|---|---|
| `gis/terrain.json` | ground heights, 6 nested 105 × 105 grids, ±130 m … ±4160 m round the plot | ČÚZK DMR 5G (2 m, 8 m), corrected by DMP OK where it sees bare ground |
| `gis/city.json` | 2,275 buildings within 2.4 km: outline, roof mesh, roof colour | OpenStreetMap outlines (from RÚIAN), DMP OK 0.5 m surface, ČÚZK orthophoto |
| `gis/trees.json` | 22,437 trees within 2 km: position, height, crown radius, colour, conifer flag | DMP OK − ground (canopy height), orthophoto |
| `gis/r/landuse_in.png`, `landuse_out.png` | land-use maps for the terrain (±1 km at 1 m, ±4 km at 4 m) | OpenStreetMap |
| `gis/r/ortho_y.jpg`, `ortho_z.jpg` | the orthophoto for ±2 km and ±4 km | ČÚZK orthophoto WMS |
| `gis/extras.json` | 53 ponds and pools, 39 power-line runs (501 towers and poles) within ±4 km | OpenStreetMap |
| `gis/streets.json` | every road, path, track and railway with class, surface, width, kerbs, sidewalks and markings; zebra crossings; car parks | OpenStreetMap |
| `gis/fences.json` | fences, walls and hedges round the gardens, with their kind and height | ČÚZK cadastral parcels, DMP OK, orthophoto |
| `gis/cars.json` | 1,705 parked cars (position, heading, size, colour) | orthophoto 0.5 m, cadastral parking bays, OpenStreetMap |
| `gis/solar.json` | 309 photovoltaic fields on the roofs (7,450 m²) | orthophoto, DMP OK |
| `gis/shrubs.json` | 8,707 garden shrubs 0.7–2.8 m | DMP OK − ground, orthophoto |
| `gis/lamps.json` | 1,566 street lights (217 from the village passport, the rest placed along the built-up streets) | village passport, `streets.json` |
| `gis/r/ground_aux.png` | ±1 km at 2 m: contact shade at the foot of walls (R), farmland (G), garden lawns (B) | OpenStreetMap, orthophoto |
| `gis/horizon.json` | the skyline 4.2–32 km round, 1024 directions, seen from 10, 90 and 450 m | ČÚZK DMR 5G 100 m, orthophoto 50 m |
| `gis/leisure.json` | 44 sports pitches (sport, surface, rectangle), 28 playgrounds with equipment spots, tennis fences | OpenStreetMap |

Data © OpenStreetMap contributors (ODbL 1.0); ČÚZK (geoportal.cuzk.cz), CC BY 4.0. Google Maps / Google 3D tiles were not used:
their terms do not allow extracting buildings or heights, and they need an API key.

## Steps

Run everything from an empty work folder (it fills with `raw/` downloads and `.npy` arrays, several hundred MB);
the scripts write their results into this repository's `gis/`. Python 3 with numpy, scipy, pyproj, shapely, tifffile, Pillow, triangle.

```sh
W=tools/city                                  # path to this folder
bash $W/fetch_osm.sh                          # OSM API, 14 × 9 boxes of 0.005° (≈ 5 × 5 km): raw/osm/*.osm
python3 $W/parse_osm.py                       # -> osm.json (nodes, ways, areas in the plan frame)
python3 $W/prep.py lists                      # tile lists for the height models
python3 $W/fetch_tiles.py dmr5g 2 250 raw/dmr tiles_dmr.txt 6      # ČÚZK ImageServer services dmr5g, dmp
python3 $W/fetch_tiles.py dmp .5 500 raw/dmp tiles_dmp.txt 6
python3 $W/fetch_tiles.py dmr5g 8 175 raw/dmr8 tiles_dmr8.txt 6
python3 $W/fetch_ortho.py                     # orthophoto 0.5 m, ±2 km: raw/ortho05/
python3 $W/prep.py mosaics                    # -> dmr.npy, ortho05.npy
python3 $W/ground.py                          # today's ground (DMR + DMP correction) -> ground2.npy, dmp.npy
python3 $W/terrain.py                         # -> gis/terrain.bin
python3 $W/buildings.py                       # OSM outlines + heights -> bld.json
python3 $W/roofs.py                           # roof meshes from the surface model -> roofs.json
python3 $W/export_city.py                     # -> gis/city.bin
python3 $W/trees.py                           # -> gis/trees.bin
python3 $W/landuse.py                         # -> gis/r/landuse_in.png, landuse_out.png
python3 $W/prep.py wide                       # -> gis/r/ortho_y.jpg, ortho_z.jpg
python3 $W/extras.py                          # -> gis/extras.json (water areas, power lines)
python3 $W/pack.py                            # gis/{terrain,city,trees}.bin -> .json the page loads (gzip + base64)
# the village's details (2027 passes)
python3 $W/streets.py                         # -> gis/streets.json
python3 $W/fetch_parcels.py                   # cadastral parcels round the village: raw/cp/*.xml
python3 $W/fences.py                          # -> gis/fences.json
python3 $W/cars.py                            # -> gis/cars.json (needs gis/streets.json)
python3 $W/solar.py                           # -> gis/solar.json
python3 $W/shrubs.py                          # -> gis/shrubs.json
python3 $W/lamps.py                           # -> gis/lamps.json (needs gis/streets.json and gis/vec.json)
python3 $W/groundaux.py                       # -> gis/r/ground_aux.png
python3 $W/horizon.py lists                   # -> tiles_wide.txt: 4 × 4 tiles of 16 km round C5
python3 $W/fetch_tiles.py dmr5g 100 160 raw/wide tiles_wide.txt 4
curl -o raw/wide/ortho_wide.jpg "<ČÚZK orthophoto WMS GetMap, BBOX C5 ± 32 km, 1280 × 1280>"
python3 $W/horizon.py                         # -> gis/horizon.json
python3 $W/leisure.py                         # -> gis/leisure.json
```

`prep.py lists` prints the exact tile sizes; the ČÚZK ImageServer answers small tiles (250–500 px) in seconds and large ones in minutes.
Coordinates: S-JTSK (EPSG:5514) ↔ plan frame by the affine in `terrain.py` (`AF`); the map squares' centre C5 = E −756647.335, N −1044345.051.

## How each step works

- **Ground** (`ground.py`): DMR 5G is the 2009–13 lidar ground; the estate was graded later. Where the 2 m 25th percentile of DMP OK
  is within 1.5 m of DMR, off buildings and smooth, the difference is taken, spread by normalized Gaussian fill and added.
- **Terrain** (`terrain.py`): each level is low-passed to its spacing; edge vertices at odd indices are the mean of their neighbours
  (no cracks against the coarser level); within ~50 m of the plot the ground blends to the garden's level (−0.215 m).
- **Roofs** (`roofs.py`): DMP inside the outline, trees removed by orthophoto greenness, median-filtered; the blurred edge band is
  replaced by local plane fits; a greedy insertion TIN (boundary every 0.5 m plus interior candidates) until the error is under 0.28 m,
  triangulated with holes. No surface data (beyond 2 km) or a failed fit: flat at 3 m per storey, or a 35° gable for small houses.
- **Trees** (`trees.py`): canopy = DMP − ground, buildings, power lines and pylons masked, green or shaded in the orthophoto;
  tops = local maxima with a window of 3.5/5.5/8.5 m by height; radius from 16 rays (stop below half the top height or on rising
  toward a neighbour); smaller tops inside a bigger crown dropped; colour = median orthophoto inside 0.6 r; conifers = OSM
  needle-leaved forest or dark, bluish, narrow crowns.
- **Land use** (`landuse.py`): OSM areas by priority, built-up gardens where buildings stand close together, roads by class width.
- **Streets** (`streets.py`): OSM ways by class, with surface, width, kerbs and sidewalks in the built-up area, centre and edge
  lines; the page drapes the ribbons on the terrain and builds kerbs, markings and crossings itself.
- **Fences** (`fences.py`): yards are parcels with a house; a fence runs where a yard meets another yard, a road or open land,
  never along a wall. Green and 0.9–3.5 m high in the surface model is a hedge, otherwise solid; nothing seen is a see-through fence.
- **Cars** (`cars.py`): parking-bay parcels get a car where the paved inside is textured (not plain paving); elsewhere, compact
  blobs of car size along the streets, in rows aligned with the road. Nothing on sports pitches or playgrounds.
- **Solar** (`solar.py`): patches clearly darker than the rest of their roof, neutral to bluish, on a plane of the surface model,
  fairly rectangular and not a strip along the outline; stored as rectangles lifted onto the roof mesh.
- **Shrubs** (`shrubs.py`): local tops of vegetation 0.7–2.8 m high, green, away from buildings, bigger crowns and hedge lines.
- **Lamps** (`lamps.py`): the passport's lamps, then one every 30–36 m along the built-up streets, on one side, past the kerb.
- **Ground helper** (`groundaux.py`): blurred building footprints for contact shade; OSM farmland and open, not green, not paved
  land for fields; green inside the built-up area for lawns. The page puts the season on fields and lawns and grows grass near the camera.
- **Skyline** (`horizon.py`): for each direction the ridge that rises highest over the view from 10, 90 and 450 m (DMR 5G + 20 m
  where the photo shows forest, earth curvature with refraction), its angle smoothed across directions; the sky shader draws it.
- **Pitches and playgrounds** (`leisure.py`): the smallest rectangle round each pitch, its sport and surface; tennis club areas
  split into courts; multi-use areas round other pitches dropped; playground spots 5.5 m apart inside the area.

## Binary formats (little endian)

The steps write `.bin` files (not kept in git); `pack.py` wraps each as `{"gz": base64(gzip(bytes))}` in a `.json` of the same
name, because a claude.ai artifact serves `.bin` files as downloads that public-link visitors do not get. The page unpacks them
with `DecompressionStream('gzip')`.

- `terrain.bin`: 6 × 105 × 105 uint16, cm above 300 m; level k spans ±130·2^k m at 2.5·2^k m, row 0 = north, column 0 = west.
- `city.bin`: `CYB1`, u32 nBuildings, nVerts, nTris, ringBytes; per building 12 B (u8 type, u8 r,g,b roof, u16 nOuter, nInner,
  nInterior, nTri); per building u8 nInnerRings + u16 sizes; then int16 X (plan x, dm), Y (plan y, dm), Z (cm above the building's
  ground) for all vertices, u16 triangle indices (per building).
- `trees.bin`: `TRB1`, u32 n; int16 X, Y (plan, dm); u8 height (0.2 m); u8 crown radius (0.05 m); u8 RGB; u8 conifer; sorted by 100 m cells.
