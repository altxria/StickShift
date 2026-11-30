const assert = require("node:assert/strict");
const {readFileSync} = require("node:fs");
const {test} = require("node:test");
const {runInNewContext} = require("node:vm");

test("browser music ignores synthetic input and retries a policy denial only on a gesture", async () => {
  const events = {};
  const window = {
    FS: {readFile: () => new Uint8Array([1])},
    addEventListener: (type, listener) => { events[type] = listener; }
  };
  let plays = 0;
  class Audio {
    play() {
      plays++;
      return plays === 1 ? Promise.reject(new DOMException("Playback denied", "NotAllowedError")) : Promise.resolve();
    }
    pause() {}
    removeAttribute() {}
    load() {}
  }
  runInNewContext(readFileSync(require.resolve("../web/bridge.js"), "utf8"), {window, Audio, Blob, URL, console});

  window.StickShift.music("/music/menu.ogg");
  events.keydown({isTrusted: false});
  assert.equal(window.StickShift.audioActivated(), false);
  assert.equal(plays, 0);

  events.pointerup({isTrusted: true});
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(plays, 1);
  events.keydown({isTrusted: true, repeat: true});
  assert.equal(plays, 1);
  events.keydown({isTrusted: true});
  assert.equal(plays, 2);
  window.StickShift.music("");
});
