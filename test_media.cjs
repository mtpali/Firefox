// Exercise the exact packaged content listener with synthetic playback events.
const fs = require("node:fs");
const vm = require("node:vm");
const assert = require("node:assert/strict");
const path = require("node:path");
const source = fs.readFileSync(process.argv[2] || path.join(process.env.FENIX_TREE,
  "mobile/android/fenix/app/src/main/assets/extensions/blackmedia/playing.js"), "utf8");
let handler, encrypted, entries = [];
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
    if (name === "encrypted") { encrypted = fn; return; }
    if (name !== "playing") return;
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
  window:{addEventListener(){}}, performance: { getEntriesByType: () => entries, now:() => 100000 },
  setTimeout: fn => fn(), document, HTMLMediaElement: Media, URL, location, browser: { runtime: { sendNativeMessage } },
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
         "https://a:b@e.test/m.mp4","http://e.test/no.mp4","https://e.test/playlist.pls",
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
  allowed = true;
  location.href = "https://www.youtube.com/watch?v=fixture";
  const blob = () => media({currentSrc:"blob:https://www.youtube.com/session"});
  const row = (name, responseEnd=99000) => ({name, responseEnd, initiatorType:"fetch"});
  const stream = "https://r1.googlevideo.com/videoplayback?mime=video%2Fmp4&itag=137";
  const audioStream = "https://r1.googlevideo.com/videoplayback?mime=audio%2Fwebm&itag=251";
  entries = [row(stream),row(audioStream + "&range=0-1200&other=abc%2Bz%3D")];
  await play(blob(),1);
  assert.equal(offers.at(-1).type,"audio/webm");
  assert.equal(offers.at(-1).url,audioStream + "&other=abc%2Bz%3D");
  assert.equal(offers.at(-1).alternatives[0].separate,true);
  for (const arg of ["&sabr=1","&range=1-2&sparams=range%2Cmime","&drm=1","&sq=123"]) {
    entries=[row(stream + arg)];
    await play(blob(),0);
  }
  entries=[row(stream,1)];
  await play(blob(),0);
  entries=[row(stream.replace("137","18"))];
  await play(blob(),1);
  assert.equal(offers.at(-1).separate,false);
  location.href = "https://evil-example.test/";
  await play(blob(),0);
  location.href = "https://soundcloud.com/test/track";
  entries=[row("https://cf-hls-media.sndcdn.com/media/test/playlist.m3u8?x=3")];
  await play(blob(),1);
  assert.equal(offers.at(-1).audio,true);
  entries=[row("https://other.sndcdn.com/test.mp3")];
  await play(blob(),1);
  entries=[row("https://uploads.sndcdn.com.example.net/test.mp3")];
  await play(blob(),0);
  entries=[];
  await play(media({currentSrc:"https://cdn.example.org/file?mime=audio%2Fmpeg"}),1);
  await play(media({currentSrc:"https://cdn.example.org/file",getAttribute:()=> "video/mp4"}),1);
  await play(media({currentSrc:"https://cdn.example.org/file?mime=text/html"}),0);
  await play(media({currentSrc:"https://cdn.example.org/list.m3u8"}),1);
  const locked = media();
  encrypted({target:locked,isTrusted:true});
  assert.equal(offers.at(-1).clear,true);
  await play(locked,0);
  console.log(count + " playback tests passed");
})().catch(err => {console.error(err); process.exitCode = 1;});
