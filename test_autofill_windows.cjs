// Exercise the GeckoView window actors and actual routing module with fake Android dispatchers.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const root = process.argv[2] || path.join(process.env.FENIX_TREE, "mobile/shared");
function load(file, name, args) {
  const src = fs.readFileSync(path.join(root, file), "utf8")
    .replace(/^import .*;$/gm, "").replace(/^export /gm, "");
  return new Function(...Object.keys(args), src + "\nreturn " + name)(...Object.values(args));
}
function initLogging() { return {debug() {}, warn() {}}; }
const moduleFile = fs.existsSync(path.join(root, "modules/GeckoViewAutofill.sys.mjs"))
  ? "modules/GeckoViewAutofill.sys.mjs" : "modules/geckoview/GeckoViewAutofill.sys.mjs";
const method = fs.readFileSync(path.join(root, moduleFile), "utf8").includes("function getAutofillManager")
  ? "getAutofillManager" : "gAutofillManager";
const manager = load(moduleFile, method, {
  GeckoViewUtils: {initLogging}, ChromeUtils: {defineESModuleGetters() {}},
});
let sequence = 0;
const Parent = load("actors/GeckoViewAutoFillParent.sys.mjs", "GeckoViewAutoFillParent", {
  GeckoViewActorParent: class { static initLogging = initLogging; },
  Services: {uuid: {generateUUID: () => "{" + ++sequence + "}"}},
  ChromeUtils: {defineESModuleGetters(lazy) { lazy[method] = manager; }},
});
function dispatcher() {
  const events = [];
  return {events, sendRequest(name, data) {
    events.push([name.slice(10), data?.node?.uuid ?? null]);
  }, sendRequestForResult(name, data) { this.sendRequest(name, data); return Promise.resolve({}); }};
}
function page(channel, owner = null) {
  const actor = new Parent();
  actor.eventDispatcher = channel;
  const context = actor.browsingContext = {};
  context.top = owner?.browsingContext || context;
  context.currentWindowGlobal = actor.manager = {getActor: () => actor};
  actor.emit = (name, uuid) => actor.receiveMessage({name, data: {node: uuid ? {uuid} : null}});
  return actor;
}
async function run() {
  const pwa = dispatcher(), tab = dispatcher();
  const app = page(pwa), normal = page(tab);
  await app.emit("Add", "otp");
  await normal.emit("Add", "login");
  await app.emit("Focus", "otp");
  assert.deepEqual(pwa.events.at(-1), ["OnAutofillFocus", "otp"], "tab must not suppress PWA focus");
  await app.emit("Update", "otp");
  await normal.emit("Focus", "login");
  await app.emit("Commit", "otp");
  assert.deepEqual(tab.events.map(x => x[1]), [null, "login", "login"]);
  assert.deepEqual(pwa.events.map(x => x[1]), [null, "otp", "otp", "otp", "otp"]);
  await normal.emit("Clear");
  await app.emit("Focus", "otp");
  assert.deepEqual(pwa.events.at(-1), ["OnAutofillFocus", "otp"]);
  const child = page(pwa, app);
  await child.emit("Add", "frame");
  await child.emit("Focus", "frame");
  assert.deepEqual(pwa.events.at(-1), ["OnAutofillFocus", "frame"]);
  const oldLength = pwa.events.length;
  await child.emit("Clear");
  assert.equal(pwa.events.length, oldLength);
  const next = page(pwa);
  await next.emit("Add", "next");
  await app.emit("Focus", "otp");
  await app.emit("Add", "stale");
  await app.emit("Clear");
  await next.emit("Focus", "next");
  assert.deepEqual(pwa.events.slice(oldLength), [
    ["StartAutofill", null], ["AddAutofill", "next"], ["OnAutofillFocus", "next"],
  ]);
  const count = pwa.events.length;
  next.browsingContext.currentWindowGlobal = null;
  await next.emit("Focus", "gone");
  await next.emit("Add", "detached");
  assert.equal(pwa.events.length, count);
  await next.emit("Clear");
  assert.deepEqual(pwa.events.at(-1), ["ClearAutofill", null]);
  const detached = page(undefined);
  for (const event of ["Add", "Focus", "Update", "Commit", "Clear"]) await detached.emit(event, "x");
  await normal.emit("Add", "second");
  const third = page(pwa);
  await third.emit("Add", "third");
  await normal.emit("Focus", "second");
  assert.deepEqual(tab.events.at(-1), ["OnAutofillFocus", "second"]);
  assert.equal(pwa.events.some(x => x[1] === "second"), false);
  console.log("Window isolation, reverse order, focus, update, commit, frames, navigation, detach and clear passed");
}
run().catch(error => { console.error(error); process.exitCode = 1; });
