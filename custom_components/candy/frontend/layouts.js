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
  "switch.wash_option_prewash",
  "switch.wash_option_hygiene",
  "switch.wash_option_anticrease",
  "switch.wash_option_goodnight",
  "switch.wash_option_rinse_1",
  "switch.wash_option_rinse_2",
  "switch.wash_option_rinse_3",
  "switch.wash_option_acquaplus",
  "switch.wash_extra_dose",
];

const WASH_AUTODOSE_SWITCH_KEYS = [
  "switch.wash_detergent_autodose",
  "switch.wash_softener_autodose",
];

const DISHWASHER_OPTION_SWITCH_KEYS = [
  "switch.dishwasher_eco_switch",
  "switch.dishwasher_half_load_switch",
  "switch.dishwasher_extra_dry_switch",
  "switch.dishwasher_three_in_one_switch",
  "switch.dishwasher_auto_door_switch",
];

const OFF_STATES = ["off", "Off", "unavailable", "unknown"];
const INACTIVE_STATES = ["off", "Off", "idle", "Idle", "unavailable", "unknown"];
const IDLE_STATES = ["idle", "Idle"];
const NO_ERROR_STATES = ["0", "E0", "None", "none", "unavailable", "unknown"];

export function normalizeConfig(config) {
  return {
    device_id: config?.device_id || "",
    title: config?.title || "",
    compact: config?.compact === true,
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

function subHeading(hass, titleKey, icon, visibility) {
  const card = {
    type: "heading",
    heading: localize(hass, titleKey),
    heading_style: "subtitle",
    icon,
  };
  if (visibility && visibility.length > 0) {
    card.visibility = visibility;
  }
  return card;
}

function activeVisibility(mainSensor) {
  if (!mainSensor) {
    return undefined;
  }
  return [
    {
      condition: "state",
      entity: mainSensor,
      state_not: INACTIVE_STATES,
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
      state_not: OFF_STATES,
    },
  ];
}

function idleVisibility(mainSensor) {
  if (!mainSensor) {
    return undefined;
  }
  return [
    {
      condition: "state",
      entity: mainSensor,
      state: IDLE_STATES,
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

function unavailableVisibility(entity) {
  return [
    {
      condition: "state",
      entity,
      state: ["unavailable", "unknown"],
    },
  ];
}

function combineVisibilities(...lists) {
  const combined = lists.flat().filter(Boolean);
  return combined.length > 0 ? combined : undefined;
}

function activeErrorVisibility(mainSensor, errorEntity) {
  return combineVisibilities(notOffVisibility(mainSensor), [
    {
      condition: "state",
      entity: errorEntity,
      state_not: NO_ERROR_STATES,
    },
  ]);
}

function alertBadge(entity, state, color = "amber", showState = false, extraVis) {
  return {
    type: "entity",
    entity,
    show_name: true,
    show_state: showState,
    color,
    visibility: combineVisibilities([{ condition: "state", entity, state }], extraVis),
  };
}

function pushIfPresent(cards, byKey, key, options) {
  const entity = byKey[key];
  if (entity) {
    cards.push(tileCard(entity, options));
  }
}

function pushAvailableIfPresent(cards, byKey, key, options = {}) {
  const entity = byKey[key];
  if (!entity) {
    return;
  }
  const { visibility, ...rest } = options;
  cards.push(
    tileCard(entity, {
      ...rest,
      visibility: combineVisibilities(visibility, availableVisibility(entity)),
    })
  );
}

function pushButtonIfPresent(cards, byKey, key, options) {
  const entity = byKey[key];
  if (entity) {
    cards.push(buttonTileCard(entity, options));
  }
}

function pushRemoteControlNotice(controlCards, byKey, mainSensor) {
  const remoteEntity = byKey["binary_sensor.remote_control"];
  if (!remoteEntity || controlCards.length === 0) {
    return;
  }
  controlCards.unshift(
    tileCard(remoteEntity, {
      columns: 12,
      visibility: combineVisibilities(notOffVisibility(mainSensor), [
        { condition: "state", entity: remoteEntity, state: "off" },
      ]),
    })
  );
}

function buildStatusBadges(applianceType, byKey, mainSensor) {
  const badges = [];
  const notOffVis = notOffVisibility(mainSensor);
  const addAlert = (key, state, color, showState = false, extraVis) => {
    if (byKey[key]) {
      badges.push(alertBadge(byKey[key], state, color, showState, extraVis));
    }
  };

  if (
    applianceType === APPLIANCE_TYPES.WASHING_MACHINE ||
    applianceType === APPLIANCE_TYPES.WASHER_DRYER
  ) {
    addAlert("binary_sensor.remote_control", "off", "grey", true, notOffVis);
    addAlert("binary_sensor.wash_detergent_empty", "on", "red");
    addAlert("binary_sensor.wash_softener_empty", "on", "red");
    addAlert("binary_sensor.wash_detergent_reserve", "on", "amber");
    addAlert("binary_sensor.wash_softener_reserve", "on", "amber");
  } else if (applianceType === APPLIANCE_TYPES.TUMBLE_DRYER) {
    addAlert("binary_sensor.clean_filter", "on", "amber");
    addAlert("binary_sensor.water_tank_full", "on", "red");
    addAlert("binary_sensor.door", "on", "red", true);
    addAlert("binary_sensor.remote_control", "off", "grey", true, notOffVis);
  } else if (applianceType === APPLIANCE_TYPES.DISHWASHER) {
    addAlert("binary_sensor.dishwasher_salt_empty", "on", "amber");
    addAlert("binary_sensor.dishwasher_rinse_aid_empty", "on", "amber");
    addAlert("binary_sensor.dishwasher_door", "on", "red", true);
    addAlert("binary_sensor.dishwasher_maint_clean", "on", "orange");
    addAlert("binary_sensor.remote_control", "off", "grey", true, notOffVis);
  }
  return badges;
}

function buildWashSection(cards, hass, cfg, resolved) {
  const { applianceType, mainSensor, byKey } = resolved;
  const activeVis = activeVisibility(mainSensor);
  const notOffVis = notOffVisibility(mainSensor);
  const idleVis = idleVisibility(mainSensor);
  const programSelect = byKey["select.wash_program_select"];

  if (cfg.show_status) {
    if (mainSensor) {
      cards.push(tileCard(mainSensor, { columns: 12 }));
    }
    if (byKey["sensor.wash_error_code"]) {
      pushIfPresent(cards, byKey, "sensor.wash_error_code", {
        columns: 12,
        visibility: activeErrorVisibility(mainSensor, byKey["sensor.wash_error_code"]),
      });
    }
    for (const key of ["sensor.wash_program", "sensor.wash_cycle_status"]) {
      pushIfPresent(cards, byKey, key, { columns: 6, visibility: activeVis });
    }
    pushAvailableIfPresent(cards, byKey, "sensor.wash_remaining_time", {
      columns: 6,
      visibility: activeVis,
    });
    pushAvailableIfPresent(cards, byKey, "sensor.wash_scheduled_finish", {
      columns: 6,
      visibility: cfg.show_controls ? activeVis : undefined,
    });
    if (byKey["sensor.wash_delay_start"]) {
      pushIfPresent(cards, byKey, "sensor.wash_delay_start", {
        columns: 6,
        visibility: combineVisibilities(activeVis, [
          {
            condition: "state",
            entity: byKey["sensor.wash_delay_start"],
            state_not: ["0", "unavailable", "unknown"],
          },
        ]),
      });
    }
    pushAvailableIfPresent(cards, byKey, "sensor.wash_scheduled_start", {
      columns: 6,
      visibility: cfg.show_controls ? activeVis : undefined,
    });
    for (const key of [
      "sensor.wash_temperature",
      "sensor.wash_spin_speed",
      "sensor.wash_soil_level",
      "sensor.wash_fill_level",
    ]) {
      pushAvailableIfPresent(cards, byKey, key, {
        columns: 6,
        visibility: activeVis,
      });
    }
    if (byKey["sensor.wash_dry_target"]) {
      pushIfPresent(cards, byKey, "sensor.wash_dry_target", {
        columns: 6,
        visibility: combineVisibilities(activeVis, [
          {
            condition: "state",
            entity: byKey["sensor.wash_dry_target"],
            state_not: ["no_dry", "unavailable", "unknown"],
          },
        ]),
      });
    }
  }

  if (cfg.show_controls) {
    const controlCards = [];
    pushAvailableIfPresent(controlCards, byKey, "select.wash_program_type", {
      columns: 12,
      features: [{ type: "select-options" }],
      visibility: notOffVis,
    });
    pushAvailableIfPresent(controlCards, byKey, "select.wash_program_select", {
      columns: 12,
      features: [{ type: "select-options" }],
      visibility: notOffVis,
    });
    if (byKey["switch.wash_nfc_switch"]) {
      pushIfPresent(controlCards, byKey, "switch.wash_nfc_switch", {
        columns: 12,
        features: [{ type: "toggle" }],
        visibility: combineVisibilities(
          notOffVis,
          programSelect
            ? availableVisibility(programSelect)
            : availableVisibility(byKey["switch.wash_nfc_switch"])
        ),
      });
    }
    pushAvailableIfPresent(controlCards, byKey, "sensor.wash_program_description", {
      columns: 12,
      visibility: combineVisibilities(
        notOffVis,
        programSelect ? availableVisibility(programSelect) : undefined
      ),
    });
    pushAvailableIfPresent(controlCards, byKey, "select.wash_dry_select", {
      columns: 12,
      features: [{ type: "select-options" }],
      visibility: notOffVis,
    });
    for (const key of [
      "select.wash_temp_select",
      "select.wash_spin_select",
      "select.wash_soil_select",
    ]) {
      pushAvailableIfPresent(controlCards, byKey, key, {
        columns: 6,
        features: [{ type: "select-options" }],
        visibility: notOffVis,
      });
    }
    pushAvailableIfPresent(controlCards, byKey, "sensor.wash_estimated_duration", {
      columns: 6,
      visibility: notOffVis,
    });
    pushAvailableIfPresent(controlCards, byKey, "sensor.wash_cycle_capacity", {
      columns: 6,
      visibility: combineVisibilities(
        notOffVis,
        programSelect ? availableVisibility(programSelect) : undefined
      ),
    });
    pushAvailableIfPresent(controlCards, byKey, "number.wash_delay_number", {
      columns: 12,
      features: [{ type: "numeric-input", style: "buttons" }],
      visibility: notOffVis,
    });
    pushAvailableIfPresent(controlCards, byKey, "sensor.wash_scheduled_start", {
      columns: 6,
      visibility: idleVis,
    });
    pushAvailableIfPresent(controlCards, byKey, "sensor.wash_scheduled_finish", {
      columns: 6,
      visibility: idleVis,
    });

    if (byKey["button.wash_start_button"]) {
      pushButtonIfPresent(controlCards, byKey, "button.wash_start_button", {
        columns: 12,
        visibility: availableVisibility(byKey["button.wash_start_button"]),
      });
    }
    for (const key of [
      "button.wash_pause_button",
      "button.wash_resume_button",
      "button.wash_resume_good_night",
      "button.wash_stop_button",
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

    pushRemoteControlNotice(controlCards, byKey, mainSensor);

    if (controlCards.length > 0) {
      cards.push(subHeading(hass, "section_controls", "mdi:tune", notOffVis));
      cards.push(...controlCards);
    }
  }

  if (cfg.show_options) {
    const optionCards = [];
    for (const key of WASH_OPTION_SWITCH_KEYS) {
      pushAvailableIfPresent(optionCards, byKey, key, {
        columns: 6,
        features: [{ type: "toggle" }],
        visibility: notOffVis,
      });
    }
    for (const key of WASH_AUTODOSE_SWITCH_KEYS) {
      pushAvailableIfPresent(optionCards, byKey, key, {
        columns: 6,
        features: [{ type: "toggle" }],
        visibility: notOffVis,
      });
    }
    for (const key of [
      "sensor.wash_liquid_detergent",
      "sensor.wash_powder_detergent",
    ]) {
      pushAvailableIfPresent(optionCards, byKey, key, {
        columns: 6,
        visibility: combineVisibilities(
          notOffVis,
          programSelect ? availableVisibility(programSelect) : undefined
        ),
      });
    }
    const hasReservoirSensors = Boolean(
      byKey["sensor.wash_detergent_cycles"] || byKey["sensor.wash_softener_cycles"]
    );
    const autodoseSwitch = WASH_AUTODOSE_SWITCH_KEYS.map((k) => byKey[k]).find(Boolean);
    for (const key of [
      "sensor.wash_detergent_cycles",
      "sensor.wash_softener_cycles",
    ]) {
      pushAvailableIfPresent(optionCards, byKey, key, { columns: 6 });
    }
    if (optionCards.length > 0) {
      const headingVis = hasReservoirSensors
        ? undefined
        : autodoseSwitch
          ? combineVisibilities(notOffVis, availableVisibility(autodoseSwitch))
          : combineVisibilities(
              notOffVis,
              programSelect ? availableVisibility(programSelect) : undefined
            );
      cards.push(
        subHeading(hass, "section_options", "mdi:tune-variant", headingVis)
      );
      cards.push(...optionCards);
    }
  }

  if (cfg.show_maintenance) {
    const maintCards = [];
    for (const key of [
      "sensor.wash_maint_full_checkup",
      "sensor.wash_maint_limescale",
      "sensor.wash_maint_filter",
    ]) {
      pushIfPresent(maintCards, byKey, key, { columns: 6 });
    }
    for (const key of [
      "button.wash_maint_full_checkup_reset",
      "button.wash_maint_limescale_reset",
      "button.wash_maint_filter_reset",
    ]) {
      pushButtonIfPresent(maintCards, byKey, key, { columns: 6 });
    }
    for (const key of ["button.wash_full_checkup", "button.wash_limescale_clean"]) {
      pushButtonIfPresent(maintCards, byKey, key, { columns: 6 });
    }
    for (const key of [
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
      "sensor.wash_error_code",
      "sensor.wash_ntc_water",
      "sensor.wash_ntc_drum",
      "sensor.wash_motor_frequency",
      "sensor.wash_purchase_date",
    ]) {
      pushIfPresent(maintCards, byKey, key, { columns: 6 });
    }
    if (maintCards.length > 0) {
      cards.push(subHeading(hass, "section_maintenance", "mdi:wrench"));
      cards.push(...maintCards);
    }
  }

  if (cfg.show_statistics) {
    const statEntities = [
      byKey["sensor.wash_total_cycles"],
      applianceType === APPLIANCE_TYPES.WASHER_DRYER
        ? byKey["sensor.wash_dry_total_cycles"]
        : undefined,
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
    if (byKey["sensor.tumble_error"]) {
      pushIfPresent(cards, byKey, "sensor.tumble_error", {
        columns: 12,
        visibility: activeErrorVisibility(mainSensor, byKey["sensor.tumble_error"]),
      });
    }
    for (const key of [
      "sensor.tumble_program",
      "sensor.tumble_cycle_status",
      "sensor.tumble_remaining_time",
      "sensor.tumble_dry_level",
    ]) {
      pushAvailableIfPresent(cards, byKey, key, {
        columns: 6,
        visibility: activeVis,
      });
    }
    if (byKey["sensor.tumble_delay"]) {
      pushIfPresent(cards, byKey, "sensor.tumble_delay", {
        columns: 6,
        visibility: combineVisibilities(activeVis, [
          {
            condition: "state",
            entity: byKey["sensor.tumble_delay"],
            state_not: ["0", "unavailable", "unknown"],
          },
        ]),
      });
    }
  }

  if (cfg.show_controls) {
    const controlCards = [];
    pushAvailableIfPresent(controlCards, byKey, "select.dryer_program_select", {
      columns: 12,
      features: [{ type: "select-options" }],
      visibility: notOffVis,
    });
    for (const key of [
      "select.dryer_level_select",
      "select.dryer_time_select",
      "select.dryer_rapid_select",
    ]) {
      pushAvailableIfPresent(controlCards, byKey, key, {
        columns: 6,
        features: [{ type: "select-options" }],
        visibility: notOffVis,
      });
    }
    pushAvailableIfPresent(controlCards, byKey, "number.dryer_delay_number", {
      columns: 12,
      features: [{ type: "numeric-input", style: "buttons" }],
      visibility: notOffVis,
    });
    if (byKey["button.dryer_start_button"]) {
      pushButtonIfPresent(controlCards, byKey, "button.dryer_start_button", {
        columns: 12,
        visibility: availableVisibility(byKey["button.dryer_start_button"]),
      });
    }
    for (const key of [
      "button.dryer_pause_button",
      "button.dryer_resume_button",
      "button.dryer_anti_crease_cancel_button",
      "button.dryer_stop_button",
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

    pushRemoteControlNotice(controlCards, byKey, mainSensor);

    if (controlCards.length > 0) {
      cards.push(subHeading(hass, "section_controls", "mdi:tune", notOffVis));
      cards.push(...controlCards);
    }
  }

  if (cfg.show_maintenance) {
    const maintCards = [];
    for (const key of [
      "sensor.tumble_checkup_state",
      "sensor.tumble_error",
      "binary_sensor.clean_filter",
      "binary_sensor.water_tank_full",
    ]) {
      pushIfPresent(maintCards, byKey, key, { columns: 6 });
    }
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
  const programSelect = byKey["select.dishwasher_program_select"];

  if (cfg.show_status) {
    if (mainSensor) {
      cards.push(tileCard(mainSensor, { columns: 12 }));
    }
    if (byKey["sensor.dishwasher_error_code"]) {
      pushIfPresent(cards, byKey, "sensor.dishwasher_error_code", {
        columns: 12,
        visibility: activeErrorVisibility(
          mainSensor,
          byKey["sensor.dishwasher_error_code"]
        ),
      });
    }
    for (const key of [
      "sensor.dishwasher_program",
      "sensor.dishwasher_cycle_status",
      "sensor.dishwasher_remaining_time",
    ]) {
      pushAvailableIfPresent(cards, byKey, key, {
        columns: 6,
        visibility: activeVis,
      });
    }
    if (byKey["sensor.dishwasher_program_description"]) {
      pushAvailableIfPresent(
        cards,
        byKey,
        "sensor.dishwasher_program_description",
        {
          columns: 12,
          visibility:
            cfg.show_controls && programSelect
              ? combineVisibilities(activeVis, unavailableVisibility(programSelect))
              : activeVis,
        }
      );
    }
  }

  if (cfg.show_controls) {
    const controlCards = [];
    pushAvailableIfPresent(
      controlCards,
      byKey,
      "select.dishwasher_program_select",
      {
        columns: 12,
        features: [{ type: "select-options" }],
        visibility: notOffVis,
      }
    );
    pushAvailableIfPresent(
      controlCards,
      byKey,
      "sensor.dishwasher_program_description",
      {
        columns: 12,
        visibility: combineVisibilities(
          notOffVis,
          programSelect ? availableVisibility(programSelect) : undefined
        ),
      }
    );
    pushAvailableIfPresent(
      controlCards,
      byKey,
      "number.dishwasher_delay_number",
      {
        columns: 12,
        features: [{ type: "numeric-input", style: "buttons" }],
        visibility: notOffVis,
      }
    );
    if (byKey["button.dishwasher_start_button"]) {
      pushButtonIfPresent(controlCards, byKey, "button.dishwasher_start_button", {
        columns: 12,
        visibility: availableVisibility(byKey["button.dishwasher_start_button"]),
      });
    }
    for (const key of [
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

    pushRemoteControlNotice(controlCards, byKey, mainSensor);

    if (controlCards.length > 0) {
      cards.push(subHeading(hass, "section_controls", "mdi:tune", notOffVis));
      cards.push(...controlCards);
    }
  }

  if (cfg.show_options) {
    const optionCards = [];
    for (const key of DISHWASHER_OPTION_SWITCH_KEYS) {
      pushAvailableIfPresent(optionCards, byKey, key, {
        columns: 6,
        features: [{ type: "toggle" }],
        visibility: notOffVis,
      });
    }
    if (optionCards.length > 0) {
      cards.push(
        subHeading(
          hass,
          "section_options",
          "mdi:tune-variant",
          combineVisibilities(
            notOffVis,
            programSelect ? availableVisibility(programSelect) : undefined
          )
        )
      );
      cards.push(...optionCards);
    }
  }

  if (cfg.show_maintenance) {
    const maintCards = [];
    for (const key of [
      "sensor.dishwasher_maint_full_checkup",
      "sensor.dishwasher_maint_limescale",
      "sensor.dishwasher_maint_filter",
    ]) {
      pushIfPresent(maintCards, byKey, key, { columns: 6 });
    }
    for (const key of [
      "button.dishwasher_maint_full_checkup_reset",
      "button.dishwasher_maint_limescale_reset",
      "button.dishwasher_maint_filter_reset",
    ]) {
      pushButtonIfPresent(maintCards, byKey, key, { columns: 6 });
    }
    pushButtonIfPresent(maintCards, byKey, "button.dishwasher_checkup_button", {
      columns: 6,
    });
    for (const key of [
      "sensor.dishwasher_error_code",
      "sensor.dishwasher_water_hardness",
      "sensor.dishwasher_buzzer",
      "binary_sensor.dishwasher_remember_last_cycle",
    ]) {
      pushIfPresent(maintCards, byKey, key, { columns: 6 });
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

function buildWineCoolerSection(cards, hass, cfg, resolved) {
  const { mainSensor, byKey } = resolved;
  if (cfg.show_status) {
    if (mainSensor) {
      cards.push(tileCard(mainSensor, { columns: 12 }));
    }
    if (byKey["sensor.wine_cooler_error_code"]) {
      pushIfPresent(cards, byKey, "sensor.wine_cooler_error_code", {
        columns: 12,
        visibility: [
          {
            condition: "state",
            entity: byKey["sensor.wine_cooler_error_code"],
            state_not: NO_ERROR_STATES,
          },
        ],
      });
    }
    for (const key of [
      "sensor.wine_cooler_program",
      "sensor.wine_cooler_temperature",
      "sensor.wine_cooler_lower_program",
      "sensor.wine_cooler_lower_temperature",
    ]) {
      pushIfPresent(cards, byKey, key, { columns: 6 });
    }
  }
  if (cfg.show_controls && byKey["light.wine_cooler_light"]) {
    cards.push(subHeading(hass, "section_controls", "mdi:tune"));
    pushIfPresent(cards, byKey, "light.wine_cooler_light", {
      columns: 12,
      features: [{ type: "toggle" }],
    });
  }
  if (cfg.show_maintenance && byKey["sensor.wine_cooler_error_code"]) {
    cards.push(subHeading(hass, "section_maintenance", "mdi:wrench"));
    pushIfPresent(cards, byKey, "sensor.wine_cooler_error_code", { columns: 12 });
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
      badges: buildStatusBadges(
        resolved.applianceType,
        resolved.byKey,
        resolved.mainSensor
      ),
    },
  ];

  if (cfg.compact) {
    buildCompactSection(cards, cfg, resolved);
    return cards;
  }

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
      buildWineCoolerSection(cards, hass, cfg, resolved);
      break;
  }

  return cards;
}

const COMPACT_APPLIANCE_CONFIG = {
  [APPLIANCE_TYPES.WASHING_MACHINE]: {
    errorKey: "sensor.wash_error_code",
    programKey: "sensor.wash_program",
    remainingKey: "sensor.wash_remaining_time",
    startKey: "button.wash_start_button",
    actionKeys: ["button.wash_pause_button", "button.wash_resume_button"],
  },
  [APPLIANCE_TYPES.WASHER_DRYER]: {
    errorKey: "sensor.wash_error_code",
    programKey: "sensor.wash_program",
    remainingKey: "sensor.wash_remaining_time",
    startKey: "button.wash_start_button",
    actionKeys: ["button.wash_pause_button", "button.wash_resume_button"],
  },
  [APPLIANCE_TYPES.TUMBLE_DRYER]: {
    errorKey: "sensor.tumble_error",
    programKey: "sensor.tumble_program",
    remainingKey: "sensor.tumble_remaining_time",
    startKey: "button.dryer_start_button",
    actionKeys: ["button.dryer_pause_button", "button.dryer_resume_button"],
  },
  [APPLIANCE_TYPES.DISHWASHER]: {
    errorKey: "sensor.dishwasher_error_code",
    programKey: "sensor.dishwasher_program",
    remainingKey: "sensor.dishwasher_remaining_time",
    startKey: "button.dishwasher_start_button",
    actionKeys: ["button.dishwasher_pause_button", "button.dishwasher_resume_button"],
  },
};

function buildCompactSection(cards, cfg, resolved) {
  const { applianceType, mainSensor, byKey } = resolved;

  if (cfg.show_status) {
    if (mainSensor) {
      cards.push(tileCard(mainSensor, { columns: 12 }));
    }
    const spec = COMPACT_APPLIANCE_CONFIG[applianceType];
    if (spec) {
      if (byKey[spec.errorKey]) {
        pushIfPresent(cards, byKey, spec.errorKey, {
          columns: 12,
          visibility: activeErrorVisibility(mainSensor, byKey[spec.errorKey]),
        });
      }
      const activeVis = activeVisibility(mainSensor);
      pushAvailableIfPresent(cards, byKey, spec.programKey, {
        columns: 8,
        visibility: activeVis,
      });
      pushAvailableIfPresent(cards, byKey, spec.remainingKey, {
        columns: 4,
        visibility: activeVis,
      });
    } else if (applianceType === APPLIANCE_TYPES.OVEN) {
      pushIfPresent(cards, byKey, "sensor.oven_program", { columns: 8 });
      pushIfPresent(cards, byKey, "sensor.oven_temperature", { columns: 4 });
    } else if (applianceType === APPLIANCE_TYPES.WINE_COOLER) {
      if (byKey["sensor.wine_cooler_error_code"]) {
        pushIfPresent(cards, byKey, "sensor.wine_cooler_error_code", {
          columns: 12,
          visibility: [
            {
              condition: "state",
              entity: byKey["sensor.wine_cooler_error_code"],
              state_not: NO_ERROR_STATES,
            },
          ],
        });
      }
      pushIfPresent(cards, byKey, "sensor.wine_cooler_temperature", { columns: 6 });
      pushIfPresent(cards, byKey, "sensor.wine_cooler_lower_temperature", { columns: 6 });
    }
  }

  if (cfg.show_controls) {
    const spec = COMPACT_APPLIANCE_CONFIG[applianceType];
    if (spec) {
      if (byKey[spec.startKey]) {
        pushButtonIfPresent(cards, byKey, spec.startKey, {
          columns: 12,
          visibility: availableVisibility(byKey[spec.startKey]),
        });
      }
      for (const key of spec.actionKeys) {
        const entity = byKey[key];
        if (entity) {
          cards.push(
            buttonTileCard(entity, {
              columns: 6,
              visibility: availableVisibility(entity),
            })
          );
        }
      }
    } else if (applianceType === APPLIANCE_TYPES.WINE_COOLER && byKey["light.wine_cooler_light"]) {
      pushIfPresent(cards, byKey, "light.wine_cooler_light", {
        columns: 12,
        features: [{ type: "toggle" }],
      });
    }
  }
}
