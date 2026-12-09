/**
 * Native Home Assistant Sections card builders for Candy appliances.
 */

import { localize } from "./i18n.js";
import {
  APPLIANCE_TYPES,
  getDeviceDisplayName,
  resolveDeviceEntities,
} from "./resolver.js";

const APPLIANCE_ICONS = {
  [APPLIANCE_TYPES.WASHING_MACHINE]: "mdi:washing-machine",
  [APPLIANCE_TYPES.WASHER_DRYER]: "mdi:washing-machine",
  [APPLIANCE_TYPES.TUMBLE_DRYER]: "mdi:tumble-dryer",
  [APPLIANCE_TYPES.DISHWASHER]: "mdi:dishwasher",
  [APPLIANCE_TYPES.OVEN]: "mdi:stove",
  [APPLIANCE_TYPES.WINE_COOLER]: "mdi:fridge-outline",
};

const WASH_OPTION_SWITCH_KEYS = [
  "switch.wash_steam_switch",
  "switch.wash_nfc_switch",
  "switch.wash_detergent_autodose",
  "switch.wash_softener_autodose",
  "switch.wash_extra_dose",
  "switch.wash_option_prewash",
  "switch.wash_option_hygiene",
  "switch.wash_option_anticrease",
  "switch.wash_option_goodnight",
  "switch.wash_option_rinse_1",
  "switch.wash_option_rinse_2",
  "switch.wash_option_rinse_3",
  "switch.wash_option_acquaplus",
];

const DISHWASHER_OPTION_SWITCH_KEYS = [
  "switch.dishwasher_eco_switch",
  "switch.dishwasher_half_load_switch",
  "switch.dishwasher_extra_dry_switch",
  "switch.dishwasher_three_in_one_switch",
  "switch.dishwasher_auto_door_switch",
];

export function normalizeConfig(config) {
  return {
    device_id: config?.device_id || "",
    title: config?.title || "",
    show_status: config?.show_status !== false,
    show_controls: config?.show_controls !== false,
    show_options: config?.show_options !== false,
    show_maintenance: config?.show_maintenance !== false,
    show_statistics: config?.show_statistics === true,
  };
}

function tileCard(entity, { columns = 6, features, visibility, tap_action } = {}) {
  const card = {
    type: "tile",
    entity,
    grid_options: { columns },
  };
  if (features && features.length > 0) {
    card.features = features;
  }
  if (visibility && visibility.length > 0) {
    card.visibility = visibility;
  }
  if (tap_action) {
    card.tap_action = tap_action;
  }
  return card;
}

function buttonTileCard(entity, { columns = 6, visibility } = {}) {
  return tileCard(entity, {
    columns,
    visibility,
    tap_action: {
      action: "perform-action",
      perform_action: "button.press",
      target: { entity_id: entity },
    },
  });
}

function subHeading(hass, titleKey, icon) {
  return {
    type: "heading",
    heading: localize(hass, titleKey),
    heading_style: "subtitle",
    icon,
  };
}

function activeVisibility(mainSensor) {
  if (!mainSensor) {
    return undefined;
  }
  return [
    {
      condition: "state",
      entity: mainSensor,
      state_not: ["off", "Off", "idle", "Idle", "unavailable", "unknown"],
    },
  ];
}

function notOffVisibility(mainSensor) {
  if (!mainSensor) {
    return undefined;
  }
  return [
    {
      condition: "state",
      entity: mainSensor,
      state_not: ["off", "Off", "unavailable", "unknown"],
    },
  ];
}

function availableVisibility(entity) {
  return [
    {
      condition: "state",
      entity,
      state_not: ["unavailable", "unknown"],
    },
  ];
}

function alertBadge(entity, state, color = "amber") {
  return {
    type: "entity",
    entity,
    show_name: true,
    show_state: false,
    color,
    visibility: [{ condition: "state", entity, state }],
  };
}

function pushIfPresent(cards, byKey, key, options) {
  const entity = byKey[key];
  if (entity) {
    cards.push(tileCard(entity, options));
  }
}

function pushButtonIfPresent(cards, byKey, key, options) {
  const entity = byKey[key];
  if (entity) {
    cards.push(buttonTileCard(entity, options));
  }
}

function buildStatusBadges(applianceType, byKey) {
  const badges = [];
  const addAlert = (key, state, color) => {
    if (byKey[key]) {
      badges.push(alertBadge(byKey[key], state, color));
    }
  };

  if (
    applianceType === APPLIANCE_TYPES.WASHING_MACHINE ||
    applianceType === APPLIANCE_TYPES.WASHER_DRYER
  ) {
    addAlert("binary_sensor.door", "on", "red");
    addAlert("binary_sensor.remote_control", "off", "grey");
    addAlert("binary_sensor.wash_detergent_empty", "on", "amber");
    addAlert("binary_sensor.wash_softener_empty", "on", "amber");
    addAlert("binary_sensor.wash_detergent_reserve", "on", "orange");
    addAlert("binary_sensor.wash_softener_reserve", "on", "orange");
  } else if (applianceType === APPLIANCE_TYPES.TUMBLE_DRYER) {
    addAlert("binary_sensor.clean_filter", "on", "amber");
    addAlert("binary_sensor.water_tank_full", "on", "red");
    addAlert("binary_sensor.door", "on", "red");
    addAlert("binary_sensor.remote_control", "off", "grey");
  } else if (applianceType === APPLIANCE_TYPES.DISHWASHER) {
    addAlert("binary_sensor.dishwasher_salt_empty", "on", "amber");
    addAlert("binary_sensor.dishwasher_rinse_aid_empty", "on", "amber");
    addAlert("binary_sensor.dishwasher_door", "on", "red");
    addAlert("binary_sensor.dishwasher_maint_clean", "on", "orange");
    addAlert("binary_sensor.remote_control", "off", "grey");
  }
  return badges;
}

function buildWashSection(cards, hass, cfg, resolved) {
  const { applianceType, mainSensor, byKey } = resolved;
  const activeVis = activeVisibility(mainSensor);
  const notOffVis = notOffVisibility(mainSensor);

  if (cfg.show_status) {
    if (mainSensor) {
      cards.push(tileCard(mainSensor, { columns: 12 }));
    }
    const telemetryKeys = [
      "sensor.wash_program",
      "sensor.wash_cycle_status",
      "sensor.wash_remaining_time",
      "sensor.wash_temperature",
      "sensor.wash_spin_speed",
      "sensor.wash_fill_level",
      "sensor.wash_dry_target",
      "sensor.wash_scheduled_start",
      "sensor.wash_scheduled_finish",
      "sensor.wash_error_code",
    ];
    for (const key of telemetryKeys) {
      pushIfPresent(cards, byKey, key, { columns: 6, visibility: activeVis });
    }
  }

  if (cfg.show_controls) {
    const controlCards = [];
    const selectKeys = [
      "select.wash_program_type",
      "select.wash_program_select",
      "select.wash_program_description",
      "select.wash_dry_select",
      "select.wash_temp_select",
      "select.wash_spin_select",
      "select.wash_soil_select",
    ];
    for (const key of selectKeys) {
      const cols = key === "select.wash_program_description" ? 12 : 6;
      const features =
        key === "select.wash_program_description"
          ? undefined
          : [{ type: "select-options" }];
      pushIfPresent(controlCards, byKey, key, {
        columns: cols,
        features,
        visibility: notOffVis,
      });
    }
    if (applianceType === APPLIANCE_TYPES.WASHER_DRYER) {
      pushIfPresent(controlCards, byKey, "sensor.wash_estimated_duration", {
        columns: 6,
        visibility: notOffVis,
      });
    }
    pushIfPresent(controlCards, byKey, "number.wash_delay_number", {
      columns: 6,
      features: [{ type: "numeric-input", style: "buttons" }],
      visibility: notOffVis,
    });

    const actionKeys = [
      "button.wash_start_button",
      "button.wash_pause_button",
      "button.wash_resume_button",
      "button.wash_resume_good_night",
      "button.wash_stop_button",
    ];
    for (const key of actionKeys) {
      const entity = byKey[key];
      if (entity) {
        controlCards.push(
          buttonTileCard(entity, {
            columns: 6,
            visibility: availableVisibility(entity),
          })
        );
      }
    }

    if (controlCards.length > 0) {
      cards.push(subHeading(hass, "section_controls", "mdi:tune"));
      cards.push(...controlCards);
    }
  }

  if (cfg.show_options) {
    const optionCards = [];
    for (const key of WASH_OPTION_SWITCH_KEYS) {
      pushIfPresent(optionCards, byKey, key, {
        columns: 6,
        features: [{ type: "toggle" }],
        visibility: notOffVis,
      });
    }
    for (const key of [
      "sensor.wash_liquid_detergent",
      "sensor.wash_powder_detergent",
      "sensor.wash_estimated_duration",
      "sensor.wash_detergent_cycles",
      "sensor.wash_softener_cycles",
    ]) {
      if (
        key === "sensor.wash_estimated_duration" &&
        cfg.show_controls &&
        applianceType === APPLIANCE_TYPES.WASHER_DRYER
      ) {
        continue;
      }
      pushIfPresent(optionCards, byKey, key, {
        columns: 6,
        visibility: notOffVis,
      });
    }
    if (optionCards.length > 0) {
      cards.push(subHeading(hass, "section_options", "mdi:tune-variant"));
      cards.push(...optionCards);
    }
  }

  if (cfg.show_maintenance) {
    const maintCards = [];
    for (const key of [
      "sensor.wash_maint_full_checkup",
      "sensor.wash_maint_limescale",
      "sensor.wash_maint_filter",
      "sensor.wash_checkup_result",
      "sensor.wash_last_checkup",
    ]) {
      pushIfPresent(maintCards, byKey, key, { columns: 6 });
    }
    pushIfPresent(maintCards, byKey, "select.wash_water_hardness", {
      columns: 6,
      features: [{ type: "select-options" }],
    });
    for (const key of [
      "button.wash_full_checkup",
      "button.wash_limescale_clean",
      "button.wash_maint_full_checkup_reset",
      "button.wash_maint_limescale_reset",
      "button.wash_maint_filter_reset",
    ]) {
      pushButtonIfPresent(maintCards, byKey, key, { columns: 6 });
    }
    if (maintCards.length > 0) {
      cards.push(subHeading(hass, "section_maintenance", "mdi:wrench"));
      cards.push(...maintCards);
    }
  }

  if (cfg.show_statistics) {
    const statEntities = [
      byKey["sensor.wash_total_cycles"],
      byKey["sensor.wash_dry_total_cycles"],
    ].filter(Boolean);
    if (statEntities.length > 0) {
      cards.push(subHeading(hass, "section_statistics", "mdi:chart-bar"));
      for (const entity of statEntities) {
        cards.push(tileCard(entity, { columns: 6 }));
      }
      cards.push({
        type: "statistics-graph",
        entities: statEntities,
        stat_types: ["state"],
        days_to_show: 30,
        grid_options: { columns: "full", rows: 4 },
      });
    }
  }
}

function buildDryerSection(cards, hass, cfg, resolved) {
  const { mainSensor, byKey } = resolved;
  const activeVis = activeVisibility(mainSensor);
  const notOffVis = notOffVisibility(mainSensor);

  if (cfg.show_status) {
    if (mainSensor) {
      cards.push(tileCard(mainSensor, { columns: 12 }));
    }
    for (const key of [
      "sensor.tumble_program",
      "sensor.tumble_cycle_status",
      "sensor.tumble_remaining_time",
      "sensor.tumble_dry_level",
      "sensor.tumble_delay",
      "sensor.tumble_error",
    ]) {
      pushIfPresent(cards, byKey, key, { columns: 6, visibility: activeVis });
    }
  }

  if (cfg.show_controls) {
    const controlCards = [];
    for (const key of [
      "select.dryer_program_select",
      "select.dryer_level_select",
      "select.dryer_time_select",
      "select.dryer_rapid_select",
    ]) {
      pushIfPresent(controlCards, byKey, key, {
        columns: 6,
        features: [{ type: "select-options" }],
        visibility: notOffVis,
      });
    }
    pushIfPresent(controlCards, byKey, "number.dryer_delay_number", {
      columns: 6,
      features: [{ type: "numeric-input", style: "buttons" }],
      visibility: notOffVis,
    });
    for (const key of [
      "button.dryer_start_button",
      "button.dryer_pause_button",
      "button.dryer_resume_button",
      "button.dryer_stop_button",
      "button.dryer_anti_crease_cancel_button",
    ]) {
      const entity = byKey[key];
      if (entity) {
        controlCards.push(
          buttonTileCard(entity, {
            columns: 6,
            visibility: availableVisibility(entity),
          })
        );
      }
    }
    if (controlCards.length > 0) {
      cards.push(subHeading(hass, "section_controls", "mdi:tune"));
      cards.push(...controlCards);
    }
  }

  if (cfg.show_maintenance) {
    const maintCards = [];
    pushIfPresent(maintCards, byKey, "sensor.tumble_checkup_state", { columns: 12 });
    for (const key of [
      "button.dryer_checkup_button",
      "button.dryer_reset_warnings_button",
    ]) {
      pushButtonIfPresent(maintCards, byKey, key, { columns: 6 });
    }
    if (maintCards.length > 0) {
      cards.push(subHeading(hass, "section_maintenance", "mdi:wrench"));
      cards.push(...maintCards);
    }
  }
}

function buildDishwasherSection(cards, hass, cfg, resolved) {
  const { mainSensor, byKey } = resolved;
  const activeVis = activeVisibility(mainSensor);
  const notOffVis = notOffVisibility(mainSensor);

  if (cfg.show_status) {
    if (mainSensor) {
      cards.push(tileCard(mainSensor, { columns: 12 }));
    }
    for (const key of [
      "sensor.dishwasher_program",
      "sensor.dishwasher_cycle_status",
      "sensor.dishwasher_remaining_time",
      "sensor.dishwasher_error_code",
    ]) {
      pushIfPresent(cards, byKey, key, { columns: 6, visibility: activeVis });
    }
  }

  if (cfg.show_controls) {
    const controlCards = [];
    pushIfPresent(controlCards, byKey, "select.dishwasher_program_select", {
      columns: 6,
      features: [{ type: "select-options" }],
      visibility: notOffVis,
    });
    pushIfPresent(controlCards, byKey, "number.dishwasher_delay_number", {
      columns: 6,
      features: [{ type: "numeric-input", style: "buttons" }],
      visibility: notOffVis,
    });
    pushIfPresent(controlCards, byKey, "sensor.dishwasher_program_description", {
      columns: 12,
      visibility: notOffVis,
    });
    for (const key of [
      "button.dishwasher_start_button",
      "button.dishwasher_pause_button",
      "button.dishwasher_resume_button",
      "button.dishwasher_stop_button",
      "button.dishwasher_open_door_button",
    ]) {
      const entity = byKey[key];
      if (entity) {
        controlCards.push(
          buttonTileCard(entity, {
            columns: 6,
            visibility: availableVisibility(entity),
          })
        );
      }
    }
    if (controlCards.length > 0) {
      cards.push(subHeading(hass, "section_controls", "mdi:tune"));
      cards.push(...controlCards);
    }
  }

  if (cfg.show_options) {
    const optionCards = [];
    for (const key of DISHWASHER_OPTION_SWITCH_KEYS) {
      pushIfPresent(optionCards, byKey, key, {
        columns: 6,
        features: [{ type: "toggle" }],
        visibility: notOffVis,
      });
    }
    if (optionCards.length > 0) {
      cards.push(subHeading(hass, "section_options", "mdi:tune-variant"));
      cards.push(...optionCards);
    }
  }

  if (cfg.show_maintenance) {
    const maintCards = [];
    for (const key of [
      "sensor.dishwasher_maint_full_checkup",
      "sensor.dishwasher_maint_limescale",
      "sensor.dishwasher_maint_filter",
      "sensor.dishwasher_water_hardness",
      "sensor.dishwasher_buzzer",
      "binary_sensor.dishwasher_remember_last_cycle",
    ]) {
      pushIfPresent(maintCards, byKey, key, { columns: 6 });
    }
    for (const key of [
      "button.dishwasher_checkup_button",
      "button.dishwasher_maint_full_checkup_reset",
      "button.dishwasher_maint_limescale_reset",
      "button.dishwasher_maint_filter_reset",
    ]) {
      pushButtonIfPresent(maintCards, byKey, key, { columns: 6 });
    }
    if (maintCards.length > 0) {
      cards.push(subHeading(hass, "section_maintenance", "mdi:wrench"));
      cards.push(...maintCards);
    }
  }

  if (cfg.show_statistics) {
    const statEntities = [
      byKey["sensor.dishwasher_total_cycles"],
      byKey["sensor.dishwasher_lifetime_cycles"],
    ].filter(Boolean);
    if (statEntities.length > 0) {
      cards.push(subHeading(hass, "section_statistics", "mdi:chart-bar"));
      for (const entity of statEntities) {
        cards.push(tileCard(entity, { columns: 6 }));
      }
      cards.push({
        type: "statistics-graph",
        entities: statEntities,
        stat_types: ["state"],
        days_to_show: 30,
        grid_options: { columns: "full", rows: 4 },
      });
    }
  }
}

function buildOvenSection(cards, cfg, resolved) {
  const { mainSensor, byKey } = resolved;
  if (!cfg.show_status) {
    return;
  }
  if (mainSensor) {
    cards.push(tileCard(mainSensor, { columns: 12 }));
  }
  for (const key of ["sensor.oven_program", "sensor.oven_temperature"]) {
    pushIfPresent(cards, byKey, key, { columns: 6 });
  }
}

function buildWineCoolerSection(cards, cfg, resolved) {
  const { mainSensor, byKey } = resolved;
  if (cfg.show_status) {
    if (mainSensor) {
      cards.push(tileCard(mainSensor, { columns: 12 }));
    }
    for (const key of [
      "sensor.wine_cooler_program",
      "sensor.wine_cooler_temperature",
      "sensor.wine_cooler_lower_program",
      "sensor.wine_cooler_lower_temperature",
      "sensor.wine_cooler_error_code",
    ]) {
      pushIfPresent(cards, byKey, key, { columns: 6 });
    }
  }
  if (cfg.show_controls || cfg.show_options) {
    pushIfPresent(cards, byKey, "light.wine_cooler_light", {
      columns: 6,
      features: [{ type: "toggle" }],
    });
  }
}

/**
 * Build the native cards list for a Candy device section or card.
 */
export function buildCandySectionCards(rawConfig, hass) {
  const cfg = normalizeConfig(rawConfig);
  if (!cfg.device_id) {
    return [
      {
        type: "heading",
        heading: cfg.title || localize(hass, "picker_name"),
        heading_style: "title",
        icon: "mdi:washing-machine",
      },
      {
        type: "markdown",
        content: localize(hass, "no_device_selected"),
        grid_options: { columns: 12 },
      },
    ];
  }

  const resolved = resolveDeviceEntities(hass, cfg.device_id);
  const deviceTitle =
    cfg.title ||
    getDeviceDisplayName(hass, cfg.device_id, localize(hass, "picker_name"));

  if (!resolved.applianceType) {
    return [
      {
        type: "heading",
        heading: deviceTitle,
        heading_style: "title",
        icon: "mdi:washing-machine",
      },
      {
        type: "markdown",
        content: localize(hass, "unsupported_device"),
        grid_options: { columns: 12 },
      },
    ];
  }

  const cards = [
    {
      type: "heading",
      heading: deviceTitle,
      heading_style: "title",
      icon: APPLIANCE_ICONS[resolved.applianceType] || "mdi:washing-machine",
      badges: buildStatusBadges(resolved.applianceType, resolved.byKey),
    },
  ];

  switch (resolved.applianceType) {
    case APPLIANCE_TYPES.WASHING_MACHINE:
    case APPLIANCE_TYPES.WASHER_DRYER:
      buildWashSection(cards, hass, cfg, resolved);
      break;
    case APPLIANCE_TYPES.TUMBLE_DRYER:
      buildDryerSection(cards, hass, cfg, resolved);
      break;
    case APPLIANCE_TYPES.DISHWASHER:
      buildDishwasherSection(cards, hass, cfg, resolved);
      break;
    case APPLIANCE_TYPES.OVEN:
      buildOvenSection(cards, cfg, resolved);
      break;
    case APPLIANCE_TYPES.WINE_COOLER:
      buildWineCoolerSection(cards, cfg, resolved);
      break;
  }

  return cards;
}
