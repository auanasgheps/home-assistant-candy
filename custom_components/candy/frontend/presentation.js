/** Shared native presentation for every appliance layout. */
import { localize } from "./i18n.js";
import { getEntityDisplayName } from "./resolver.js";
import { buildOverview } from "./overview-config.js";

const LABEL_KEYS = {
  wash_maint_full_checkup: "checkup_due",
  wash_maint_limescale: "limescale_due",
  wash_maint_filter: "filter_due",
  dishwasher_maint_full_checkup: "checkup_due",
  dishwasher_maint_limescale: "limescale_due",
  dishwasher_maint_filter: "filter_due",
  wash_program: "program",
  wash_program_select: "program",
  dryer_program_select: "program",
  tumble_program: "program",
  wash_cycle_status: "phase",
  tumble_cycle_status: "phase",
  dishwasher_cycle_status: "phase",
  wash_remaining_time: "remaining",
  tumble_remaining_time: "remaining",
  wash_temperature: "temperature",
  wash_temp_select: "temperature",
  wash_spin_speed: "spin",
  wash_spin_select: "spin",
  wash_soil_level: "soil",
  wash_soil_select: "soil",
  wash_delay_number: "delay",
  dryer_delay_number: "delay",
  dishwasher_delay_number: "delay",
  wash_estimated_duration: "duration",
  wash_cycle_capacity: "capacity",
  wash_steam_switch: "steam",
  wash_scheduled_start: "scheduled_start",
  wash_scheduled_finish: "scheduled_finish",
  wash_liquid_detergent: "liquid_dose",
  wash_powder_detergent: "powder_dose",
  wash_detergent_cycles: "detergent_cycles",
  wash_softener_cycles: "softener_cycles",
  wash_start_button: "start",
  dryer_start_button: "start",
  wash_pause_button: "pause",
  dryer_pause_button: "pause",
  wash_resume_button: "resume",
  dryer_resume_button: "resume",
  wash_stop_button: "stop",
  dryer_stop_button: "stop",
};

const DEFAULT_NAMES = {
  checkup_due: ["Check-up maintenance remaining cycles"],
  limescale_due: ["Limescale maintenance remaining cycles"],
  filter_due: ["Filter maintenance remaining cycles"],
  program: ["Wash program", "Dryer program"],
  phase: ["Wash cycle status", "Dryer cycle status", "Cycle status"],
  remaining: ["Wash cycle remaining time", "Dryer cycle remaining time"],
  temperature: ["Wash temperature"],
  spin: ["Wash spin speed"],
  soil: ["Wash stain level"],
  delay: ["Wash delay", "Delay"],
  duration: ["Estimated cycle duration"],
  capacity: ["Wash max cycle capacity"],
  steam: ["Wash steam"],
  start: ["Start wash", "Start drying"],
  pause: ["Pause wash", "Pause drying"],
  resume: ["Resume wash", "Resume drying"],
  stop: ["Stop wash", "Stop drying"],
  scheduled_start: ["Wash scheduled start"],
  scheduled_finish: ["Wash scheduled finish"],
  liquid_dose: ["Wash liquid detergent dose"],
  powder_dose: ["Wash powder detergent dose"],
  detergent_cycles: ["Detergent remaining cycles"],
  softener_cycles: ["Softener remaining cycles"],
};

function entityName(hass, entity, resolved) {
  const entry = hass.entities?.[entity];
  const name = getEntityDisplayName(hass, entity);
  const registryKey = hass.entities?.[entity]?.translation_key;
  const key = registryKey || Object.keys(resolved.byKey)
    .find((key) => resolved.byKey[key] === entity)?.split(".")[1];
  const labelKey = LABEL_KEYS[key];
  const domain = entity.split(".")[0];
  const originalName = entry?.original_name || hass.localize?.(`component.candy.entity.${domain}.${key}.name`);
  if (entity === resolved.mainSensor) {
    const isDefaultStatus = !entry?.name || name === originalName ||
      name.toLowerCase() === resolved.applianceType.replaceAll("_", " ");
    return isDefaultStatus ? localize(hass, "label_status") : name;
  }
  const isDefault = !entry?.name || name === originalName || DEFAULT_NAMES[labelKey]?.includes(name);
  return labelKey && isDefault ? localize(hass, `label_${labelKey}`) : name;
}

function rowCard(cards) {
  const entities = cards.map((card) => {
    const row = { entity: card.entity, name: card.name };
    return card.visibility?.length
      ? { type: "conditional", conditions: card.visibility, row }
      : row;
  });
  const card = {
    type: "entities",
    entities,
    show_header_toggle: false,
    state_color: true,
    grid_options: { columns: 12, rows: "auto" },
  };
  if (cards.every((item) => item.visibility?.length)) {
    card.visibility = [{
      condition: "or",
      conditions: cards.map((item) => ({
        condition: "and",
        conditions: item.visibility,
      })),
    }];
  }
  return card;
}

/** Keep native actions and state formatting while reducing visual repetition. */
export function presentCards(cards, hass, resolved, config) {
  const presented = [];
  const main = cards.find((card) => card.entity === resolved.mainSensor);
  const overview = main ? buildOverview({ ...main, name: entityName(hass, main.entity, resolved) }, hass, resolved, config, entityName, cards[0].icon) : null;
  const chipEntities = new Set(overview?.chips.filter((chip) => chip.entity.startsWith("sensor.")).map((chip) => chip.entity));
  for (const entity of overview?.program_entities || []) {
    if (entity.startsWith("sensor.")) {
      chipEntities.add(entity);
    }
  }
  let rows = [];
  let maintenanceSection = false;
  const flushRows = () => {
    if (rows.length) {
      presented.push(surfaceCard(rowCard(rows), rows.some((row) => row.entity.startsWith("select.")) ? "violet" : "teal"));
      rows = [];
    }
  };
  for (const original of cards) {
    if (original.entity && chipEntities.has(original.entity)) {
      continue;
    }
    const card = { ...original };
    if (card.type === "heading") {
      maintenanceSection = card.icon === "mdi:wrench";
    }
    if (card.entity) {
      card.name = entityName(hass, card.entity, resolved);
    }
    if (card.badges) {
      card.badges = card.badges.map((badge) => ({
        ...badge, name: entityName(hass, badge.entity, resolved),
      }));
    }
    if (card.type === "statistics-graph") {
      card.entities = card.entities.map((entity) => ({
        entity, name: entityName(hass, entity, resolved),
      }));
    }
    const domain = card.entity?.split(".")[0];
    if (overview && card.entity === resolved.mainSensor) {
      flushRows();
      presented.push(overview);
      continue;
    }
    const isProgramSelect = domain === "select" && Object.entries(resolved.byKey)
      .some(([key, entity]) => entity === card.entity && key.endsWith("_program_select"));
    if (isProgramSelect) {
      flushRows();
      card.features = [{ type: "select-options", style: "dropdown" }];
      card.hide_state = true;
      card.grid_options = { columns: 12, rows: "auto" };
      presented.push(surfaceCard(card, "violet"));
      continue;
    }
    if (card.type === "tile" && ["select", "switch", "light"].includes(domain)) {
      rows.push(card);
      continue;
    }
    flushRows();
    if (card.type === "tile" && domain === "number") {
      card.features_position = "inline";
      card.hide_state = true;
      card.grid_options = { columns: 12, rows: "auto" };
    }
    if (card.type === "tile" && domain === "button") {
      card.hide_state = true;
      card.icon_tap_action = card.tap_action;
      card.hold_action = { action: "more-info" };
      if (maintenanceSection) {
        const key = hass.entities[card.entity].translation_key;
        card.color = "teal";
        card.icon = key.includes("reset") ? "mdi:restart"
          : key.includes("checkup") ? "mdi:stethoscope" : "mdi:spray-bottle";
        card.grid_options = { columns: 12, rows: "auto" };
      }
    }
    const accent = domain === "button"
      ? maintenanceSection ? "maintenance" : card.entity.includes("stop") ? "red" : card.entity.includes("pause") ? "amber" : "blue"
      : domain === "number" ? "violet" : "blue";
    presented.push(card.type === "tile" ? surfaceCard(card, accent) : card);
  }
  flushRows();
  return presented;
}

function surfaceCard(card, accent) {
  return {
    type: "custom:candy-surface-card", card, accent,
    grid_options: card.grid_options, visibility: card.visibility,
  };
}
