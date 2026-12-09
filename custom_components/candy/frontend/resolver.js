/**
 * Language-independent entity discovery for Candy devices using hass.entities.
 */

export const APPLIANCE_TYPES = {
  WASHING_MACHINE: "washing_machine",
  WASHER_DRYER: "washer_dryer",
  TUMBLE_DRYER: "tumble_dryer",
  DISHWASHER: "dishwasher",
  OVEN: "oven",
  WINE_COOLER: "wine_cooler",
};

/**
 * Resolve all enabled, visible Candy entities belonging to a device,
 * indexed by `${domain}.${translation_key}`.
 */
export function resolveDeviceEntities(hass, deviceId) {
  const byKey = {};
  let unnamedSensor = null;

  const entities = Object.values(hass?.entities || {});
  for (const entry of entities) {
    if (
      entry.device_id !== deviceId ||
      entry.platform !== "candy" ||
      entry.disabled_by ||
      entry.hidden_by ||
      entry.hidden
    ) {
      continue;
    }
    const domain = entry.entity_id.split(".")[0];
    if (entry.translation_key) {
      byKey[`${domain}.${entry.translation_key}`] = entry.entity_id;
    } else if (domain === "sensor" && !unnamedSensor) {
      unnamedSensor = entry.entity_id;
    }
  }

  const applianceType = detectApplianceType(byKey);
  const mainSensor = resolveMainSensor(applianceType, byKey, unnamedSensor);

  return {
    applianceType,
    mainSensor,
    byKey,
  };
}

function detectApplianceType(byKey) {
  if (byKey["sensor.washer_dryer"]) {
    return APPLIANCE_TYPES.WASHER_DRYER;
  }
  if (byKey["sensor.washing_machine"]) {
    return APPLIANCE_TYPES.WASHING_MACHINE;
  }
  if (
    byKey["sensor.tumble_dryer"] ||
    byKey["sensor.tumble_program"] ||
    byKey["sensor.tumble_cycle_status"]
  ) {
    return APPLIANCE_TYPES.TUMBLE_DRYER;
  }
  if (byKey["sensor.dishwasher"]) {
    return APPLIANCE_TYPES.DISHWASHER;
  }
  if (byKey["sensor.oven"]) {
    return APPLIANCE_TYPES.OVEN;
  }
  if (byKey["sensor.wine_cooler"]) {
    return APPLIANCE_TYPES.WINE_COOLER;
  }
  return null;
}

function resolveMainSensor(applianceType, byKey, unnamedSensor) {
  switch (applianceType) {
    case APPLIANCE_TYPES.WASHER_DRYER:
      return byKey["sensor.washer_dryer"];
    case APPLIANCE_TYPES.WASHING_MACHINE:
      return byKey["sensor.washing_machine"];
    case APPLIANCE_TYPES.TUMBLE_DRYER:
      return (
        byKey["sensor.tumble_dryer"] ||
        unnamedSensor ||
        byKey["sensor.tumble_cycle_status"] ||
        null
      );
    case APPLIANCE_TYPES.DISHWASHER:
      return byKey["sensor.dishwasher"];
    case APPLIANCE_TYPES.OVEN:
      return byKey["sensor.oven"];
    case APPLIANCE_TYPES.WINE_COOLER:
      return byKey["sensor.wine_cooler"];
    default:
      return null;
  }
}

export function getDeviceDisplayName(hass, deviceId, fallback) {
  const device = hass?.devices?.[deviceId];
  if (!device) {
    return fallback;
  }
  return device.name_by_user || device.name || fallback;
}

/** Return the localized entity name without its device prefix. */
export function getEntityDisplayName(hass, entityId) {
  const entry = hass?.entities?.[entityId];
  if (entry?.name) {
    return entry.name;
  }
  const state = hass?.states?.[entityId];
  const device = hass?.devices?.[entry?.device_id];
  const formatted = state && hass.formatEntityName
    ? hass.formatEntityName(state, { type: "entity" })
    : null;
  const name = formatted && ![device?.name, device?.name_by_user].includes(formatted)
    ? formatted
    : state?.attributes?.friendly_name || entry?.original_name || entityId;
  const prefixes = [device?.name_by_user, device?.name]
    .filter(Boolean)
    .sort((a, b) => b.length - a.length);
  for (const prefix of prefixes) {
    if (name.startsWith(`${prefix} `)) {
      return name.slice(prefix.length).trim();
    }
  }
  return name;
}
