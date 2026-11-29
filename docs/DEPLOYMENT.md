# StickShift deployment

The browser build runs the same Python game through Pygbag/WebAssembly. GitHub Pages serves static files only; it cannot run Django or the WebSocket server. The wrapper page contains the game, a loader, fullscreen, and brief instructions. Room UI and rules live in Python inside the game. Existing character art uses PNG; use OGG for future sound assets. There is no sound playback yet.

## Local development

Install dependencies in a Python 3.11+ virtual environment. Use three terminals:

```console
python -m pip install -r requirements.txt -r requirements-web.txt
python -m multiplayer.server
```

```console
python -m tools.build_web --server ws://127.0.0.1:8765
python -m http.server 8000 --bind 127.0.0.1 --directory build/pages
```

Open <http://127.0.0.1:8000/> in two independent tabs or windows; click the game to give it keyboard focus. For a desktop client in the third terminal, run `python main.py`. Click **Multiplayer** in the game or press **F4**, enter a name, then create a room. Enter its six-character code in the other client and select **Join by code**. Both players choose a fighter and click **Ready**, then the host clicks **Start match**. Online players all use P1 controls. Run off the arena to test a stock loss, reconnect by refreshing one tab, and use **Enter** in every client to vote for a rematch after a result. **Esc/F4** leaves the room. Desktop connects to localhost by default; the URL field can also point to a deployed server.

Local 2–4 player matches can be selected in the same F4 panel. P3 uses Z/C to move, X to jump, V to drop, and B/N/M for attack/special/shield. P4 uses numpad 4/6, 8, 5, and 1/2/3 respectively. Keyboard rollover and numpad availability vary; desktop players can remap keys in `data/controls.json`.

## Publish with GitHub Pages and Render

1. Push this project to GitHub and select **GitHub Actions** under **Settings → Pages → Build and deployment**.
2. Create a Render Blueprint from the repository using `render.yaml`. Set `ALLOWED_ORIGINS` to the **origin** of the Pages site (e.g. `https://example.github.io`, without the repo path). For multiple approved origins, separate them with commas. The server also accepts native clients that do not send a browser Origin. Keep the service on a single instance: rooms are kept in memory, not shared or persisted.
3. Wait for Render to expose `https://YOUR-SERVICE.onrender.com/healthz`. Set the GitHub repository **Actions variable** `STICKSHIFT_SERVER_URL` to `wss://YOUR-SERVICE.onrender.com` and run **Publish StickShift** in Actions (or push to `main`). If this variable is unset, Pages still builds; players can play locally or enter a server URL in F4.
4. Open the Pages URL in independent browsers and follow the test above. An HTTPS page requires **WSS**. Render terminates TLS for this configuration; don't expose an unencrypted production socket. For LAN use, bind `HOST=0.0.0.0` on the server and use its LAN IP, subject to local firewall rules. `127.0.0.1` never refers to another person's computer.

The build tool puts the static output in `build/pages/`, supports GitHub project subpaths, and fetches the pinned Pygbag runtime template from its CDN. The browser needs internet access to fetch the Pygbag runtime on first load. Free hosting may sleep or cold-start; if the first connection times out, visit `/healthz` and retry. Rebuild after changing bundled configuration or art. Never put credentials in the browser build.

## Network behavior

The asyncio server steps the same simulation as local play at 60 Hz. It publishes snapshots at up to 30 Hz with tick numbers and per-player input acknowledgments. Clients smooth positions between buffered snapshots; they never calculate combat, and there is no local movement prediction or rollback in this release. This favors consistency over responsiveness on high-latency links.

Room codes are invitations, not accounts. A dropped connection pauses an in-progress match and reserves the seat for 40 seconds; after that remaining players return to the lobby. Same-tab refresh can resume through session storage. An explicit leave returns remaining players to the lobby. Runtime restart/deployment clears all rooms. Browser FPS/debug preferences are kept in local storage; fullscreen uses the page button. The game currently expects a physical keyboard and does not provide touch controls.
