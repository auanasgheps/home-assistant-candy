/** Quick information available on each supported appliance family. */
import { localize } from "./i18n.js";

const WASH_CHIPS = [
  { key: "sensor.wash_cycle_capacity", icon: "mdi:weight-kilogram", color: "violet", label: "label_capacity", show_name: true },
  { key: "sensor.wash_liquid_detergent", icon: "mdi:circle-half-full", color: "blue", label: "chip_liquid", show_name: true },
  { key: "sensor.wash_powder_detergent", icon: "mdi:circle-half-full", color: "teal", label: "chip_powder", show_name: true },
  { key: "sensor.wash_estimated_duration", icon: "mdi:clock-outline", color: "violet", section: "show_controls" },
  { key: "sensor.wash_remaining_time", icon: "mdi:timer-outline", color: "blue", active_only: true },
  { key: "sensor.wash_temperature", icon: "mdi:thermometer", color: "amber", active_only: true },
  { key: "sensor.wash_spin_speed", icon: "mdi:rotate-right", color: "teal", active_only: true },
];

const SPECS = {
  washing_machine: { program: ["sensor.wash_program", "select.wash_program_select"], error: "sensor.wash_error_code", chips: WASH_CHIPS },
  washer_dryer: { program: ["sensor.wash_program", "select.wash_program_select"], error: "sensor.wash_error_code", chips: WASH_CHIPS },
  tumble_dryer: {
    program: ["sensor.tumble_program", "select.dryer_program_select"], error: "sensor.tumble_error",
    chips: [
      { key: "sensor.tumble_remaining_time", icon: "mdi:timer-outline", color: "blue", active_only: true },
      { key: "sensor.tumble_dry_level", icon: "mdi:tumble-dryer", color: "teal", active_only: true },
    ],
  },
  dishwasher: {
    program: ["sensor.dishwasher_program", "select.dishwasher_program_select"], error: "sensor.dishwasher_error_code",
    chips: [
      { key: "sensor.dishwasher_remaining_time", icon: "mdi:timer-outline", color: "blue", active_only: true },
      { key: "switch.dishwasher_eco_switch", icon: "mdi:leaf", color: "teal", state: "on", show_name: true, section: "show_options" },
      { key: "switch.dishwasher_half_load_switch", icon: "mdi:dishwasher", color: "violet", state: "on", show_name: true, section: "show_options" },
    ],
  },
  oven: {
    program: ["sensor.oven_program"],
    chips: [{ key: "sensor.oven_temperature", icon: "mdi:thermometer", color: "amber" }],
  },
  wine_cooler: {
    program: ["sensor.wine_cooler_program"], error: "sensor.wine_cooler_error_code",
    chips: [
      { key: "sensor.wine_cooler_temperature", icon: "mdi:thermometer", color: "blue" },
      { key: "sensor.wine_cooler_lower_temperature", icon: "mdi:thermometer-chevron-down", color: "teal" },
    ],
  },
};

export function buildOverview(card, hass, resolved, config, getName, icon) {
  const spec = SPECS[resolved.applianceType];
  const chips = spec.chips
    .filter((chip) => resolved.byKey[chip.key] && (!chip.section || config[chip.section]))
    .map((chip) => ({
      ...chip,
      entity: resolved.byKey[chip.key],
      name: chip.label ? localize(hass, chip.label) : getName(hass, resolved.byKey[chip.key], resolved),
    }));
  return {
    ...card,
    type: "custom:candy-overview-card",
    icon,
    program_entities: spec.program.map((key) => resolved.byKey[key]).filter(Boolean),
    error_entity: resolved.byKey[spec.error],
    chips,
    grid_options: { columns: 12, rows: "auto" },
  };
}
