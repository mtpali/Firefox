// Run against the patched source or the GeckoView actor extracted from omni.ja.
// A synthetic form exercises the real actor. No SMS provider or account is used.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

async function main() {
  const file = process.argv[2] || path.join(process.env.FENIX_TREE,
    "mobile/shared/actors/GeckoViewAutoFillChild.sys.mjs");
  const actorSource = fs.readFileSync(file, "utf8")
    .replace(/^import .*;$/gm, "")
    .replace("export class GeckoViewAutoFillChild", "class GeckoViewAutoFillChild");

  // Stand-ins for Gecko DOM and IPC, with no network, credentials or real SMS.
  let activeElement = null;
  class Element {
    constructor(tagName) {
      this.tagName = tagName;
      this.ownerDocument = document;
      this.attributes = [];
      this.isConnected = true;
    }
    removeEventListener() {}
    addEventListener() {}
    getBoundingClientRect() { return {}; }
    append(child) { this.elements.push(child); child.form = this; }
  }
  class HTMLInputElement extends Element {
    constructor() { super("INPUT"); this.type = "text"; this.value = ""; }
    set autocomplete(value) {
      this.attributes = [{ localName: "autocomplete", value }];
    }
    get autocomplete() { return this.attributes[0].value; }
    focus() { activeElement = this; }
    blur() { activeElement = null; }
    remove() { this.isConnected = false; this.blur(); }
  }
  const fields = [];
  const document = {
    get activeElement() { return activeElement; },
    location: { origin: "https://example.invalid" },
    querySelectorAll(selector) {
      return selector.includes("one-time-code") ?
        fields.filter(el => el.autocomplete === "one-time-code") : [];
    },
    createElement(tag) {
      if (tag === "form") return Object.assign(new Element("FORM"), { elements: [] });
      const input = new HTMLInputElement();
      fields.push(input);
      return input;
    },
  };
  document.body = Object.assign(new Element("BODY"), {
    replaceChildren() { fields.length = 0; activeElement = null; },
    append(child) { child.form = null; },
  });
  let watcher;
  class Observer {
    constructor(callback) { this.callback = callback; }
    observe(field, options) {
      this.field = field;
      this.options = options;
      watcher = this;
    }
    disconnect() { watcher = null; }
  }
  let mode = "browser";
  const window = {
    isSecureContext: true, HTMLInputElement, MutationObserver: Observer,
    matchMedia: query => ({ matches: query.includes("(display-mode: " + mode + ")") }),
  };
  let sequence = 0;
  const calls = [];
  let respond;
  let registered;
  class GeckoViewActorChild {
    static initLogging() { return { debug() {}, warn() {} }; }
    document = document;
    contentWindow = window;
    sendAsyncMessage(name) { calls.push(name); }
    sendQuery(name, { node }) {
      calls.push(name);
      if (mode !== "browser") {
        registered = node.children[0];
        return new Promise(resolve => {
          respond = value => resolve({[node.children[0].uuid]: value});
        });
      }
      if (node.children.length !== 1 ||
          node.children[0].attributes.autocomplete !== "one-time-code") {
        throw Error("Unexpected element in registration");
      }
      return Promise.resolve({});
    }
  }
  const formLike = (rootElement, elements) => ({
    rootElement, ownerDocument: document, elements: Array.from(elements),
  });
  const ChromeUtils = {
    getClassName: el => el.constructor.name,
    defineESModuleGetters(lazy) {
      lazy.FormLikeFactory = {
        createFromForm: form => formLike(form, form.elements),
        createFromField: el => formLike(document.body, [el]),
      };
      lazy.LoginManagerChild = { forWindow: () => ({
        stateForDocument: () => ({ getUserNameAndPasswordFields: () => [null] }),
      }) };
    },
  };
  const GeckoViewUtils = { waitForPanZoomState: () => Promise.resolve() };
  const Services = { focus: {}, uuid: { generateUUID: () => "{" + ++sequence + "}" } };
  const Cu = { isDeadWrapper: () => false, getWeakReference: el => ({ get: () => el }) };
  Object.defineProperty(Element.prototype, "documentGlobal", { get: () => window });
  HTMLInputElement.isInstance = el => el instanceof HTMLInputElement;
  HTMLInputElement.prototype.getAutocompleteInfo = function () {
    return { fieldName: this.autocomplete };
  };
  window.windowUtils = { toScreenRect: () => ({}) };
  const Actor = new Function("GeckoViewActorChild", "ChromeUtils", "GeckoViewUtils",
    "Services", "Cu", actorSource + "\nreturn GeckoViewAutoFillChild;")(
    GeckoViewActorChild, ChromeUtils, GeckoViewUtils, Services, Cu);
  const result = {};
  for (const name of ["form", "standalone", "repeat", "alreadyPresent",
                      "regular", "off", "readOnly", "removed", "blurred", "insecure"]) {
    document.body.replaceChildren();
    const actor = new Actor();
    if (name === "insecure") {
      actor.contentWindow = { HTMLInputElement, isSecureContext: false };
    }
    calls.length = 0;
    const show = () => actor.handleEvent({ type: "pageshow", target: document });
    if (name !== "alreadyPresent") show();
    const form = document.createElement("form");
    document.body.append(form);
    const el = document.createElement("input");
    el.autocomplete = name === "regular" ? "" : name === "off" ? "off" : "one-time-code";
    el.inputMode = "numeric";
    el.readOnly = name === "readOnly";
    (name === "standalone" ? document.body : form).append(el);
    if (name === "alreadyPresent") show();
    const focus = () => {
      el.focus();
      actor.handleEvent({ type: "focusin", composedTarget: el });
    };
    focus();
    if (name === "removed") el.remove();
    if (name === "blurred") el.blur();
    await Promise.resolve();
    if (name === "repeat") {
      el.blur();
      focus();
      await Promise.resolve();
    }
    result[name] = calls.slice();
  }
  console.log(result);
  for (const name of ["form", "standalone", "alreadyPresent"]) {
    assert.deepEqual(result[name], ["Add", "Focus"], name);
  }
  assert.deepEqual(result.repeat, ["Add", "Focus", "Focus"]);
  for (const name of ["regular", "off", "readOnly", "removed", "blurred", "insecure"]) {
    assert.deepEqual(result[name], [], name);
  }
  assert.equal(watcher, undefined);
  console.log("10 actor tests passed. Android Autofill suggestions require device testing.");
  for (const display of ["standalone", "minimal-ui", "fullscreen"]) {
    mode = display;
    for (const scenario of ["reuse", "late", "readonly", "disabled", "detach", "change-role", "move", "blur"]) {
      document.body.replaceChildren();
      calls.length = 0;
      const actor = new Actor();
      actor.browsingContext = {};
      actor.browsingContext.top = actor.browsingContext;
      const el = document.createElement("input");
      el.type = "tel";
      el.autocomplete = "tel";
      el.parentElement = document.body;
      el.setUserInput = value => { el.value = value; };
      el.addEventListener = () => {};
      document.body.append(el);
      if (scenario === "reuse") {
        actor.addElement(formLike(document.body, [el]));
      }
      const prev = registered;
      calls.length = 0;
      el.focus();
      actor.handleEvent({type: "focusin", composedTarget: el});
      await Promise.resolve();
      assert.equal(watcher.field, el);
      assert.equal(watcher.options.attributeFilter.includes("autocomplete"), true);
      calls.length = 0;
      if (scenario === "blur") {
        el.blur();
        actor.handleEvent({type: "focusout", composedTarget: el});
        assert.equal(watcher, null);
        assert.deepEqual(calls, ["Focus"]);
        continue;
      }
      el.autocomplete = "one-time-code";
      watcher.callback();
      assert.deepEqual(calls, ["Add", "Focus"], scenario);
      assert.equal(registered.attributes.autocomplete, "one-time-code");
      if (scenario === "reuse") assert.notEqual(registered.uuid, prev.uuid);
      watcher.callback();
      assert.deepEqual(calls, ["Add", "Focus"], "no duplicate registration");
      if (scenario === "readonly") el.readOnly = true;
      if (scenario === "disabled") el.disabled = true;
      if (scenario === "detach") el.remove();
      if (scenario === "change-role") el.autocomplete = "tel";
      if (scenario === "move") el.ownerDocument = {};
      respond("synthetic");
      await Promise.resolve();
      assert.equal(el.value, ["reuse", "late"].includes(scenario) ? "synthetic" : "", scenario);
      actor.handleEvent({type: "pagehide", target: document});
      assert.equal(watcher, null);
      assert.equal(calls.at(-1), "Clear");
    }
  }
  console.log("24 PWA cases passed across standalone, minimal-ui and fullscreen");
  document.location.protocol = "https:";
  document.nodePrincipal = {originAttributes: {privateBrowsingId: 0}};
  window.top = window;
  mode = "standalone";
  const cases = [
    ["name", true], ["id", true], ["sms", true], ["inputMode", true], ["noLimit", true],
    ["phone", false], ["pin", false], ["genericCode", false], ["hidden", false],
    ["private", false], ["frame", false], ["off", false], ["formOff", false],
    ["insecure", false], ["password", false], ["long", false], ["readonly", false],
    ["short", false], ["nonNumeric", false], ["disabled", false], ["ordinaryTab", false],
    ["roleChange", true], ["focusChange", true], ["visibleChange", true],
  ];
  for (const [scenario, eligible] of cases) {
    document.body.replaceChildren();
    calls.length = 0;
    mode = scenario === "ordinaryTab" ? "browser" : "standalone";
    document.nodePrincipal.originAttributes.privateBrowsingId = scenario === "private" ? 1 : 0;
    document.location.protocol = scenario === "insecure" ? "http:" : "https:";
    window.top = scenario === "frame" ? {} : window;
    const actor = new Actor();
    const el = document.createElement("input");
    const attrs = new Map();
    if (scenario === "off") attrs.set("autocomplete", "off");
    el.hasAttribute = key => attrs.has(key);
    el.getAttribute = key => attrs.get(key) ?? null;
    el.getAutocompleteInfo = () => ({fieldName: el.getAttribute("autocomplete") ?? ""});
    el.attributes = [...attrs].map(([localName,value]) => ({localName, value}));
    el.name = ({id:"", phone:"phone", pin:"pin", genericCode:"code", sms:"sms_code"})[scenario] ?? "otp";
    el.id = scenario === "id" ? "smsVerificationCode" : "";
    el.type = scenario === "password" ? "password" : ["inputMode","nonNumeric"].includes(scenario) ? "text" : "tel";
    el.inputMode = scenario === "inputMode" ? "numeric" : "";
    el.maxLength = ({noLimit:-1, long:10, short:3})[scenario] ?? 6;
    el.readOnly = scenario === "readonly";
    el.disabled = scenario === "disabled";
    el.checkVisibility = () => scenario !== "hidden";
    el.parentElement = document.body;
    el.setUserInput = value => { el.value = value; };
    el.addEventListener = () => {};
    const form = document.createElement("form");
    form.autocomplete = scenario === "formOff" ? "off" : "on";
    form.append(el);
    el.focus();
    actor.handleEvent({type:"focusin", composedTarget: el});
    await Promise.resolve();
    assert.deepEqual(calls, eligible ? ["Add","Focus"] : [], scenario);
    if (eligible) {
      assert.equal(registered.namedAppCode, true);
      assert.equal(registered.attributes.autocomplete, undefined);
      if (scenario === "roleChange") el.name = "phone";
      if (scenario === "focusChange") el.blur();
      if (scenario === "visibleChange") el.checkVisibility = () => false;
      respond("synthetic");
      await Promise.resolve();
      assert.equal(el.value, scenario.endsWith("Change") ? "" : "synthetic", scenario);
    }
    actor.handleEvent({type:"focusout", composedTarget: el});
  }
  console.log("24 named-field and exclusion scenarios passed");
  let casesRun = 0;
  for (const display of ["standalone", "minimal-ui", "fullscreen", "browser"]) {
    for (const scenario of ["used", "retry", "fake", "filled", "off", "blur", "hidden", "private",
                            "frame", "role", "insecure", "detached", "readonly", "disabled",
                            "cancel", "long", "second", "stale"]) {
      mode = display;
      document.body.replaceChildren();
      document.location.protocol = "https:";
      document.nodePrincipal.originAttributes.privateBrowsingId = 0;
      window.top = window;
      const actor = new Actor();
      const form = document.createElement("form");
      document.body.append(form);
      form.autocomplete = "on";
      const field = kind => {
        const input = document.createElement("input");
        input.type = "tel";
        input.autocomplete = kind;
        input.hasAttribute = key => key === "autocomplete";
        input.getAttribute = key => key === "autocomplete" ? input.autocomplete : null;
        input.checkVisibility = () => true;
        input.setUserInput = v => { input.value = v; };
        input.parentElement = form;
        const hooks = new Map();
        input.addEventListener = (name, f) => hooks.set(name, f);
        input.removeEventListener = (name, f) => {
          if (hooks.get(name) === f) hooks.delete(name);
        };
        input.fire = (type, timeStamp=5000) => hooks.get(type)?.({
          isTrusted:scenario !== "fake", button:0, target:input, timeStamp, type
        });
        form.append(input);
        return input;
      };
      const phone = field("tel"), otp = field("one-time-code");
      const queries = [], taps = [];
      actor.sendQuery = (name, {node}) => new Promise(resolve => {
        queries.push({fields:node.children.slice(), resolve});
      });
      actor.sendAsyncMessage = (name, {node} = {}) => {
        if (name === "Focus" && node?.requestAppCode) taps.push(node.uuid);
      };
      phone.focus();
      actor.addElement(formLike(form, form.elements));
      if (scenario === "used") {
        queries[0].resolve({[queries[0].fields[0].uuid]: "synthetic-phone"});
        await Promise.resolve();
        assert.equal(phone.value, "synthetic-phone");
      }
      otp.focus();
      actor.handleEvent({type:"focusin", composedTarget:otp});
      await Promise.resolve();
      const app = display !== "browser";
      if (scenario === "used" && app) {
        assert.equal(queries.length, 2, "one-shot response must be rearmed for PWA code");
        assert.equal(queries[1].fields[1].uuid,queries[0].fields[1].uuid);
        queries[1].resolve({[queries[1].fields[1].uuid]: "012345"});
        await Promise.resolve();
        assert.equal(otp.value, "012345");
        assert.equal(phone.value, "synthetic-phone");
      } else {
        assert.equal(queries.length, 1);
      }
      if (scenario === "stale" && app) {
        actor.addElement(formLike(form,form.elements));
        queries[0].resolve({[queries[0].fields[1].uuid]:"obsolete"});
        await Promise.resolve();
        assert.equal(otp.value,"");
        queries[1].resolve({[queries[1].fields[1].uuid]:"fresh"});
        await Promise.resolve();
        assert.equal(otp.value,"fresh");
      }
      // A click without its matching press is not a second tap.
      otp.fire("click");
      assert.deepEqual(taps, []);
      otp.fire("pointerdown");
      if (scenario === "filled") otp.value = "1";
      if (scenario === "off") form.autocomplete = "off";
      if (scenario === "hidden") otp.checkVisibility = () => false;
      if (scenario === "private") document.nodePrincipal.originAttributes.privateBrowsingId = 1;
      if (scenario === "frame") window.top = {};
      if (scenario === "role") otp.autocomplete = "tel";
      if (scenario === "insecure") document.location.protocol = "http:";
      if (scenario === "detached") otp.remove();
      if (scenario === "readonly") otp.readOnly = true;
      if (scenario === "disabled") otp.disabled = true;
      if (scenario === "cancel") otp.fire("pointercancel");
      if (scenario === "blur") {
        otp.blur();
        actor.handleEvent({type:"focusout", composedTarget:otp});
      }
      otp.fire("click",scenario === "long" ? 6000 : 5050);
      if (["retry","second"].includes(scenario) && app) {
        assert.deepEqual(taps, [queries[0].fields[1].uuid]);
        otp.fire("pointerdown",5100);
        otp.fire("click",5150);
        assert.equal(taps.length,1);
        if (scenario === "second") {
          otp.fire("pointerdown",7500);
          otp.fire("click",7600);
          assert.equal(taps.length,2);
        }
        queries[0].resolve({[queries[0].fields[1].uuid]: "001230"});
        await Promise.resolve();
        assert.equal(otp.value,"001230");
        assert.equal(phone.value,"");
      } else assert.deepEqual(taps,[],scenario);
      actor.handleEvent({type:"focusout", composedTarget:otp});
      casesRun++;
    }
  }
  console.log(casesRun, "second-step and trusted tap cases passed");
}
main().catch(error => { console.error(error); process.exitCode = 1; });
