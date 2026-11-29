# Monster Go — A Monster-Catching RPG in Python

A top-down monster-catching RPG built with **pygame**, inspired by classic
Pokémon games. You explore tile maps, catch wild monsters, battle trainers in
turn-based fights, trade at shops, and chat with other players online.

![Gameplay](docs/gameplay.gif) <!-- TODO: add a short gameplay GIF -->

> **Origin.** This was my final project for *Introduction to Programming (I)*
> (NTHU CS, Fall 2025), built on the course's
> [starter skeleton](https://github.com/Skivap/NTHU-I2P-I-Final-Project-2025).
> The skeleton provided the engine loop, the managers, Tiled map loading, and
> an online server with position sync and a chat backend. The course defined
> the required features in three checkpoints. **I implemented all three
> checkpoints myself, about 5,000 lines of new code, and several features go
> beyond the spec (marked ★ below).** That covers the hackathon tasks (buttons,
> movement, camera, collision, teleports, settings scene) and every gameplay
> system below.

---

## Features I built

| System | Details |
|--------|---------|
| **Turn-based battle** | Player and enemy turns with attack animations. Five elements beat each other in a cycle (Water → Fire → Grass → Land → Light → Water), and a super-effective hit gets a damage bonus. Heal/strength/defense potions, and **evolution** by spending candies. ★ Shields, victory rewards |
| **Catching minigame** | ★ Drag and throw a ball with the mouse. Capture and reappear animations, a ball counter, and a reward screen |
| **Wild encounters** | Walking through bushes can trigger a random encounter with a wild monster |
| **Enemy trainers** | Line-of-sight detection: a trainer who sees the player shows a warning sign, and clicking it starts a battle |
| **Shop** | Buy and sell with coins on a new map I designed. ★ Bundle pricing and a stock list you can refresh |
| **Backpack & party** | Item inventory overlay and a monster selection screen |
| **Minimap** | A scaled render of the whole current map with the player's position |
| **Travel & navigation** | Pick a destination and arrow markers guide you there, including across maps through entry points |
| **Online play** | Other players' facing direction and walking animation synced over WebSocket (the skeleton synced position only). In-game chat overlay and speech bubbles above player sprites |
| **Save / load** | Save and load from the settings overlay, synced with the backpack. ★ Falls back to a backup when the primary save is empty or corrupted |

---

## Tech

- **Python 3.12**, **pygame** for rendering and input, **pytmx** for maps
  made in Tiled
- **WebSockets** (`websockets`) for online play. The async server comes from
  the course skeleton; I extended its protocol with direction and movement
  state
- Scene-based architecture: menu, game, battle, catch and settings scenes are
  switched by a scene manager

```
src/
  scenes/      game, battle, catch, menu, settings
  interface/   shop, backpack, monster-select overlays, UI components
  entities/    player, enemy trainer, shopkeeper
  core/        engine loop and managers (scene, resource, input, sound, online)
  maps/        Tiled map loading, collision, teleports, minimap rendering
  utils/       monster catalog, element system
server.py      WebSocket server (course skeleton, extended)
```

---

## Run

```bash
python3 -m venv venv && source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

Online play (run the server, then one or more clients):

```bash
python server.py
python main.py
```

---

## Assets

- [MyPixelWorld Special Packs](https://scarloxy.itch.io/mpwsp01)
- [User Interface Essential Packs](https://crusenho.itch.io/complete-ui-essential-pack)
- Music: [ENLS prelooped](https://www.enls.eu/prelooped/)
