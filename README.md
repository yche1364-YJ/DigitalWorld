# The Golden Field: Crop Circles as Earth's Record

*An 80-second OpenUSD short made in NVIDIA Omniverse USD Composer*

![Irrigation arms turn Arizona's crop circles into records as the saucer and golden record arrive](images/03_records.jpg)

> 🎬 **Watch the film and see the full project page:** [The Golden Field on Notion](https://europecowhome.notion.site/THE-GOLDEN-FIELD-Crop-Circles-as-Earth-s-Record-4281165135da80549ce3d3282326ac52)
>
> DSC 553/494 Designing Digital Worlds · Arizona State University · Built with NVIDIA Omniverse and two tools we made: the [Music → Color Audio-Visual tool](https://yche1364-YJ.github.io/music-to-color/) and the [Omniverse MCP Bridge](https://github.com/yche1364-YJ/omniverse-mcp-bridge)

---

## Inspiration

We set out to make a world about Arizona. When we found these circular fields near Dos Cabezas Peaks, we remembered seeing rows of circles like them from a plane window, without knowing what they were. They are center-pivot irrigation fields, and from above they look like records. While talking it through, we realized NASA had already sent records into space: the 1977 Voyager Golden Record, and data sonifications that turn telescope observations into sound. So we joined the two: a NASA pulsar sonification became our dataset, and it lights up the circles on the ground.

## The Story

### 1. Arizona farmland
Seen from space, the farmland of Arizona is covered in perfect circles. These are **center-pivot irrigation fields**: a long watering arm sweeps around a central point and leaves a round green field behind it. From orbit, they look like rows of records laid out on the desert.

![A tractor crossing the Arizona farmland](images/01_tractor.jpg)

### 2. Fields become records
We took that resemblance literally. In our scene, a tractor crosses the farmland at dusk and a flying saucer arrives. The irrigation arms start to sweep, and everywhere the water touches, the ground slowly turns into a **vinyl record** with grooves, a label and a soft shine.

![The saucer arrives over the field](images/02_saucer.jpg)

### 3. Earth's record, answered
In 1977, NASA sent the **Voyager Golden Record** into space: a message from Earth, in sound and pictures. Our story imagines that, 49 years later, someone finally answers.

A small alien jumps onto the field and reports back:

| Alien (gibberish) | Subtitle |
|---|---|
| 🛸 | *Our scientists spent 49 years decoding your record.* |
| 🛸 | *It said "hello" in 55 languages.* |
| 🛸 | *Your crop circle just said "moo."* |
| 🛸 | *Let us show you.* |

![The alien on the irrigation arm at night](images/04_alien.jpg)

A **golden record** falls from the saucer and lands in the field. Night falls, the alien dances, and the crop circles light up to the music, pulsing with every beat. The camera pulls back until the whole field looks like one glowing record: Earth's reply, played back.

![The final shot: 79 crop circles glowing to the music at night](images/05_zoomout.jpg)

---

## World Rules

| | |
|---|---|
| **Real principle: center-pivot irrigation** | A sprinkler arm turns 360° around a central well, pumping groundwater and leaving perfect circles on the desert floor. |
| **Invented rule: the pivot arm becomes a tonearm** | Crop rows act as grooves, and every rotation "plays" the field. The harvest vehicle writes new messages into the crops. Aliens reply by reshaping the circles. |

**Farming = Recording · Harvesting = Playback**

## Reality + Imagination: Baudrillard's *Simulacra and Simulation*

> "The map precedes the territory."

The fields only look like records in satellite images: the map. We designed from that image, then made the land behave like it. The Golden Record is already a simulation of Earth, a curated copy for a listener who may not exist. In our world, the copy replaces the original: the land becomes the record.

**The design decision.** We did not model the fields from the ground. We took a top-down capture, detected 79 circles in it, textured a disc with each field's own aerial image, and raycast every disc back onto its exact place on the terrain. The image covers the land, then starts to glow, float and pulse to the music: the audience sees the map, no longer the territory.

**How it changed our concept.** We stopped asking what the land does, and asked what its image says. Not representing Arizona, but designing a new reality with its own rules.

---

## Team

| Member | Role |
|---|---|
| **Jessie Stegeman** (J) | Assets: 3D models (generated with Meshy), materials, alien dialogue concept |
| **Kuan-Ting Lin** (K) | Environment: Arizona terrain, geospatial scene, landscape |
| **Ying-Ju Chen** (Y) | Animation, integration and video: story animation, physics, lighting, cameras, music-driven visuals, final edit |

---

## Tools We Built

We built two tools during this project and released both as open source.

### 🎵 Music → Color (Audio-Visual tool)
A web tool that turns a song into animated color. It analyzes loudness, beats and frequency bands, previews the result in the browser, and exports a Python/USD file that recreates the same animation in Omniverse. We used it to drive the glowing crop circles in the final scene.

- **Live site:** https://yche1364-YJ.github.io/music-to-color/
- **Code:** https://github.com/yche1364-YJ/music-to-color

### 🎤 Pitch presentation
- **Concept pitch (Reality + Imagination, Baudrillard's *Simulacra and Simulation*):** https://canva.link/8bswqzod38si32c

### 🔌 Omniverse MCP Bridge
An MCP server that lets an AI assistant read and edit a live Omniverse USD Composer scene: run Python, inspect prims, take viewport screenshots and control the timeline. We used it to build and iterate on the scene layer by layer.

- **Code:** https://github.com/yche1364-YJ/omniverse-mcp-bridge

---

## Dataset 1 · Audio: Sound → Data → Image

NASA's Chandra X-ray Center turned telescope observations of the **Vela pulsar** into a 37-second sound (data sonification). We analyzed that sound frame by frame (60 fps) into three kinds of numbers:

- **Pitch:** 10 frequency bands, low → high
- **Loudness:** how loud each frame is
- **Beats:** 85 low-frequency hits

| The sound… | …changes the image |
|---|---|
| One band gets stronger | Its discs shift color, earth tone → warm white |
| Louder | Discs glow brighter and become more solid |
| A beat hits | Discs pulse bigger for a moment |
| Stronger bass | Discs float higher |
| Loud + beat | The saucer light brightens and flashes |
| More treble / more bass | The saucer light turns cyan / pink |

79 discs each play one band, so the whole landscape "performs" the music.

## Dataset 2 · Geospatial: Placing the music on real farmland

1. **Real terrain:** Google Photorealistic 3D Tiles via Cesium for Omniverse, over center-pivot fields in Arizona.
2. **Find the fields:** a top-down capture of the area, then detection of the circular farm fields.
3. **Raycast:** each circle is projected onto the 3D terrain to get its true position, size and height.
4. **Result:** 79 discs sit on real fields, each textured with its own aerial image.

The tractor's route and every object's height use the same raycasts, so everything rests on the real ground.

## Dataset Integration & Simulation

![Simulation diagram: Dataset → Rule → Behavior](images/simulation_diagram.png)

- **Offline analysis → USD keyframes:** the audio data is baked into per-frame animation, so every rendered frame is accurate and repeatable.
- **Real-world placement:** every element sits at its true geographic position and height on the Google terrain.
- **Physics simulation (NVIDIA PhysX):** motion is computed by physics, not hand-animated.
- **One shared timeline:** data-driven visuals and physics stay in sync with the music, which starts at 0:50.

The Omniverse version continues the idea of our earlier **[Music → Color Audio-Visual tool](https://yche1364-YJ.github.io/music-to-color/)** (music data driving many moving discs). The web tool analyzes audio live; a film needs fixed, repeatable frames, so here we analyze the audio once and bake the result into keyframes.

## Physics (NVIDIA PhysX)

- **Irrigation arms:** rigid bodies on revolute joints, motor-driven toward target angles; mass and inertia add natural lag and overshoot.
- **Vinyl records:** rigid bodies spun up by velocity-driven joint motors.
- **Golden record:** released from the saucer at 0:46, falls under gravity, bounces on the ground (restitution 0.35), then starts to spin.
- **World:** exaggerated gravity (3×) and continuous collision detection (CCD).
- The record reveal follows the arms' simulated motion.
- The simulation is baked into keyframes, so playback and rendering are identical every time.

## Animation

- Tractor follows the real terrain height, with turning wheels.
- Saucer flies in, hovers and spins.
- Golden record grows and fades in.
- Alien jumps onto the arm, then dances in a loop.
- Records: transparent "ghosts" turn solid as the water passes.
- Water spray: falling-water texture under each arm.
- Lighting: day → sunset → starry night, plus a music-reactive saucer light.
- Cameras: 9 shots edited in the Omniverse Sequencer.

## Timeline (80 seconds)

| Time | Event |
|---|---|
| 0–8 s | Tractor drives away |
| 8–23 s | Saucer arrives |
| 22 s | Irrigation arms start watering |
| 24–28 s | Golden record appears |
| 31–37 s | Alien jumps onto the arm |
| 33–48 s | Records revealed by the water |
| 35–49 s | Alien speaks (subtitled) |
| 46–51 s | Golden record drops (physics) |
| 50 s | Music starts, night falls |
| 50–80 s | Data-driven discs; alien dances |
| 62–80 s | Zoom out over 79 music discs |

---

## Music and Sound

| Source | Used for |
|---|---|
| **NASA Chandra X-ray Center**, *Vela Pulsar Sonification* | The soundtrack and the data behind the music-driven visuals |
| **SoundQ Music** library: *Earth* by Daniel Greis (20th-century orchestral film score) | Orchestral score in the film |
| **ElevenLabs** (AI generation) | Sound effects (tractor, saucer, irrigation water, golden record, alien jump) and the alien's gibberish voice |

The soundtrack (`assets/Song/AZ_Records_music_80s.wav`) starts at 0:50, the moment the music-driven visuals begin.

---

## Project Files (OpenUSD)

```
DigitalWorld/
├── AZ_Records.usd              # Root stage, open this file
├── layers/                     # Story layers, stacked as sublayers
│   ├── story_records.usd       # Vinyl record reveal and materials
│   ├── story_animation.usd     # Tractor, saucer, alien animation
│   ├── story_physics.usd       # PhysX bodies and joints
│   ├── story_physics_bake.usd  # Baked physics result
│   ├── story_lighting.usd      # Sun, sky, moon, saucer glow, alien lights
│   ├── story_camera.usd        # Shot cameras and Sequencer
│   ├── story_tractor_wheels.usd
│   └── music_circles.usd       # Music-driven glowing crop circles
├── assets/                     # Models, textures, music
├── data/                       # Audio analysis and timing data (JSON)
└── scripts/                    # Python scripts that build each layer
```

### What's in this repository

All of our own work is here: the USD scene, every story layer, the Python scripts that build them, the data and the music. Only the large third-party 3D models are left out, because each one is bigger than GitHub's 100 MB file limit.

| Included ✅ | Size |
|---|---|
| `AZ_Records.usd`: root scene | 2 MB |
| `layers/`: 7 story layers (records, animation, physics, baked physics, lighting, cameras, music circles) and their textures | 45 MB |
| `scripts/`: all Python scripts used to build the scene, plus the MCP tool | < 1 MB |
| `data/`: audio analysis, field detection, terrain and timing data (JSON) | < 1 MB |
| `assets/Song/`: soundtrack and the Vela pulsar audio | 22 MB |

| Not included ❌ | Size | Why |
|---|---|---|
| Tractor, saucer, alien models (Meshy) and their textures | ~520 MB | Over GitHub's file limit |
| Classic record player and golden disc models | ~10 MB | Third-party models |
| `layers/story_tractor_wheels.usd` | 105 MB | Over GitHub's file limit |
| Night-sky HDR (Poly Haven) | 115 MB | Over GitHub's file limit; free to download from Poly Haven |

If you open `AZ_Records.usd` from this repository alone, the cameras, lighting, records, physics and music-driven circles all load, but the tractor, saucer and alien will be missing. To see the full scene as in the film, ask the team for the complete project package, or watch the film on the [project page](https://europecowhome.notion.site/THE-GOLDEN-FIELD-Crop-Circles-as-Earth-s-Record-4281165135da80549ce3d3282326ac52).

### How to open the scene correctly

**1. Get all the files**
- Get the complete project package from the team: `AZ_Records_Project_Part1.zip` and `AZ_Records_Project_Part2_Tractor.zip`.
- Unzip both into the **same** folder, so they merge into one `AZ_Records_Project` folder.
- Keep the folder structure exactly as it is. The scene finds its models, textures and music through relative paths (`./assets/...`, `./layers/...`), so moving or renaming files inside the folder breaks them.
- Use a short path without special characters, e.g. `C:\Projects\AZ_Records_Project`.

**2. Set up Omniverse**
- Install **NVIDIA Omniverse USD Composer**.
- In **Window → Extensions**, enable **Cesium for Omniverse**.
- Sign in to **Cesium ion** in the Cesium panel. The project's own access token was removed before sharing, so you need your own (free) account. Without it, the story still plays, but the Arizona landscape is empty.
- Stay online the first time you open the scene: the Google 3D Tiles and a few Omniverse materials (gold, metals) load from the internet.

**3. Open the scene**
- **File → Open** → `AZ_Records.usd`. This is the only file you need to open; it loads every layer in `layers/` automatically.
- Wait until the landscape and materials finish loading (shaders compile the first time; this can take a few minutes).

**4. Watch it the way we made it**
- Set the timeline to **0–80 s at 30 fps** if it isn't already.
- In the viewport's camera menu, choose **`/Story/Cameras/RenderCam`**. This camera follows all nine shots of the film. Moving around in the default Perspective camera does not change the film.
- Press **Play**, or scrub the timeline. Physics is already baked into keyframes, so every playback looks the same as the video.
- The soundtrack is `assets/Song/AZ_Records_music_80s.wav` (music starts at 0:50). Omniverse playback is silent by default; the finished video has the full mix.

**5. Render**
- **Rendering → Movie Capture**, camera `/Story/Cameras/RenderCam`, 30 fps, frames 0–2399, PNG sequence.

### Troubleshooting

| What you see | Why | Fix |
|---|---|---|
| The tractor is missing | Part 2 was not unzipped into the same folder | Unzip `..._Part2_Tractor.zip` into the same place as Part 1 |
| No landscape, only objects floating in space | Not signed in to Cesium ion, or offline | Sign in to Cesium ion and stay online |
| Gold record or metal parts look grey or pink | Online Omniverse materials not loaded yet | Stay online and wait, or reopen the file |
| The view doesn't match the video | You're looking through the Perspective camera | Switch the viewport camera to `/Story/Cameras/RenderCam` |
| Warnings about `C:/users/tyop9/...` files | Leftovers from the original Omniverse stage template, on hidden objects | Safe to ignore |
| A grey grid square on the ground | The viewport grid | Turn off the grid in the viewport's eye (show/hide) menu |


---

## References

- Baudrillard, J. (1994). *Simulacra and Simulation* (S. F. Glaser, Trans.). University of Michigan Press.
- NASA JPL, *Voyager: The Golden Record*. https://voyager.jpl.nasa.gov/golden-record/
- NASA Chandra X-ray Center, *Vela Pulsar Sonification*. https://chandra.si.edu/sound/vela.html
- NASA, *Voyager Mission*. https://science.nasa.gov/mission/voyager/
- Google Earth. Satellite imagery of center-pivot fields, Willcox and Bowie area, Cochise County, Arizona.
- Pixar, *OpenUSD documentation*. https://openusd.org
- NVIDIA, *Omniverse USD Composer documentation*. https://docs.omniverse.nvidia.com
- NVIDIA, *PhysX*. https://nvidia-omniverse.github.io/PhysX/
- Cesium, *Cesium for Omniverse* and Google Photorealistic 3D Tiles. https://cesium.com/platform/cesium-for-omniverse/
- ElevenLabs, *Sound Effects* and *Text to Speech*. https://elevenlabs.io
- Meshy, AI 3D model generation. https://www.meshy.ai
- memeliciouss, *Voyager-golden-disc* 3D model, via Sketchfab, licensed under CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/). Modified: gold material, scaled and animated. https://sketchfab.com/3d-models/voyager-golden-disc-d31e1611ce4d4a0bb356321142942fb6
- INP Tech., *Classic Record Player* 3D model, via Free3D. https://free3d.com
- Poly Haven, *Rogland Clear Night* HDRI. https://polyhaven.com/a/rogland_clear_night
- Daniel Greis, *Earth*. SoundQ Music library (20th Century / Film Score, Orchestral).

---

**DSC 553/494 Designing Digital Worlds**, Arizona State University, Fall 2026
Student: Ying-Ju Chen · Professor: Ana Herruzo, Ph.D. · TAs: Jialong Xu, Janki Patel

*Made with NVIDIA Omniverse. Scene built and iterated with the [Omniverse MCP Bridge](https://github.com/yche1364-YJ/omniverse-mcp-bridge).*
