/* Browser APIs only; all lobby, protocol and gameplay logic is Python. */
(() => {
  let socket, inbox = [], status = 0;
  let media, musicUrl, musicPath = "", musicVolume = 1;
  let audioActivated = false, retryMusic = false, musicRequest = 0;

  function playMusic() {
    if (!audioActivated || !musicPath || !musicVolume) return;
    const request = ++musicRequest;
    retryMusic = false;
    media.play().catch(error => {
      if (request !== musicRequest) return; // A newer track or volume setting took over.
      if (error.name === "NotAllowedError") retryMusic = true;
      else if (error.name !== "AbortError") console.warn("StickShift music unavailable:", error.name);
    });
  }

  function activateAudio(event) {
    if (!event.isTrusted || event.repeat) return;
    audioActivated = true;
    if (retryMusic) playMusic();
  }
  window.addEventListener("pointerup", activateAudio, true);
  window.addEventListener("keydown", activateAudio, true);

  window.StickShift = {
    open(url) {
      this.close();
      try {
        const ws = new WebSocket(url);
        socket = ws;
        status = 1;
        ws.onopen = () => { if (socket === ws) status = 2; };
        ws.onclose = ws.onerror = () => { if (socket === ws) status = 3; };
        ws.onmessage = event => {
          if (socket !== ws) return;
          if (typeof event.data !== "string" || event.data.length > 32768 || inbox.length >= 128) {
            ws.close(1009);
          } else inbox.push(event.data);
        };
      } catch (_) { status = 3; }
    },
    status: () => status,
    take: () => inbox.shift() || "",
    send(text) {
      if (!socket || socket.readyState !== 1 || socket.bufferedAmount > 65536) return false;
      socket.send(text);
      return true;
    },
    close() {
      if (socket) socket.close();
      socket = null; inbox = []; status = 0;
    },
    read(key, session) {
      try { return (session ? sessionStorage : localStorage).getItem("stickshift/" + key) || ""; }
      catch (_) { return ""; }
    },
    write(key, value, session) {
      try { (session ? sessionStorage : localStorage).setItem("stickshift/" + key, value); }
      catch (_) { /* Storage may be disabled. */ }
    },
    audioActivated: () => audioActivated,
    music(path) {
      if (path === musicPath) return;
      ++musicRequest;
      retryMusic = false;
      musicPath = "";
      if (media) {
        media.pause();
        media.removeAttribute("src");
        media.load();
      }
      if (musicUrl) URL.revokeObjectURL(musicUrl);
      musicUrl = undefined;
      if (!path) return;
      try {
        const bytes = window.FS.readFile(path);
        musicUrl = URL.createObjectURL(new Blob([bytes], {type: "audio/ogg"}));
        media ??= new Audio();
        media.loop = true;
        media.volume = musicVolume;
        media.src = musicUrl;
        musicPath = path;
        retryMusic = !audioActivated;
        playMusic();
      } catch (error) {
        console.warn("StickShift music unavailable:", error.name);
      }
    },
    musicVolume(volume) {
      const wasMuted = musicVolume === 0;
      musicVolume = volume;
      if (!media) return;
      media.volume = volume;
      if (!volume) {
        ++musicRequest;
        media.pause();
      } else if (wasMuted && musicPath) {
        retryMusic = !audioActivated;
        playMusic();
      }
    },
    gamepads() {
      const pads = navigator.getGamepads ? Array.from(navigator.getGamepads()) : [];
      return JSON.stringify(pads.filter(pad => pad && pad.mapping === "standard").slice(0, 4).map(pad => [
        pad.index, pad.buttons.flatMap((button, index) => button.pressed ? [index] : []), pad.axes[0] || 0, pad.axes[1] || 0
      ]));
    },
    ready() { document.documentElement.dataset.stickshift = "ready"; parent.postMessage("stickshift-ready", location.origin); },
    failed(trace) {
      console.error(trace);
      document.documentElement.dataset.stickshift = "failed";
      parent.postMessage("stickshift-failed", location.origin);
    }
  };
})();
