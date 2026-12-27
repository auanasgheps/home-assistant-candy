/** Absolute schedule forecasts from configured delay and appliance telemetry. */

function minutes(value) {
  const number = Number(value);
  return Number.isFinite(number) && number > 0 ? number : null;
}

function timestamp(value) {
  const number = Date.parse(value);
  return Number.isFinite(number) ? number : null;
}

export function getSchedule(hass, config, now) {
  if (!config.schedule) {
    return null;
  }
  const state = hass.states[config.entity];
  if (!state || ["unknown", "unavailable", "off"].includes(state.state.toLowerCase())) {
    return null;
  }
  const schedule = config.schedule;
  const status = state.state.toLowerCase();
  const delayed = status.includes("delay");
  const active = ["running", "paused"].includes(status);
  const delay = delayed
    ? minutes(state.attributes[schedule.delay_attribute])
    : minutes(hass.states[schedule.delay]?.state);
  if (!delay && !delayed && !active) {
    return null;
  }
  const start = timestamp(hass.states[schedule.start]?.state)
    ?? (delay ? now + delay * 60000 : null);
  const remaining = minutes(hass.states[schedule.remaining]?.state);
  const durationState = hass.states[schedule.duration];
  const duration = minutes(schedule.duration_attribute
    ? durationState?.attributes[schedule.duration_attribute] : durationState?.state);
  let finish = timestamp(hass.states[schedule.finish]?.state);
  if (active && remaining) {
    finish = now + remaining * 60000;
  } else if (!active && finish === null && start !== null && duration) {
    finish = start + duration * 60000;
  }
  return { start, finish, show_start: !active };
}

export function formatScheduleTime(hass, value) {
  return new Intl.DateTimeFormat(hass.locale?.language || hass.language || "en", {
    hour: "2-digit", minute: "2-digit", hourCycle: "h23",
    timeZone: hass.config?.time_zone,
  }).format(value);
}
