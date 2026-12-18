// Exercise the exact packaged content listener with synthetic playback events.
const fs = require("node:fs");
const vm = require("node:vm");
const assert = require("node:assert/strict");
const path = require("node:path");
const source = fs.readFileSync(process.argv[2] || path.join(process.env.FENIX_TREE,
  "mobile/android/fenix/app/src/main/assets/extensions/blackmedia/playing.js"), "utf8");
let handler;
class Media {
  localName = "video";
  currentSrc = "https://cdn.example.org/path/movie.MP4?v=3#t=23";
  isConnected = true;
  paused = false;
}
const location = { href: "https://example.org/watch?id=2#player" };
const document = {
  hidden: false,
  addEventListener(name, fn, capture) {
    assert.equal(name, "playing");
    assert.equal(capture, true);
    handler = fn;
  }
};
let allowed = true, count = 0;
const offers = [];
async function sendNativeMessage(port, msg) {
  assert.equal(port, "blackPlayingMedia");
  if (msg.check) {
    assert.deepEqual(Object.keys(msg), ["check"]);
    if (typeof allowed === "function") return allowed();
    return allowed;
  }
  offers.push(msg);
  return true;
}
vm.runInNewContext(source, {
  document, HTMLMediaElement: Media, URL, location, browser: { runtime: { sendNativeMessage } },
});
async function play(target, expected, isTrusted = true) {
  const size = offers.length;
  await handler({ isTrusted, target });
  assert.equal(offers.length - size, expected, String(target.currentSrc));
  count++;
}
const media = props => Object.assign(new Media(), props);
(async () => {
  const video = media();
  await play(video, 1);
  assert.equal(offers[0].url, "https://cdn.example.org/path/movie.MP4?v=3");
  assert.equal(offers[0].page, "https://example.org/watch?id=2");
  assert.equal(offers[0].audio, false);
  await play(video, 0);
  video.currentSrc = "https://e.test/change.webm";
  await play(video, 1);
  await play(media({ localName: "audio", currentSrc: "https://e.test/a.mp3?key=a%2Bb" }), 1);
  assert.equal(offers.at(-1).audio, true);
  assert.equal(offers.at(-1).url, "https://e.test/a.mp3?key=a%2Bb");
  await play(media(), 0, false);
  for (const props of [{mediaKeys:{}},{srcObject:{}},{isConnected:false},{paused:true}]) {
    await play(media(props), 0);
  }
  for (const currentSrc of ["","data:video/mp4,abc","blob:https://example.org/test.mp4",
         "https://a:b@e.test/m.mp4","http://e.test/no.mp4","https://e.test/playlist.m3u8",
         "https://e.test/v.mpd","https://e.test/a.ts","https://e.test/watch?f=x.mp4",
         "https://e.test/p.mp4.exe","https://e.test/" + "a".repeat(8192) + ".mp4"]) {
    await play(media({ currentSrc }), 0);
  }
  document.hidden = true;
  await play(media(), 0);
  document.hidden = false;
  allowed = false;
  await play(media(), 0);
  allowed = () => { throw Error("Session closed"); };
  await play(media(), 0);
  allowed = () => { location.href = "https://e.test/other"; return true; };
  await play(media(), 0);
  const protectedVideo = media();
  allowed = () => { protectedVideo.mediaKeys = {}; return true; };
  await play(protectedVideo, 0);
  console.log(count + " playback tests passed");
})().catch(err => {console.error(err); process.exitCode = 1;});
