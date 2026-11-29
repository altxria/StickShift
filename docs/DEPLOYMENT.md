# StickShift deployment

The definitive player address is **[https://altxria.github.io/StickShift/](https://altxria.github.io/StickShift/)**. The game fits the viewport while keeping its 16:9 aspect ratio; there are no headers, footers, or browser fullscreen requests. GitHub Pages serves the static Pygbag/WebAssembly build. A separate WebSocket service handles rooms behind the scenes. The game connects automatically, and players only enter a name and, when joining a private room, an invite code.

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

Open <http://127.0.0.1:8000/> in two independent tabs or windows; click the game to give it keyboard focus. For a desktop client in the third terminal, run `python main.py`. Choose **Public rooms** to create a listed lobby or join an open one. Choose **Private rooms** to create an unlisted lobby with an optional six-character code, or to join by code. The host sets stocks and timer, both players choose a fighter and click **Ready**, then the host clicks **Start match**. Online players all use P1 controls. Run off the arena to test a stock loss, reconnect by refreshing one tab, and use **Enter** in every client to vote for a rematch. Desktop defaults to `ws://127.0.0.1:8765`; a desktop operator can override this in `data/online.json` with `{"url":"wss://YOUR-SERVICE.onrender.com"}`.

Local 2–4 player matches can be selected in the same F4 panel. P3 uses Z/C to move, X to jump, V to drop, and B/N/M for attack/special/shield. P4 uses numpad 4/6, 8, 5, and 1/2/3 respectively. Keyboard rollover and numpad availability vary; desktop players can remap keys in `data/controls.json`.

## Publish with GitHub Pages and Render

1. Push this project to GitHub and select **GitHub Actions** under **Settings → Pages → Build and deployment**.
2. Create a Render Blueprint from the repository using `render.yaml`. It allows `https://altxria.github.io`, the site **origin** without `/StickShift/`. For multiple approved origins, separate them with commas in `ALLOWED_ORIGINS`. The server also accepts native clients that do not send a browser Origin. Keep the service on a single instance: rooms are kept in memory, not shared or persisted. Deploy the server update as well as the Pages build to enable the public directory.
3. Wait for Render to expose `https://YOUR-SERVICE.onrender.com/healthz`. Set the GitHub repository **Actions variable** `STICKSHIFT_SERVER_URL` to `wss://YOUR-SERVICE.onrender.com` and run **Publish StickShift** in Actions (or push to `main`). The build embeds this setting. If it is unset, Pages still builds and the menu reports that online play is unavailable; there is no URL prompt.
4. Open the Pages URL in independent browsers and follow the test above. An HTTPS page requires **WSS**. Render terminates TLS for this configuration; don't expose an unencrypted production socket. For LAN use, bind `HOST=0.0.0.0` on the server and use its LAN IP, subject to local firewall rules. `127.0.0.1` never refers to another person's computer.

The build tool puts the static output in `build/pages/`, supports GitHub project subpaths, and fetches the pinned Pygbag runtime template from its CDN. The browser needs internet access to fetch the Pygbag runtime on first load. Free hosting may sleep or cold-start; if the first connection times out, visit `/healthz` and retry. Rebuild after changing bundled configuration or art. Never put credentials in the browser build.

## Network behavior

The asyncio server steps the same simulation as local play at 60 Hz. It publishes snapshots at up to 30 Hz with tick numbers and per-player input acknowledgments. Clients smooth positions between buffered snapshots; they never calculate combat, and there is no local movement prediction or rollback in this release. This favors consistency over responsiveness on high-latency links.

Room codes are invitations, not accounts. Private rooms are excluded from the public directory. A dropped connection pauses an in-progress match and reserves the seat for 40 seconds; after that remaining players return to the lobby. Same-tab refresh can resume through session storage. An explicit leave returns remaining players to the lobby. Runtime restart/deployment clears all rooms. Browser presentation preferences are kept in local storage. The game expects a physical keyboard and does not provide touch controls.
