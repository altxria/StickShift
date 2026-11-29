/* Browser APIs only; all lobby, protocol and gameplay logic is Python. */
(() => {
  let socket, inbox = [], status = 0;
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
    ready() { document.documentElement.dataset.stickshift = "ready"; parent.postMessage("stickshift-ready", location.origin); },
    failed(trace) {
      console.error(trace);
      document.documentElement.dataset.stickshift = "failed";
      parent.postMessage("stickshift-failed", location.origin);
    }
  };
})();
