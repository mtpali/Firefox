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
  const window = { isSecureContext: true, HTMLInputElement };
  let sequence = 0;
  const calls = [];
  class GeckoViewActorChild {
    static initLogging() { return { debug() {}, warn() {} }; }
    document = document;
    contentWindow = window;
    sendAsyncMessage(name) { calls.push(name); }
    sendQuery(name, { node }) {
      calls.push(name);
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
  console.log("10 actor tests passed. Android Autofill suggestions require device testing.");
}
main().catch(error => { console.error(error); process.exitCode = 1; });
