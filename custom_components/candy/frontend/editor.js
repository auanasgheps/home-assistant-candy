/**
 * Shared HA form schema and visual editor element for Candy dashboard strategy and card.
 */

import { localize } from "./i18n.js";

export const CONFIG_SCHEMA = [
  {
    name: "device_id",
    required: true,
    selector: {
      device: {
        filter: [{ integration: "candy" }],
      },
    },
  },
  {
    name: "title",
    selector: { text: {} },
  },
  {
    name: "compact",
    default: false,
    selector: { boolean: {} },
  },
  {
    name: "show_status",
    default: true,
    selector: { boolean: {} },
  },
  {
    name: "show_controls",
    default: true,
    selector: { boolean: {} },
  },
  {
    name: "show_options",
    default: false,
    selector: { boolean: {} },
  },
  {
    name: "show_maintenance",
    default: true,
    selector: { boolean: {} },
  },
  {
    name: "show_statistics",
    default: false,
    selector: { boolean: {} },
  },
];

const LABEL_KEYS = {
  device_id: "editor_device",
  title: "editor_title",
  compact: "editor_compact",
  show_status: "editor_show_status",
  show_controls: "editor_show_controls",
  show_options: "editor_show_options",
  show_maintenance: "editor_show_maintenance",
  show_statistics: "editor_show_statistics",
};

const COMPACT_HIDDEN_FIELDS = new Set([
  "show_options",
  "show_maintenance",
  "show_statistics",
]);

export function computeConfigLabel(hass, schema) {
  const key = LABEL_KEYS[schema.name];
  return key ? localize(hass, key) : schema.name;
}

class CandyApplianceSectionEditor extends HTMLElement {
  constructor() {
    super();
    this._config = {};
    this._hass = null;
    this._form = null;
  }

  setConfig(config) {
    this._config = { ...config };
    this._syncForm();
  }

  set hass(hass) {
    this._hass = hass;
    this._syncForm();
  }

  _syncForm() {
    if (!this._hass) {
      return;
    }
    if (!this._form) {
      this._form = document.createElement("ha-form");
      this._form.addEventListener("value-changed", (ev) => {
        ev.stopPropagation();
        this._config = { ...this._config, ...ev.detail.value };
        this.dispatchEvent(
          new CustomEvent("config-changed", {
            detail: { config: this._config },
            bubbles: true,
            composed: true,
          })
        );
      });
      this.appendChild(this._form);
    }

    const isCompact = this._config.compact === true;
    this._form.hass = this._hass;
    this._form.schema = isCompact
      ? CONFIG_SCHEMA.filter((field) => !COMPACT_HIDDEN_FIELDS.has(field.name))
      : CONFIG_SCHEMA;
    this._form.data = {
      compact: false,
      show_status: true,
      show_controls: true,
      show_options: false,
      show_maintenance: true,
      show_statistics: false,
      ...this._config,
    };
    this._form.computeLabel = (schema) => computeConfigLabel(this._hass, schema);
  }
}

if (!customElements.get("candy-appliance-section-editor")) {
  customElements.define(
    "candy-appliance-section-editor",
    CandyApplianceSectionEditor
  );
}
