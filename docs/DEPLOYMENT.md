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
2. Create a [Render Blueprint](https://render.com/deploy?repo=https://github.com/altxria/StickShift) using `render.yaml`, or use one of the Railway/Cloudflare options below. The Blueprint allows `https://altxria.github.io`, the site **origin** without `/StickShift/`. Keep the service on a single instance: room state is in memory, not shared or persisted. Deploy the server and browser build from the same revision; the Game Mode update uses protocol v3 and cannot connect to older room servers.
3. Check that the service's `/healthz` returns `StickShift online`. The Pages workflow already defaults to `wss://stickshift-server.onrender.com`. If Render assigns a different hostname or you use Cloudflare, set the repository **Actions variable** `STICKSHIFT_SERVER_URL` to that service's `wss://` address. Run **Publish StickShift** (or push to `main`). The address is embedded at build time, not entered by players. If the service is unreachable, the game still supports local play.
4. Open the Pages URL in independent browsers and follow the test above. An HTTPS page requires **WSS**. Render terminates TLS for this configuration; don't expose an unencrypted production socket. For LAN use, bind `HOST=0.0.0.0` on the server and use its LAN IP, subject to local firewall rules. `127.0.0.1` never refers to another person's computer.

The build tool puts the static output in `build/pages/`, supports GitHub project subpaths, and fetches the pinned Pygbag runtime template from its CDN. The browser needs internet access to fetch the Pygbag runtime on first load. Free hosting may sleep or cold-start; if the first connection times out, visit `/healthz` and retry. Rebuild after changing bundled configuration or art. Never put credentials in the browser build.

## Publish with GitHub Pages and Railway

Railway's permanent Free plan does not require a card and supports Python WebSockets. The repository's `Dockerfile` and `railway.json` install only the room server dependencies and use the Dockerfile builder.

1. Create a Railway project and deploy from `altxria/StickShift` on `main`.
2. Add these service variables:

   ```text
   HOST=0.0.0.0
   ALLOWED_ORIGINS=https://altxria.github.io
   PORT=8765
   ```

   Setting `PORT` matters: Railway normally injects its own value. If the generated domain targets `8765` but the server listens on Railway's injected port, requests return `502`. Alternatively, leave `PORT` unset and set the domain's target port to the injected value printed in the deploy logs.

3. Set the healthcheck path to `/healthz`, then open **Settings → Networking → Public Networking → Generate Domain** and use target port `8765`.
4. Check that `https://YOUR-SERVICE.up.railway.app/healthz` returns `StickShift online`. Set the GitHub Actions variable `STICKSHIFT_SERVER_URL` to `wss://YOUR-SERVICE.up.railway.app`. Deploy the latest intended commit to Railway **before** running or re-running **Publish StickShift** for that same commit. Players still use **https://altxria.github.io/StickShift/**.

Railway Free services sleep after a few idle minutes; the first connection may need a retry. Keep one replica: room state is in memory.

If `/healthz` succeeds but creating a room fails, check the protocol versions. A healthy service may still be running an older commit. The Pages workflow sends a WebSocket ping from the Pages origin and only publishes after the server replies using the same protocol version. To run the check locally, set `STICKSHIFT_SERVER_URL` in your environment, install `requirements-server.txt`, and run `python -m tools.check_online`.

## Use Cloudflare Tunnel for the room server

Cloudflare Pages can host the static game, but it does not run the long-lived Python room server. To keep the GitHub Pages address and use Cloudflare for online play, run the server on an always-on computer or VM and expose it through a [named Cloudflare Tunnel](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/get-started/create-remote-tunnel/). A public hostname on a domain managed by your Cloudflare account is needed for a stable URL.

1. On the host, install `requirements-server.txt`, set `HOST=127.0.0.1` and `ALLOWED_ORIGINS=https://altxria.github.io`, and run `python -m multiplayer.server`. Keep it running as a service if the host reboots. The default port is `8765`.
2. In the Cloudflare dashboard create a tunnel, install its `cloudflared` connector on the same machine, and publish a hostname such as `rooms.example.com`. Select **HTTP** for the private service and point it at `http://127.0.0.1:8765`. Keep the connector token private and never put it in GitHub Pages. Do not put an interactive Cloudflare Access login in front of the public room socket.
3. Check `https://rooms.example.com/healthz`. Set `STICKSHIFT_SERVER_URL` to `wss://rooms.example.com` and publish the Pages build. Players still visit **https://altxria.github.io/StickShift/**. A temporary `trycloudflare.com` URL isn't suitable for a published build because it changes when the tunnel restarts.

## Network behavior

The asyncio server steps the same simulation as local play at 60 Hz. It publishes snapshots at up to 30 Hz with tick numbers and per-player input acknowledgments. Clients smooth positions between buffered snapshots; they never calculate combat, and there is no local movement prediction or rollback in this release. This favors consistency over responsiveness on high-latency links.

Room codes are invitations, not accounts. Private rooms are excluded from the public directory. A dropped connection pauses an in-progress match and reserves the seat for 40 seconds; after that remaining players return to the lobby. Same-tab refresh can resume through session storage. An explicit leave returns remaining players to the lobby. Runtime restart/deployment clears all rooms. Browser presentation preferences are kept in local storage. The game expects a physical keyboard and does not provide touch controls.
