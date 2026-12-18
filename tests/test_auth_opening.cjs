const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const script = fs.readFileSync(path.join(__dirname, "../static/auth-opening.js"), "utf8");

function harness({ reduced = false, hidden = true, error = false, register = false, focused = false } = {}) {
  const events = new Map();
  const timers = new Map();
  let nextTimer = 1, observe;
  function element(classes = []) {
    const set = new Set(classes);
    return {
      classList: { contains: x => set.has(x), add: x => set.add(x), remove: x => set.delete(x) },
      children: [], style: { setProperty() {} }, listeners: {}, inert: false,
      append(...nodes) { this.children.push(...nodes); for(const n of nodes)n.parent=this; },
      remove() { this.parent.children=this.parent.children.filter(x=>x!==this); },
      setAttribute() {}, cloneNode() { return element(); },
      addEventListener(k,f) { this.listeners[k]=f; },
      removeEventListener(k) { delete this.listeners[k]; },
      getBoundingClientRect() { return { left: 100, top: 50, width: 460, height: 580 }; },
      contains(x) { return focused && x === document.activeElement; },
      focus() { this.focused = true; },
    };
  }
  const gate = element(hidden ? ["hidden"] : []);
  const card = element();
  const brand = element();
  const field = element();
  const message = element(error ? [] : ["hidden"]);
  const registerForm = element(register ? [] : ["hidden"]);
  brand.querySelector = () => element();
  card.querySelector = () => brand;
  gate.querySelector = selector => ({
    ".auth-card": card, "#authMessage": message, "#authRegisterForm": registerForm,
    ".auth-form:not(.hidden) input": field,
  })[selector];
  const document = { getElementById: () => gate, createElement: () => element(),
    activeElement: {}, visibilityState: "visible", addEventListener() {} };
  const mq = { matches: reduced, addEventListener(k, fn) { this.change = fn; } };
  const window = {
    matchMedia: () => mq,
    setTimeout(fn) { const id=nextTimer++; timers.set(id,fn); return id; },
    clearTimeout(id) { timers.delete(id); },
    addEventListener(k,fn) { events.set(k,fn); },
    removeEventListener(k) { events.delete(k); },
  };
  class MutationObserver { constructor(fn) { observe=fn; } observe() {} }
  vm.runInNewContext(script, { document, window, MutationObserver });
  const show=()=>{gate.classList.remove("hidden");observe();};
  const hide=()=>{gate.classList.add("hidden");observe();};
  const overlay=()=>gate.children[0];
  return { gate, card, mq, field, timers, events, show, hide, overlay, observe };
}

test("authenticated/hidden gate has no overlay, unauthenticated opens once", () => {
  const d=harness(); assert.equal(d.overlay(),undefined); assert.equal(d.card.inert,false);
  d.show(); assert.ok(d.overlay()); assert.equal(d.card.inert,true);
  d.overlay().children[2].listeners.click();
  assert.equal(d.overlay(),undefined); assert.equal(d.card.inert,false); assert.equal(d.field.focused,true);
  d.hide(); d.show(); assert.equal(d.overlay(),undefined);
});
test("timeout, auth success, hidden gate, resize each clean up completely", () => {
  for (const end of [
    d=>[...d.timers.values()][0](),
    d=>{d.gate.classList.add("auth-success");d.observe();},
    d=>d.hide(),
    d=>d.events.get("resize")(),
    d=>{d.mq.matches=true;d.mq.change();},
  ]) {
    const d=harness({hidden:false}); assert.ok(d.overlay());
    end(d); assert.equal(d.overlay(),undefined); assert.equal(d.card.inert,false);
    assert.equal(d.gate.classList.contains("dominium-opening-active"),false);
    assert.equal(d.timers.size,0);
  }
});
test("reduced motion, current focus, login errors and registration bypass intro", () => {
  for (const options of [{reduced:true},{focused:true},{error:true},{register:true}]) {
    const d=harness({hidden:false,...options}); assert.equal(d.overlay(),undefined);
    assert.equal(d.card.inert,false);
  }
});
