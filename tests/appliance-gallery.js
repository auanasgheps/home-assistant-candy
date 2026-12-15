/** Interactive fixtures rendered by the current card and native HA frontend. */
import "../custom_components/candy/frontend/candy-dashboard.js";
import { APPLIANCE_TYPES } from "../custom_components/candy/frontend/resolver.js";

const FAMILIES = {
  washing_machine: { name: "Washing machine", enum: "MachineState", phase: "WashProgramState", prefix: "wash", program: "Cottons", icon: "mdi:washing-machine" },
  washer_dryer: { name: "Washer-dryer", enum: "MachineState", phase: "WashProgramState", prefix: "wash", program: "Wash & Dry", icon: "mdi:washing-machine" },
  tumble_dryer: { name: "Tumble dryer", enum: "MachineState", phase: "DryerProgramState", prefix: "tumble", program: "Cottons", icon: "mdi:tumble-dryer" },
  dishwasher: { name: "Dishwasher", enum: "MachineState", phase: "DishwasherProgramPhase", prefix: "dishwasher", program: "Eco", icon: "mdi:dishwasher" },
  oven: { name: "Oven", enum: "OvenState", program: "2", icon: "mdi:stove" },
  wine_cooler: { name: "Wine cooler", enum: "WineCoolerState", program: "Red wine", icon: "mdi:fridge-outline" },
};
const OFFLINE = new Set(["Off", "unknown", "unavailable"]);
const READY = new Set(["Idle", "Finished"]);
const LOCKED = new Set(["Running", "Paused", "Error", "Sending command", "Delayed start selection", "Delayed start programmed"]);

export function buildScenarios(fixtures) {
  const scenarios = [];
  function add(family, label, state, phase, warning) {
    scenarios.push({ id: family + ":" + label, family, label, state, phase, warning });
  }
  for (const family of Object.values(APPLIANCE_TYPES)) {
    const spec = FAMILIES[family];
    for (const state of new Set(fixtures.enums[spec.enum])) {
      add(family, state, state, state === "Running" ? family === "tumble_dryer" ? "Running" : "Wash" : "Stopped", "");
    }
    if (["washing_machine", "washer_dryer", "dishwasher"].includes(family)) {
      add(family, "Sending command", "Sending command", "Stopped", "");
    }
    for (const state of ["unknown", "unavailable"]) add(family, state, state, "Stopped", "");
    for (const phase of fixtures.enums[spec.phase] || []) {
      if (family === "washing_machine" && phase === "Drying") continue;
      const state = ["End", "Finished"].includes(phase) ? "Finished" : phase === "Error" ? "Error" : phase === "Stopped" ? "Idle" : "Running";
      add(family, "Phase: " + phase, state, phase, "");
    }
    if (["washing_machine", "washer_dryer"].includes(family)) {
      for (const warning of ["Maintenance due", "Detergent empty", "Softener empty", "Detergent reserve", "Softener reserve", "Remote control off", "Unknown load", "Long program name"]) {
        add(family, warning, warning === "Unknown load" || warning === "Long program name" ? "Running" : "Idle", "Wash", warning);
      }
    } else if (family === "tumble_dryer") {
      for (const warning of ["Clean filter", "Water tank full", "Door open", "Remote control off", "Long program name"]) add(family, warning, "Idle", "Stopped", warning);
    } else if (family === "dishwasher") {
      for (const warning of ["Maintenance due", "Salt empty", "Rinse aid empty", "Door open", "Cleaning due", "Remote control off"]) add(family, warning, "Idle", "Stopped", warning);
    } else if (family === "wine_cooler") {
      add(family, "Light on", "On", "", "Light on");
      add(family, "Single zone", "On", "", "Single zone");
    }
  }
  return scenarios;
}

function familyKeys(fixtures, family) {
  const prefixes = family === "tumble_dryer" ? ["tumble_", "dryer_"] : [FAMILIES[family].prefix ? FAMILIES[family].prefix + "_" : family + "_"];
  const extras = family === "tumble_dryer" ? ["clean_filter", "water_tank_full", "door", "remote_control"] : ["washing_machine", "washer_dryer", "dishwasher"].includes(family) ? ["remote_control"] : [];
  const keys = fixtures.keys.filter((key) => {
    const name = key.split(".")[1];
    return prefixes.some((prefix) => name.startsWith(prefix)) || extras.includes(name);
  });
  if (family === "washing_machine") {
    return keys.filter((key) => !["wash_program_type", "wash_dry_select", "wash_dry_target", "wash_dry_total_cycles"].includes(key.split(".")[1]));
  }
  return keys;
}

function entityIcon(key, spec) {
  if (key.includes("temperature") || key.includes("temp_select")) return "mdi:thermometer";
  if (key.includes("spin")) return "mdi:rotate-right";
  if (key.includes("capacity")) return "mdi:weight-kilogram";
  if (/time|duration|delay|scheduled/.test(key)) return "mdi:clock-outline";
  if (key.includes("pause")) return "mdi:pause-circle-outline";
  if (key.includes("stop")) return "mdi:stop-circle-outline";
  if (key.includes("button") || key.includes("resume")) return "mdi:play-circle-outline";
  if (key.includes("maint") || key.includes("filter")) return "mdi:wrench";
  if (key.includes("error") || key.includes("empty")) return "mdi:alert-circle-outline";
  if (key.includes("remote")) return "mdi:wifi";
  if (key.includes("light")) return "mdi:lightbulb";
  return spec.icon;
}

function entityValue(domain, key, spec, scenario, strings) {
  const attributes = { icon: entityIcon(key, spec) };
  let state = "0";
  if (domain === "binary_sensor" || domain === "switch" || domain === "light") state = "off";
  if (key === "remote_control") state = scenario.warning === "Remote control off" ? "off" : "on";
  if (key.includes("program") && !key.includes("type")) {
    state = domain === "sensor" && spec.prefix === "tumble" ? "3" : spec.program;
    if (domain === "sensor" && spec.prefix === "tumble") attributes.program_name = spec.program;
  }
  if (key.endsWith("cycle_status")) state = scenario.phase;
  if (key.includes("error")) state = scenario.state === "Error" ? "E03" : "0";
  if (key.includes("temperature") || key.includes("temp_select")) {
    state = scenario.family === "oven" ? scenario.state === "Heating" ? "180" : "25" : scenario.family === "wine_cooler" ? key.includes("lower") ? "12" : "16" : "40";
    attributes.unit_of_measurement = "°C";
  }
  if (key.includes("spin")) { state = "1000"; attributes.unit_of_measurement = "rpm"; }
  if (key.includes("remaining_time") || key.includes("estimated_duration")) {
    state = key.includes("estimated") ? "117" : scenario.state === "Finished" ? "0" : "57";
    attributes.unit_of_measurement = "min";
    attributes.device_class = "duration";
  }
  if (key.includes("scheduled_finish")) {
    state = new Date(Date.now() + 57 * 60000).toISOString();
    attributes.device_class = "timestamp";
  }
  if (key.includes("capacity")) { state = "8"; attributes.unit_of_measurement = "kg"; }
  if (key.includes("maint_") && domain === "sensor") { state = scenario.warning === "Maintenance due" ? "0" : "20"; attributes.unit_of_measurement = "cycles"; }
  if (key.includes("total_cycles") || key.includes("lifetime_cycles")) state = "120";
  if (key === "wash_program_type") state = "wash_and_dry";
  if (key.includes("dry_select") || key.includes("dry_target")) state = "cupboard_dry";
  if (key.includes("level_select") || key === "tumble_dry_level") state = "store_dry";
  if (key === "wash_liquid_detergent" || key === "wash_powder_detergent") state = "2/4";
  if (key.includes("lower_program")) state = "White wine";
  if (domain === "select") {
    attributes.options = strings.state ? Object.keys(strings.state) : key.includes("program") && !key.includes("type") ? [state, "Synthetics", "Delicates"] : [state, "0"];
    if (!attributes.options.includes(state)) state = attributes.options[0];
  }
  if (domain === "number") { state = "0"; Object.assign(attributes, { min: 0, max: 24, step: 1, mode: "box", unit_of_measurement: "h" }); }
  if (domain === "button") state = "unknown";
  const warnings = {
    "Detergent empty": "wash_detergent_empty", "Softener empty": "wash_softener_empty",
    "Detergent reserve": "wash_detergent_reserve", "Softener reserve": "wash_softener_reserve",
    "Clean filter": "clean_filter", "Water tank full": "water_tank_full",
    "Salt empty": "dishwasher_salt_empty", "Rinse aid empty": "dishwasher_rinse_aid_empty",
    "Cleaning due": "dishwasher_maint_clean", "Light on": "wine_cooler_light",
  };
  if (warnings[scenario.warning] === key || scenario.warning === "Door open" && ["door", "dishwasher_door"].includes(key)) state = "on";
  if (scenario.warning === "Unknown load" && key === "wash_cycle_capacity") state = "unknown";
  if (scenario.warning === "Long program name" && key.includes("program") && !key.includes("type")) {
    const name = "Cottons and everyday synthetics — gentle care with extra rinsing and cupboard drying";
    if (domain === "sensor" && spec.prefix === "tumble") attributes.program_name = name;
    else state = name;
    if (attributes.options) attributes.options.unshift(name);
  }
  if (OFFLINE.has(scenario.state) && !(scenario.family === "wine_cooler" && scenario.state === "Off") && !key.includes("maint_") && !key.includes("total_cycles")) state = scenario.state === "unknown" ? "unknown" : "unavailable";
  return { state, attributes };
}

function updateActionAvailability(hass, scenario) {
  const remote = Object.entries(hass.entities).find(([, entry]) => entry.translation_key === "remote_control");
  const door = Object.entries(hass.entities).find(([, entry]) => ["door", "dishwasher_door"].includes(entry.translation_key));
  const canControl = !OFFLINE.has(scenario.state) && scenario.state !== "Sending command" && (!remote || hass.states[remote[0]].state === "on");
  for (const [id, entry] of Object.entries(hass.entities)) {
    const key = entry.translation_key;
    if (!id.startsWith("button.")) continue;
    let available = canControl;
    if (key.includes("maint_") && key.endsWith("reset")) available = true;
    else if (key.includes("start_button")) available &&= READY.has(scenario.state) && (!door || hass.states[door[0]].state === "off");
    else if (key.includes("pause_button")) available &&= scenario.state === "Running";
    else if (key.includes("resume_button")) available &&= scenario.state === "Paused";
    else if (key.includes("resume_good_night")) available &&= scenario.phase === "Good Night rinse hold";
    else if (key.includes("stop_button")) available &&= scenario.family === "dishwasher" ? ["Running", "Paused"].includes(scenario.state) : !["Idle", "Off"].includes(scenario.state);
    else if (key.includes("anti_crease_cancel")) available &&= scenario.state === "Finished";
    else if (key.includes("open_door")) available &&= READY.has(scenario.state);
    else if (key.includes("reset_warnings")) available &&= ["Clean filter", "Water tank full"].includes(scenario.warning);
    else available &&= scenario.state === "Idle";
    hass.states[id].state = available ? "unknown" : "unavailable";
  }
  for (const [id, entry] of Object.entries(hass.entities)) {
    if (!/^(select|number|switch)\./.test(id)) continue;
    const state = hass.states[id];
    if (LOCKED.has(scenario.state) || !canControl) {
      if (!["unknown", "unavailable"].includes(state.state)) hass._previewControlValues.set(id, state.state);
      state.state = "unavailable";
    } else if (state.state === "unavailable") state.state = hass._previewControlValues.get(id);
  }
}

export function createFixtureHass(base, fixtures, scenario) {
  const spec = FAMILIES[scenario.family];
  const deviceId = scenario.id;
  const hass = { ...base, language: "en", entities: {}, states: {}, devices: {}, _previewControlValues: new Map() };
  hass.devices[deviceId] = { id: deviceId, name: spec.name, name_by_user: spec.name, manufacturer: "Candy", model: "Simulated family", identifiers: [], labels: [] };
  const keys = ["sensor." + scenario.family, ...familyKeys(fixtures, scenario.family)];
  for (const fullKey of new Set(keys)) {
    const [domain, key] = fullKey.split(".");
    if (scenario.warning === "Single zone" && key.includes("lower")) continue;
    const strings = fixtures.entityStrings[domain]?.[key] || {};
    const name = strings.name || key.replaceAll("_", " ");
    const id = domain + ".preview_" + key;
    hass.entities[id] = { entity_id: id, translation_key: key, device_id: deviceId, platform: "candy", original_name: name, has_entity_name: true, labels: [] };
    const value = key === scenario.family ? { state: scenario.state, attributes: { icon: spec.icon, remaining_minutes: 57, remote_control: scenario.warning !== "Remote control off" } } : entityValue(domain, key, spec, scenario, strings);
    hass.states[id] = { ...value, entity_id: id, last_changed: new Date().toISOString(), last_updated: new Date().toISOString() };
    hass.states[id].attributes.friendly_name = spec.name + " " + name;
  }
  updateActionAvailability(hass, scenario);
  hass.formatEntityState = (state) => {
    const key = hass.entities[state.entity_id]?.translation_key;
    const domain = state.entity_id.split(".")[0];
    return fixtures.entityStrings[domain]?.[key]?.state?.[state.state] || base.formatEntityState(state);
  };
  return hass;
}

export function walkElements(root) {
  return [...(root.shadowRoot ? walkElements(root.shadowRoot) : []), ...[...root.querySelectorAll("*")].flatMap((element) => [element, ...(element.shadowRoot ? walkElements(element.shadowRoot) : [])])];
}

function visible(conditions, hass) {
  return (conditions || []).every((condition) => {
    if (condition.condition === "or") return condition.conditions.some((item) => visible([item], hass));
    if (condition.condition === "and") return visible(condition.conditions, hass);
    if (condition.condition !== "state") throw new Error("Unsupported preview condition: " + condition.condition);
    const state = hass.states[condition.entity]?.state || "unavailable";
    if (condition.state !== undefined) return [condition.state].flat().includes(state);
    return ![condition.state_not].flat().includes(state);
  });
}

export async function settleCards(root) {
  for (let frame = 0; frame < 6; frame++) await new Promise((resolve) => setTimeout(resolve, 40));
  await Promise.all(walkElements(root).map((element) => element.updateComplete));
}

async function installNativeHelpers() {
  const helpers = await window.loadCardHelpers();
  window.loadCardHelpers = async () => ({
    ...helpers,
    createCardElement(config) {
      if (config.type !== "entities") return helpers.createCardElement(config);
      // Native conditional rows subscribe to a HA backend. Filter their existing
      // conditions locally and pass the visible rows to the real entities card.
      const wrapper = document.createElement("div");
      let child;
      let previous;
      Object.defineProperty(wrapper, "hass", { set(hass) {
        const entities = config.entities.filter((row) => row.type !== "conditional" || visible(row.conditions, hass)).map((row) => row.type === "conditional" ? row.row : row);
        const signature = JSON.stringify(entities);
        if (!child) {
          child = helpers.createCardElement({ ...config, entities });
          wrapper.append(child);
        } else if (signature !== previous) child.setConfig({ ...config, entities });
        previous = signature;
        child.hass = hass;
      } });
      return wrapper;
    },
  });
}

async function fetchText(path) {
  const response = await fetch(path);
  if (!response.ok) throw new Error("Could not load " + path + ": HTTP " + response.status);
  return response.text();
}

async function waitForDemo() {
  history.replaceState(null, "", "/lovelace/0");
  window.dispatchEvent(new CustomEvent("location-changed"));
  const deadline = Date.now() + 60000;
  while (Date.now() < deadline) {
    const demo = document.querySelector("ha-demo");
    if (demo?.hass && demo.shadowRoot && window.loadCardHelpers) return demo;
    await new Promise((resolve) => setTimeout(resolve, 100));
  }
  throw new Error("Home Assistant demo did not initialize within 60 seconds. Check that demo.home-assistant.io is reachable.");
}

export async function startGallery() {
  const [demo, templateText, fixtureText] = await Promise.all([waitForDemo(), fetchText("/tests/appliance-gallery.html"), fetchText("/fixtures.json")]);
  const fixtures = JSON.parse(fixtureText);
  await installNativeHelpers();
  const template = new DOMParser().parseFromString(templateText, "text/html").querySelector("template");
  const root = document.createElement("div");
  root.append(template.content.cloneNode(true));
  demo.shadowRoot.querySelector("home-assistant-main").style.display = "none";
  demo.shadowRoot.append(root);
  const query = (selector) => root.querySelector(selector);
  const scenarios = buildScenarios(fixtures);
  const entries = [];
  for (const [family, spec] of Object.entries(FAMILIES)) query("#family").add(new Option(spec.name, family));
  for (const label of new Set(scenarios.map((scenario) => scenario.label))) query("#scenario").add(new Option(label, label));
  let revision = 0;

  function applyFilters() {
    let count = 0;
    for (const entry of entries) {
      entry.wrapper.hidden = !(query("#family").value === "all" || query("#family").value === entry.scenario.family) || !(query("#scenario").value === "all" || query("#scenario").value === entry.scenario.label);
      if (!entry.wrapper.hidden) count++;
    }
    query("#count").textContent = count + " of " + scenarios.length + " scenarios · 6 appliance families";
  }

  function showEntity(entry, entityId) {
    const dialog = query("dialog");
    query("#entity-title").textContent = entry.hass.states[entityId]?.attributes.friendly_name || entityId;
    dialog.querySelector("pre").textContent = JSON.stringify(entry.hass.states[entityId], null, 2);
    dialog.showModal();
  }

  function updateEntry(entry) {
    entry.card.hass = entry.hass;
    entry.wrapper.querySelector("pre").textContent = JSON.stringify(entry.hass.states, null, 2);
    return settleCards(entry.card);
  }

  async function simulateService(entry, domain, service, data, target) {
    const id = [target?.entity_id || data?.entity_id].flat()[0];
    const state = entry.hass.states[id];
    if (!state) throw new Error("Preview service targets an unknown entity: " + id);
    if (state.state === "unavailable") throw new Error("Preview entity is unavailable: " + id);
    const key = entry.hass.entities[id].translation_key;
    if (domain === "button" && service === "press") {
      state.state = new Date().toISOString();
      if (key.includes("maint_") && key.endsWith("reset")) {
        const counter = "sensor.preview_" + key.replace(/_reset$/, "");
        entry.hass.states[counter].state = "60";
      } else if (key.includes("start") || key.includes("resume") || key.includes("pause") || key.includes("stop")) {
        entry.scenario = { ...entry.scenario, state: key.includes("pause") ? "Paused" : key.includes("stop") ? "Idle" : "Running" };
        entry.hass.states["sensor.preview_" + entry.scenario.family].state = entry.scenario.state;
        updateActionAvailability(entry.hass, entry.scenario);
      } else if (key.includes("reset_warnings")) {
        for (const item of ["clean_filter", "water_tank_full"]) entry.hass.states["binary_sensor.preview_" + item].state = "off";
        entry.scenario = { ...entry.scenario, warning: "" };
        updateActionAvailability(entry.hass, entry.scenario);
      } else if (key.includes("open_door")) entry.hass.states["binary_sensor.preview_dishwasher_door"].state = "on";
      else if (key.includes("anti_crease_cancel")) {
        entry.scenario = { ...entry.scenario, state: "Idle" };
        entry.hass.states["sensor.preview_" + entry.scenario.family].state = "Idle";
        updateActionAvailability(entry.hass, entry.scenario);
      } else if (!["wash_full_checkup", "wash_limescale_clean", "dishwasher_checkup_button"].includes(key)) throw new Error("Unsupported preview button: " + key);
    } else if (domain === "select" && service === "select_option") state.state = data.option;
    else if (domain === "number" && service === "set_value") state.state = String(data.value);
    else if (["switch", "light"].includes(domain) && ["turn_on", "turn_off", "toggle"].includes(service)) state.state = service === "toggle" ? state.state === "on" ? "off" : "on" : service === "turn_on" ? "on" : "off";
    else throw new Error("Unsupported preview service: " + domain + "." + service);
    query("#activity").textContent = "Simulated " + domain + "." + service + " for " + FAMILIES[entry.scenario.family].name + " · " + entry.scenario.label;
    await updateEntry(entry);
  }

  async function render() {
    const current = ++revision;
    query("#count").textContent = "Rendering appliance states…";
    query(".gallery-grid").replaceChildren();
    entries.length = 0;
    for (const scenario of scenarios) {
      const wrapper = document.createElement("article");
      wrapper.className = "scenario";
      wrapper.dataset.scenario = scenario.id;
      const heading = document.createElement("h2");
      heading.textContent = FAMILIES[scenario.family].name + " · " + scenario.label;
      const description = document.createElement("p");
      description.className = "description";
      description.textContent = "Status: " + scenario.state + (scenario.phase && scenario.phase !== "Stopped" ? " · Phase: " + scenario.phase : "") + (scenario.state === "Finished" ? " · Both finished codes share this label." : "");
      const card = document.createElement("candy-appliance-card");
      const hass = createFixtureHass(demo.hass, fixtures, scenario);
      const entry = { wrapper, card, hass, scenario: { ...scenario } };
      hass.callService = (domain, service, data, target) => simulateService(entry, domain, service, data, target);
      card.setConfig({ device_id: scenario.id, compact: query("#compact").checked, show_controls: query("#controls").checked, show_options: query("#options").checked, show_maintenance: query("#maintenance").checked });
      card.hass = hass;
      const details = document.createElement("details");
      const summary = document.createElement("summary");
      summary.textContent = "Inspect simulated entities";
      const pre = document.createElement("pre");
      pre.textContent = JSON.stringify(hass.states, null, 2);
      details.append(summary, pre);
      wrapper.append(heading, description, card, details);
      wrapper.addEventListener("hass-more-info", (event) => { event.stopPropagation(); showEntity(entry, event.detail.entityId); });
      query(".gallery-grid").append(wrapper);
      entries.push(entry);
    }
    applyFilters();
    await settleCards(root);
    if (current === revision) window.candyGallery.ready = true;
  }

  for (const id of ["family", "scenario"]) query("#" + id).addEventListener("change", applyFilters);
  for (const id of ["compact", "controls", "options", "maintenance"]) query("#" + id).addEventListener("change", () => { window.candyGallery.ready = false; void render(); });
  query("#width").addEventListener("change", () => query(".gallery").style.setProperty("--preview-width", query("#width").value + "px"));
  query("#theme").addEventListener("change", () => {
    const dark = query("#theme").value === "dark";
    demo._updateHass({ selectedTheme: { theme: "default", dark } });
    demo._applyTheme(dark);
  });
  query("#reset").addEventListener("click", () => { void render(); query("#activity").textContent = "All fixtures reset."; });
  window.candyGallery = { fixtures, scenarios, entries, root, render, applyFilters, ready: false };
  demo._updateHass({ selectedTheme: { theme: "default", dark: false } });
  demo._applyTheme(false);
  await render();
  return window.candyGallery;
}

window.addEventListener("unhandledrejection", (event) => {
  const message = "Appliance preview failed: " + event.reason;
  const activity = window.candyGallery?.root.querySelector("#activity");
  if (activity) activity.textContent = message;
  console.error(message);
});

void startGallery().catch((error) => {
  const alert = document.createElement("pre");
  alert.setAttribute("role", "alert");
  alert.textContent = "Appliance gallery could not load: " + error.stack;
  document.body.replaceChildren(alert);
  console.error(error);
});
