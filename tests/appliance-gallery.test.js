/** Browser checks for scenario coverage and real card interactions. */
import { createFixtureHass, settleCards, walkElements } from "./appliance-gallery.js";
import { APPLIANCE_TYPES, resolveDeviceEntities } from "../custom_components/candy/frontend/resolver.js";

export async function runGalleryTests() {
  const gallery = window.candyGallery;
  let checks = 0;
  function check(value, message) {
    if (!value) throw new Error(message);
    checks++;
  }
  check(gallery?.ready, "Gallery did not finish rendering");
  const base = document.querySelector("ha-demo").hass;
  const enumByFamily = { oven: "OvenState", wine_cooler: "WineCoolerState" };
  for (const family of Object.values(APPLIANCE_TYPES)) {
    const scenarios = gallery.scenarios.filter((scenario) => scenario.family === family);
    for (const state of new Set([...gallery.fixtures.enums[enumByFamily[family] || "MachineState"], "unknown", "unavailable"])) {
      check(scenarios.some((scenario) => scenario.label === state), family + " lacks " + state);
    }
    for (const scenario of scenarios) {
      const hass = createFixtureHass(base, gallery.fixtures, scenario);
      check(resolveDeviceEntities(hass, scenario.id).applianceType === family, "Incorrect family detection: " + scenario.id);
    }
  }
  check(!gallery.scenarios.some((scenario) => scenario.family === "washing_machine" && scenario.phase === "Drying"), "Standalone washer has a drying scenario");
  check(gallery.scenarios.some((scenario) => scenario.family === "washer_dryer" && scenario.phase === "Drying"), "Washer-dryer lacks drying phase");
  const errors = walkElements(gallery.root).filter((element) => ["hui-error-card", "hui-warning", "ha-alert"].includes(element.localName));
  check(errors.length === 0, "Card rendering errors: " + errors.map((item) => item.textContent || item.shadowRoot?.textContent).join("; "));
  check(gallery.entries.every((entry) => entry.card._entries.length > 1), "An appliance card is empty");
  function entry(family, label) {
    return gallery.entries.find((item) => item.scenario.family === family && item.scenario.label === label);
  }
  const running = entry("washing_machine", "Running");
  const overview = walkElements(running.card).find((item) => item.localName === "candy-overview-card");
  const load = overview.shadowRoot.querySelector(".chip");
  check(load.textContent.includes("8") && load.textContent.includes("kg") && !load.hidden, "Running washer lacks max load: " + load.textContent);
  check(load.getBoundingClientRect().height >= 44, "Load chip has a small touch target");
  load.focus();
  check(overview.shadowRoot.activeElement === load, "Load chip is not keyboard accessible");
  load.click();
  check(gallery.root.querySelector("dialog").open, "Entity dialog does not open");
  gallery.root.querySelector("dialog").close();
  const unknown = entry("washing_machine", "Unknown load");
  const unknownOverview = walkElements(unknown.card).find((item) => item.localName === "candy-overview-card");
  check(![...unknownOverview.shadowRoot.querySelectorAll(".chip:not([hidden])")].some((chip) => chip.textContent.includes("Max. load")), "Unknown load appears as valid capacity");
  const paused = entry("washing_machine", "Paused");
  check(paused.hass.states["button.preview_wash_resume_button"].state === "unknown", "Resume is unavailable while paused");
  await paused.hass.callService("button", "press", {}, { entity_id: "button.preview_wash_resume_button" });
  check(paused.hass.states["sensor.preview_washing_machine"].state === "Running", "Resume does not update the simulated machine");
  check(paused.hass.states["button.preview_wash_pause_button"].state === "unknown", "Pause does not become available after resume");
  check(paused.hass.states["button.preview_wash_resume_button"].state === "unavailable", "Resume stays available after resuming");
  await paused.hass.callService("button", "press", {}, { entity_id: "button.preview_wash_stop_button" });
  check(paused.hass.states["select.preview_wash_program_select"].state === "Cottons", "Program control does not recover after stop");
  const idle = entry("washing_machine", "Idle");
  await idle.hass.callService("select", "select_option", { option: "Delicates" }, { entity_id: "select.preview_wash_program_select" });
  check(idle.hass.states["select.preview_wash_program_select"].state === "Delicates", "Program selection did not update");
  const due = entry("washing_machine", "Maintenance due");
  const reset = due.card._entries.find((item) => item.config.card?.entity === "button.preview_wash_maint_full_checkup_reset").element;
  const counter = due.card._entries.find((item) => item.config.card?.entity === "sensor.preview_wash_maint_full_checkup").element;
  check(reset.getGridOptions().columns === 12, "Maintenance action is too narrow for its label: " + JSON.stringify(reset._config));
  const resetCard = walkElements(reset).find((item) => item.localName === "ha-card");
  const counterCard = walkElements(counter).find((item) => item.localName === "ha-card");
  check(getComputedStyle(resetCard).background !== getComputedStyle(counterCard).background, "Maintenance action looks like its counter");
  check(parseFloat(getComputedStyle(resetCard).borderTopWidth) >= 2, "Maintenance action lacks a clear button border");
  await due.hass.callService("button", "press", {}, { entity_id: "button.preview_wash_maint_full_checkup_reset" });
  check(due.hass.states["sensor.preview_wash_maint_full_checkup"].state === "60", "Maintenance reset does not update its counter");
  const single = entry("wine_cooler", "Single zone");
  check(!single.hass.states["sensor.preview_wine_cooler_lower_temperature"], "Single-zone cooler exposes the lower zone");
  const family = gallery.root.querySelector("#family");
  const scenario = gallery.root.querySelector("#scenario");
  family.value = "oven";
  scenario.value = "Heating";
  gallery.applyFilters();
  check(gallery.entries.filter((item) => !item.wrapper.hidden).length === 1, "Appliance/state filters do not intersect");
  family.value = "all";
  scenario.value = "Idle";
  gallery.applyFilters();
  check(gallery.entries.filter((item) => !item.wrapper.hidden).length === 5, "Idle filter has incorrect coverage");
  gallery.root.querySelector("#compact").checked = true;
  await gallery.render();
  check(gallery.entries.every((item) => item.card.getCardSize() === 2), "Compact mode did not reach each card");
  await settleCards(gallery.root);
  check(!walkElements(gallery.root).some((item) => item.localName === "hui-error-card"), "Compact mode has rendering errors");
  gallery.root.querySelector("#compact").checked = false;
  await gallery.render();
  return { checks, scenarios: gallery.scenarios.length, families: Object.values(APPLIANCE_TYPES).length };
}
