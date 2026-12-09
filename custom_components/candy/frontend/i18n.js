/**
 * Lightweight frontend localization map for Candy section headings and editor labels.
 * Entity names and states are localized automatically by Home Assistant.
 */

const TRANSLATIONS = {
  en: {
    picker_name: "Candy Appliance",
    picker_description:
      "Automatically builds a native dashboard section for any Candy, Hoover, or Haier appliance.",
    card_description:
      "Automatic native-style dashboard card for any Candy, Hoover, or Haier appliance.",
    select_device: "Select a Candy device",
    no_device_selected: "Edit this section or card to select a Candy device.",
    unsupported_device: "No supported Candy entities found on the selected device.",
    section_controls: "Controls",
    section_options: "Options & Dosing",
    section_maintenance: "Maintenance & Diagnostics",
    section_statistics: "Statistics",
    editor_device: "Candy Device",
    editor_title: "Custom Title (optional)",
    editor_compact: "Compact Mode (mobile / overview)",
    editor_show_status: "Show Status & Telemetry",
    editor_show_controls: "Show Controls",
    editor_show_options: "Show Options & Dosing",
    editor_show_maintenance: "Show Maintenance & Diagnostics",
    editor_show_statistics: "Show Statistics",
  },
  it: {
    picker_name: "Elettrodomestico Candy",
    picker_description:
      "Genera automaticamente una sezione nativa per qualsiasi elettrodomestico Candy, Hoover o Haier.",
    card_description:
      "Scheda automatica nativa per qualsiasi elettrodomestico Candy, Hoover o Haier.",
    select_device: "Seleziona un dispositivo Candy",
    no_device_selected: "Modifica questa sezione o scheda per selezionare un dispositivo Candy.",
    unsupported_device: "Nessuna entità Candy supportata trovata sul dispositivo selezionato.",
    section_controls: "Controlli",
    section_options: "Opzioni e Dosaggio",
    section_maintenance: "Manutenzione e Diagnostica",
    section_statistics: "Statistiche",
    editor_device: "Dispositivo Candy",
    editor_title: "Titolo personalizzato (opzionale)",
    editor_compact: "Modalità compatta (mobile / panoramica)",
    editor_show_status: "Mostra Stato e Telemetria",
    editor_show_controls: "Mostra Controlli",
    editor_show_options: "Mostra Opzioni e Dosaggio",
    editor_show_maintenance: "Mostra Manutenzione e Diagnostica",
    editor_show_statistics: "Mostra Statistiche",
  },
  es: {
    picker_name: "Electrodoméstico Candy",
    picker_description:
      "Genera automáticamente una sección nativa para cualquier electrodoméstico Candy, Hoover o Haier.",
    card_description:
      "Tarjeta automática nativa para cualquier electrodoméstico Candy, Hoover o Haier.",
    select_device: "Selecciona un dispositivo Candy",
    no_device_selected: "Edita esta sección o tarjeta para seleccionar un dispositivo Candy.",
    unsupported_device: "No se encontraron entidades Candy compatibles en el dispositivo seleccionado.",
    section_controls: "Controles",
    section_options: "Opciones y Dosificación",
    section_maintenance: "Mantenimiento y Diagnóstico",
    section_statistics: "Estadísticas",
    editor_device: "Dispositivo Candy",
    editor_title: "Título personalizado (opcional)",
    editor_compact: "Modo compacto (móvil / resumen)",
    editor_show_status: "Mostrar Estado y Telemetría",
    editor_show_controls: "Mostrar Controles",
    editor_show_options: "Mostrar Opciones y Dosificación",
    editor_show_maintenance: "Mostrar Mantenimiento y Diagnóstico",
    editor_show_statistics: "Mostrar Estadísticas",
  },
  fr: {
    picker_name: "Appareil Candy",
    picker_description:
      "Génère automatiquement une section native pour tout appareil Candy, Hoover ou Haier.",
    card_description:
      "Carte automatique native pour tout appareil Candy, Hoover ou Haier.",
    select_device: "Sélectionner un appareil Candy",
    no_device_selected: "Modifiez cette section ou carte pour sélectionner un appareil Candy.",
    unsupported_device: "Aucune entité Candy prise en charge trouvée sur l'appareil sélectionné.",
    section_controls: "Commandes",
    section_options: "Options et Dosage",
    section_maintenance: "Maintenance et Diagnostic",
    section_statistics: "Statistiques",
    editor_device: "Appareil Candy",
    editor_title: "Titre personnalisé (optionnel)",
    editor_compact: "Mode compact (mobile / aperçu)",
    editor_show_status: "Afficher l'état et la télémétrie",
    editor_show_controls: "Afficher les commandes",
    editor_show_options: "Afficher les options et le dosage",
    editor_show_maintenance: "Afficher la maintenance et le diagnostic",
    editor_show_statistics: "Afficher les statistiques",
  },
  pt: {
    picker_name: "Eletrodoméstico Candy",
    picker_description:
      "Gera automaticamente uma secção nativa para qualquer eletrodoméstico Candy, Hoover ou Haier.",
    card_description:
      "Cartão automático nativo para qualquer eletrodoméstico Candy, Hoover ou Haier.",
    select_device: "Selecionar um dispositivo Candy",
    no_device_selected: "Edite esta secção ou cartão para selecionar um dispositivo Candy.",
    unsupported_device: "Nenhuma entidade Candy suportada encontrada no dispositivo selecionado.",
    section_controls: "Controlos",
    section_options: "Opções e Dosagem",
    section_maintenance: "Manutenção e Diagnóstico",
    section_statistics: "Estatísticas",
    editor_device: "Dispositivo Candy",
    editor_title: "Título personalizado (opcional)",
    editor_compact: "Modo compacto (telemóvel / resumo)",
    editor_show_status: "Mostrar Estado e Telemetria",
    editor_show_controls: "Mostrar Controlos",
    editor_show_options: "Mostrar Opções e Dosagem",
    editor_show_maintenance: "Mostrar Manutenção e Diagnóstico",
    editor_show_statistics: "Mostrar Estatísticas",
  },
  ca: {
    picker_name: "Electrodomèstic Candy",
    picker_description:
      "Genera automàticament una secció nativa per a qualsevol electrodomèstic Candy, Hoover o Haier.",
    card_description:
      "Targeta automàtica nativa per a qualsevol electrodomèstic Candy, Hoover o Haier.",
    select_device: "Selecciona un dispositiu Candy",
    no_device_selected: "Edita aquesta secció o targeta per seleccionar un dispositiu Candy.",
    unsupported_device: "No s'han trobat entitats Candy compatibles al dispositiu seleccionat.",
    section_controls: "Controls",
    section_options: "Opcions i Dosificació",
    section_maintenance: "Manteniment i Diagnòstic",
    section_statistics: "Estadístiques",
    editor_device: "Dispositiu Candy",
    editor_title: "Títol personalitzat (opcional)",
    editor_compact: "Mode compacte (mòbil / resum)",
    editor_show_status: "Mostra l'estat i la telemetria",
    editor_show_controls: "Mostra els controls",
    editor_show_options: "Mostra les opcions i la dosificació",
    editor_show_maintenance: "Mostra el manteniment i el diagnòstic",
    editor_show_statistics: "Mostra les estadístiques",
  },
  ru: {
    picker_name: "Устройство Candy",
    picker_description:
      "Автоматически создаёт нативную секцию панели для техники Candy, Hoover или Haier.",
    card_description:
      "Автоматическая нативная карточка для техники Candy, Hoover или Haier.",
    select_device: "Выберите устройство Candy",
    no_device_selected: "Измените эту секцию или карточку, чтобы выбрать устройство Candy.",
    unsupported_device: "На выбранном устройстве не найдены поддерживаемые объекты Candy.",
    section_controls: "Управление",
    section_options: "Опции и дозировка",
    section_maintenance: "Обслуживание и диагностика",
    section_statistics: "Статистика",
    editor_device: "Устройство Candy",
    editor_title: "Пользовательский заголовок (необязательно)",
    editor_compact: "Компактный режим (мобильный / обзор)",
    editor_show_status: "Показать статус и телеметрию",
    editor_show_controls: "Показать управление",
    editor_show_options: "Показать опции и дозировку",
    editor_show_maintenance: "Показать обслуживание и диагностику",
    editor_show_statistics: "Показать статистику",
  },
  uk: {
    picker_name: "Пристрій Candy",
    picker_description:
      "Автоматично створює нативну секцію панелі для техніки Candy, Hoover або Haier.",
    card_description:
      "Автоматична нативна картка для техніки Candy, Hoover або Haier.",
    select_device: "Виберіть пристрій Candy",
    no_device_selected: "Відредагуйте цю секцію або картку, щоб вибрати пристрій Candy.",
    unsupported_device: "На вибраному пристрої не знайдено підтримуваних об'єктів Candy.",
    section_controls: "Керування",
    section_options: "Опції та дозування",
    section_maintenance: "Обслуговування та діагностика",
    section_statistics: "Статистика",
    editor_device: "Пристрій Candy",
    editor_title: "Власний заголовок (необов'язково)",
    editor_compact: "Компактний режим (мобільний / огляд)",
    editor_show_status: "Показувати статус і телеметрію",
    editor_show_controls: "Показувати керування",
    editor_show_options: "Показувати опції та дозування",
    editor_show_maintenance: "Показувати обслуговування та діагностику",
    editor_show_statistics: "Показувати статистику",
  },
};

TRANSLATIONS.ua = TRANSLATIONS.uk;

export function getLang(hass) {
  const effectiveHass =
    hass ||
    (typeof document !== "undefined"
      ? document.querySelector("home-assistant")?.hass
      : null);
  const raw = effectiveHass?.language || effectiveHass?.locale?.language || "en";
  const base = raw.split("-")[0].toLowerCase();
  return TRANSLATIONS[base] ? base : "en";
}

export function localize(hass, key) {
  const lang = getLang(hass);
  return TRANSLATIONS[lang]?.[key] ?? TRANSLATIONS.en[key] ?? key;
}
