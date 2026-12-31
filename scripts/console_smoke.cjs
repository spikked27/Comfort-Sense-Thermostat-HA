/* Browser regression checks with a fake HA boundary; never contacts a household. */
const { chromium } = require("playwright");
const fs = require("node:fs");
const path = require("node:path");
const assert = require("node:assert/strict");

(async () => {
  const browser = await chromium.launch({
    headless: true,
    executablePath: process.env.CONSOLE_BROWSER || undefined,
  });
  const page = await browser.newPage({ viewport: { width: 1440, height: 1400 } });
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.message));
  const root = path.resolve(__dirname, "..");
  const source = fs.readFileSync(
    path.join(root, "custom_components/comfort_sense/frontend/comfort-sense.js"),
    "utf8",
  );
  const icon = fs.readFileSync(path.join(root, "custom_components/comfort_sense/brand/icon@2x.png"));
  const defaults = {
    name: "Upstairs",
    heater: "switch.heat",
    shadow: true,
    outdoor_sensor: "sensor.outside",
    solar_enabled: false,
    solar_weather_entity: "",
    heat_sources: [],
    home_sensor: "",
    comfort_temperature: 70,
    sleep_temperature: 65,
    away_temperature: 65,
    boost_temperature: 72,
    reaction_time: "medium",
    occupancy_margin: 30,
    minimum_occupancy_minutes: 5,
    room_buffer: 3.6,
    boost_minutes: 60,
    manual_hold_minutes: 60,
    sleep_room: "bedroom",
    guest_room: "",
    guest_mode: false,
    away_delay_minutes: 20,
    sensor_timeout_minutes: 180,
    min_on_seconds: 300,
    min_off_seconds: 300,
    pwm_seconds: 1200,
    max_temperature: 82.4,
    max_preheat_minutes: 240,
    fallback_heat_rate: 0.9,
    morning_enabled: true,
    alarm_sensors: ["sensor.phone_alarm"],
    alarm_owners: { "sensor.phone_alarm": "person.matt" },
    morning_target: 68,
    morning_source: "bedroom",
    morning_duration: 60,
    alarm_window_start: "03:00",
    alarm_window_end: "12:00",
    average_tuning_mode: "auto",
    average_kp: 0.2,
    average_ki: 0.000035,
    average_kd: 0,
    schedules: [],
    rooms: [
      {
        id: "bedroom",
        solar_lights_mode:"auto",solar_lights:[],solar_sensor_reporting:"periodic",
        name: "Bedroom",
        temperature_sensors: ["sensor.bedroom"],
        occupancy_sensors: ["binary_sensor.bedroom"],
        tuning_mode: "auto",
        kp: 0.2,
        ki: 0.000035,
        kd: 0,
      },
      {
        id: "living",
        solar_lights_mode:"auto",solar_lights:[],solar_sensor_reporting:"periodic",
        name: "Living Room",
        temperature_sensors: ["sensor.living"],
        occupancy_sensors: [],
        tuning_mode: "auto",
        kp: 0.2,
        ki: 0.000035,
        kd: 0,
      },
    ],
  };
  const entities = [
    ["light.bedroom_lamp","Bedroom lamp","off","",""],
    ["light.grow","Grow light","on","",""],
    ["weather.home", "Hourly home forecast", "sunny", "", ""],
    ["sensor.room_light", "Room daylight", "1300", "lx", "illuminance"],
    ["switch.heat", "Upstairs heater", "unavailable", "", ""],
    ["sensor.bedroom", "Bedroom temperature", "69.1", "°F", "temperature"],
    ["sensor.living", "Living Room temperature", "66.7", "°F", "temperature"],
    ["sensor.new_room", "Study temperature", "68.2", "°F", "temperature"],
    ["sensor.power", "Furnace power", "320", "W", "power"],
    ["sensor.outside", "Outdoor temperature", "45", "°F", "temperature"],
    ["sensor.phone_alarm", "Matt’s next alarm", "2026-10-30T09:50:00Z", "", "timestamp"],
    ["person.matt", "Matt", "home", "", ""],
    ["binary_sensor.bedroom", "Bedroom presence", "on", "", "occupancy"],
    ["schedule.weekdays", "Weekday mornings", "off", "", ""],
  ].map(([entity_id, name, state, unit, device_class]) => ({ entity_id, name, state, unit, device_class }));
  const data = {
    unit: "°F",
    areas: [],
    entities,
    entries: [
      {
        entry_id: "upstairs",
        revision: "initial",
        name: "Upstairs",
        config: defaults,
        climate_entity: "climate.upstairs",
        issues: [
          {
            level: "error",
            title: "Heater disconnected",
            detail: "Heating control and learning are waiting for relay feedback.",
            tab: "equipment",
          },
          {
            level: "info",
            title: "Observation only",
            detail: "Shadow mode is on. Comfort Sense does not switch the heater.",
            tab: "equipment",
          },
        ],
        rooms: [
          {
            id: "bedroom",
            temperature: 69.1,
            occupancy: 100,
            active: true,
            learning: "Collecting: need at least 48 hours and 400 valid samples",
            learned: false,
          },
          {
            id: "living",
            temperature: 66.7,
            occupancy: 0,
            active: false,
            learning: "Waiting for observations",
            learned: false,
          },
        ],
        external_schedules: [
          {
            name: "Thermostat workday schedule",
            entity_id: "switch.schedule",
            days: ["mon", "tue", "wed", "thu", "fri"],
            timeslots: ["04:30 - 06:30"],
          },
          {
            name: "Thermostat weekend schedule",
            entity_id: "switch.weekend_schedule",
            days: ["fri", "sat"],
            timeslots: ["07:20 - 08:30"],
          },
        ],
        live: {
          mode: "heat",
          preset: "sleep",
          source: "Bedroom",
          reason: "Heater unavailable",
          temperature: 69.1,
          target: 65,
          demand: 0,
          observed: null,
          proposed: false,
          outdoor: 45,
          outdoor_compensation: { status: "Waiting for accepted model", coefficient: null, active: false },
          target_origin: "Sleep preset",
          morning: "Alarm connected",
          plans: [],
          average_learning: "Waiting for valid heating feedback",
        },
      },
    ],
  };
  await page.route("http://comfort.test/**", async (route) => {
    if (route.request().url().endsWith("icon.png"))
      return route.fulfill({ contentType: "image/png", body: icon });
    return route.fulfill({
      contentType: "text/html",
      body: '<html style="height:100%"><body style="margin:0;height:100%"><comfort-sense-panel></comfort-sense-panel></body></html>',
    });
  });
  await page.goto("http://comfort.test/");
  await page.addScriptTag({ content: source });
  await page.evaluate((data) => {
    window.consoleData = data;
    window.saved = [];
    window.consolePolls = 0;
    document.querySelector("comfort-sense-panel").hass = {
      states: {},
      config: {time_zone:"America/New_York"},
      locale: { language: "en-US" },
      callWS: async (command) => {
        if (command.type === "comfort_sense/dashboard")
          return { thermostats: [{ entity: "climate.upstairs", tuning: "sensor.renamed_status" }] };
        if (command.type === "comfort_sense/save") {
          window.saved.push(command);
          consoleData.entries[0].config = JSON.parse(JSON.stringify(command.config));
          consoleData.entries[0].revision = "saved";
          return { saved: true };
        }
        window.consolePolls++;
        return JSON.parse(JSON.stringify(consoleData));
      },
    };
  }, data);
  const nav = (name) => page.getByRole("tab", {name, exact: true});
  async function openPage(name) {
    const secondary = {"Heating": "equipment", "Presets": "advanced", "Solar gain": "solar", "Learning": "learning"};
    if (!secondary[name]) {
      await nav(name).click();
      return;
    }
    await nav(name === "Learning" ? "Overview" : "Settings").click();
    await page.locator(`#content button[data-tab="${secondary[name]}"]`).first().click();
  }
  async function openFold(id) {
    const fold = page.locator(`details[data-disclosure="${id}"]`);
    if (!(await fold.evaluate(el => el.open))) await fold.locator(":scope > summary").click();
  }
  await page.getByRole("heading", { name: "Upstairs", exact: true }).waitFor();
  assert.equal(await page.getByRole("heading", { name: "Heating unavailable", exact: true }).count(), 1);
  const nextAction = await page
    .getByRole("button", { name: "Check heater connection →", exact: true })
    .evaluate((el) => el.getBoundingClientRect().toJSON());
  assert.ok(nextAction.y + nextAction.height < (await page.evaluate(() => innerHeight)));
  assert.equal(await page.locator(".logo").evaluate((img) => img.complete && img.naturalWidth > 0), true);
  await page.evaluate(() => {
    const panel = document.querySelector("comfort-sense-panel");
    panel.hass = {...panel._hass, states: {
      "sensor.renamed_status": {state:"establishing", attributes:{
        validated_controllers:1, total_controllers:3, controllers:{bedroom:{
          stage:"full", sample_count:1300, daylight_sample_count:71,
          prediction_rate_rmse:0.82, prediction_rate_unit:"°F/h",
          validation_improvement_percent:41.7, model_applied:true,
          last_fit_result:"Accepted model retained",
        }},
      }},
      "climate.upstairs": {state:"heat", attributes:{
        solar_gain:{enabled:true, status:"Hourly forecast connected", training_confidence:"Learning",
          baseline_reduction_percent:0, rooms:[{id:"bedroom", sensor:"sensor.bedroom_lux",
            status:"Daylight confirmed · collecting response"}]},
        outdoor_compensation:{status:"Learned", applied_duty_percent:12},
      }},
    }};
  });
  await openPage("Learning");
  const bedroomLearning = page.locator('details[data-disclosure="learning-bedroom"]');
  const trainingSummary = bedroomLearning.locator("summary");
  assert.equal(await bedroomLearning.evaluate(el => el.open), false);
  await trainingSummary.click();
  await bedroomLearning.getByText("0.82 °F/h",{exact:true}).waitFor();
  await bedroomLearning.getByText("71",{exact:true}).waitFor();
  await page.getByText("Hourly forecast connected · 0 percentage points of baseline reduction",{exact:true}).waitFor();
  await bedroomLearning.getByText("41.7%",{exact:true}).waitFor();
  await page.evaluate(async () => {
    const panel = document.querySelector("comfort-sense-panel");
    const sensor = panel._hass.states["sensor.renamed_status"];
    sensor.attributes.controllers.bedroom.daylight_sample_count = 93;
    consoleData.entries[0].config.rooms[0].name = "Main Bedroom";
    await panel.load(true);
  });
  await trainingSummary.getByText("Main Bedroom",{exact:true}).waitFor();
  await page.getByText("93",{exact:true}).waitFor();
  assert.equal(await page.locator('details[data-disclosure="learning-bedroom"]').evaluate(el =>
    el.open && el.querySelector("summary") === el.getRootNode().activeElement), true);
  await page.evaluate(async () => {
    const panel = document.querySelector("comfort-sense-panel");
    consoleData.entries[0].config.rooms[0].name = "Bedroom";
    panel.hass = {...panel._hass, states:{}};
    await panel.load(true);
  });
  await bedroomLearning.getByText("Waiting for data",{exact:true}).waitFor();
  await openPage("Overview");
  const output = process.env.SCREENSHOT_DIR;
  if (output) {
    fs.mkdirSync(output, { recursive: true });
    await page.screenshot({ path: path.join(output, "overview-desktop.png"), fullPage: true });
    for (const label of ["Rooms", "Schedules", "Settings", "Heating", "Presets"]) {
      await openPage(label);
      await page.screenshot({
        path: path.join(output, label.toLowerCase() + "-desktop.png"),
        fullPage: true,
      });
    }
    await page.setViewportSize({ width: 390, height: 844 });
    for (const label of ["Overview", "Rooms", "Schedules", "Settings", "Heating", "Presets"]) {
      await openPage(label);
      await page.screenshot({
        path: path.join(output, label.toLowerCase() + "-setup-mobile.png"),
        fullPage: true,
      });
    }
    await page.setViewportSize({ width: 1440, height: 1400 });
  }
  await openPage("Rooms");
  // Both HA state events and the periodic console refresh rebuild Overview.
  // User-opened sections, keyboard focus and reading position must survive both.
  await openPage("Overview");
  await page.setViewportSize({ width: 390, height: 844 });
  await page.getByText("Heating & learning details", { exact: true }).click();
  const beforeRefresh = await page.locator("comfort-sense-panel").evaluate((el) => {
    const summary = el.shadowRoot.querySelector(".diagnostics summary");
    summary.focus();
    return el.shadowRoot.querySelector("main").scrollTop;
  });
  await page.locator("comfort-sense-panel").evaluate((el) => {
    el.hass = {
      ...el._hass,
      states: {
        "climate.upstairs": {
          state: "heat",
          attributes: {
            current_temperature: 69.2,
            temperature: 65,
            requested_duty_percent: 37,
            active_room: "Bedroom",
            control_reason: "Heater unavailable",
          },
        },
      },
    };
  });
  await page.getByText("37% demand", { exact: true }).waitFor();
  const viewState = () =>
    page.locator("comfort-sense-panel").evaluate((el) => ({
      open: el.shadowRoot.querySelector(".diagnostics").open,
      scroll: el.shadowRoot.querySelector("main").scrollTop,
      focused: el.shadowRoot.activeElement === el.shadowRoot.querySelector(".diagnostics summary"),
    }));
  assert.deepEqual(await viewState(), { open: true, scroll: beforeRefresh, focused: true });
  await page.locator("comfort-sense-panel").evaluate((el) => el.load(true));
  assert.deepEqual(await viewState(), { open: true, scroll: beforeRefresh, focused: true });
  const polls = await page.evaluate(() => window.consolePolls);
  await page.waitForFunction((previous) => window.consolePolls > previous, polls, { timeout: 20000 });
  assert.deepEqual(await viewState(), { open: true, scroll: beforeRefresh, focused: true });
  await page.getByText("Heating & learning details", { exact: true }).click();
  await page.locator("comfort-sense-panel").evaluate((el) => el.load(true));
  assert.equal((await viewState()).open, false);
  await page.setViewportSize({ width: 1440, height: 1400 });
  await openPage("Rooms");
  assert.equal(await page.getByRole("combobox", { name: "Temperature sensors" }).count(), 0);
  await openFold("edit-room:bedroom");
  assert.equal(await page.getByRole("combobox", { name: "Temperature sensors" }).count(), 1);
  const order = await page.locator("comfort-sense-panel").evaluate((el) => {
    const root = el.shadowRoot;
    return {
      room: root.querySelector(".room-editor").getBoundingClientRect().top,
      behavior: [...root.querySelectorAll("summary")]
        .find((e) => e.textContent.includes("Room behavior"))
        .getBoundingClientRect().top,
    };
  });
  assert.ok(order.room < order.behavior);
  if(!await page.locator('details[data-disclosure="room-behavior"]').evaluate(el=>el.open))
    await page.locator('details[data-disclosure="room-behavior"] > summary').click();
  const minimum=page.getByRole('spinbutton',{name:'Minimum occupied time (minutes)',exact:false});
  assert.equal(await minimum.inputValue(),'5');
  assert.match(await page.locator('[data-occupancy-minimum-note]').textContent(),/5 minutes.*30 minutes.*16.7%/);
  await minimum.fill('6');
  assert.match(await page.locator('[data-occupancy-minimum-note]').textContent(),/6 minutes.*30 minutes.*20%/);
  assert.equal(await minimum.evaluate(el=>el===el.getRootNode().activeElement),true);
  await minimum.fill('5');
  if(output){
    await minimum.scrollIntoViewIfNeeded();
    await page.screenshot({path:path.join(output,'minimum-occupied-time-desktop.png'),fullPage:true});
    await page.setViewportSize({width:390,height:844});
    await minimum.scrollIntoViewIfNeeded();
    await page.screenshot({path:path.join(output,'minimum-occupied-time-mobile.png'),fullPage:true});
    await page.setViewportSize({width:1440,height:1400});
  }
  await page.locator('details[data-disclosure="room-behavior"] > summary').click();

  const picker = page.locator("sense-entity-picker").first();
  const calculation = page.locator('[data-field="rooms.0.temperature_calculation"]');
  assert.equal(await calculation.isVisible(), false);
  await picker.getByRole("combobox").fill("Study");
  await picker.getByRole("option").filter({ hasText: "Study temperature" }).click();
  assert.equal(await calculation.isVisible(),true);
  await calculation.selectOption("median");
  await calculation.selectOption("average");
  await calculation.selectOption("adaptive");
  assert.equal(await calculation.inputValue(),"adaptive");
  assert.equal(
    await picker.getByRole("button", { name: "Remove Study temperature", exact: true }).count(),
    1,
  );
  await picker.getByRole("combobox").fill("power");
  assert.equal(await picker.getByRole("option").count(), 0);
  await picker.getByRole("combobox").fill("spare");
  await page.locator("comfort-sense-panel").evaluate(async el => {
    window.consoleData.entities.push({
      entity_id: "sensor.spare", name: "Spare temperature", state: "70.2",
      unit: "°F", device_class: "temperature",
    });
    await el.load(true);
  });
  assert.equal(await picker.getByRole("combobox").inputValue(), "spare");
  assert.equal(await picker.getByRole("option").filter({hasText:"Spare temperature"}).isVisible(), true);
  assert.equal(await picker.getByRole("combobox").evaluate(input => input === input.getRootNode().activeElement), true);
  await page.locator("comfort-sense-panel").evaluate(async el => {
    window.consoleData.entities = window.consoleData.entities.filter(entity => entity.entity_id !== "sensor.spare");
    await el.load(true);
  });
  assert.equal(await picker.getByRole("option").count(), 0);
  await picker.getByRole("combobox").press("Escape");
  await page.getByRole("button", { name: "Save changes", exact: true }).click();
  assert.equal(await page.getByRole("dialog").count(), 0);
  await page.getByRole("status").filter({ hasText: "Settings saved" }).waitFor();
  const saved = await page.evaluate(() => window.saved.at(-1));
  assert.equal(saved.unit, "°F");
  assert.equal(saved.config.comfort_temperature, 70);
  assert.equal(saved.config.rooms[0].id, "bedroom");
  assert.equal(saved.config.rooms[0].temperature_calculation,"adaptive");
  assert.equal(saved.config.rooms[0].temperature_sensors.includes("sensor.new_room"), true);
  await page.locator("comfort-sense-panel").evaluate(async el => {
    window.consoleData.entries[0].rooms[0].temperature_input = {
      method:"adaptive", configured:2, available:2, reference_c:20, spread_c:2,
      persistent_difference:true, trend_sensor:"sensor.new_room"
    };
    await el.load(true);
  });
  const blendNote = await page.locator('[data-blend-note="0"]').textContent();
  assert.match(blendNote, /Mean 68°F · Spread 3.6°F/);
  assert.doesNotMatch(blendNote, /check placement|disagree/i);
  await openPage("Presets");
  await openFold("guest-mode");
  const guestRoom = page.locator('[data-field="guest_room"]');
  assert.equal(await guestRoom.locator('option[value="bedroom"]').count(), 0);
  await guestRoom.selectOption("living");
  await page.getByRole("switch", {name:"Guest mode",exact:true}).check();
  assert.equal(await page.locator("comfort-sense-panel").evaluate(el => el.draft.guest_mode), true);
  await openFold("preset-behavior");
  await page.locator('[data-field="sleep_room"]').selectOption("living");
  assert.equal(await page.locator("comfort-sense-panel").evaluate(el => el.draft.guest_mode), false);
  assert.equal(await guestRoom.inputValue(), "");
  await page.getByRole("button", { name: "Discard", exact: true }).click();
  assert.equal(await page.getByText("Proportional · Kp", { exact: true }).count(), 0);
  await page.getByText("PID tuning & learning", { exact: true }).click();
  await page.getByRole("combobox", { name: "Average PID tuning", exact: true }).selectOption("manual");
  assert.equal(await page.getByText("Proportional · Kp", { exact: true }).count(), 1);
  await page.getByRole("button", { name: "Discard", exact: true }).click();
  await openPage("Schedules");
  await openFold("external-schedules");
  assert.equal(await page.getByText("Multiple schedules on Friday.", { exact: true }).count(), 1);
  await openFold("phone-alarm");
  await openFold("warmup-limits");
  assert.equal(await page.getByRole("combobox", {name:"Rooms to prepare",exact:true}).isVisible(),true);
  await page.getByRole("combobox", {name:"Rooms to prepare",exact:true}).focus();
  await page.getByRole("combobox", {name:"Rooms to prepare",exact:true}).selectOption("Average");
  assert.equal(await page.locator("comfort-sense-panel").evaluate(el=>el.draft.morning_source),"Average");
  assert.equal(await page.getByText("Save to calculate the heating start.",{exact:true}).count(),1);
  assert.equal(await page.getByRole('combobox',{name:'Rooms to prepare',exact:true}).evaluate(el=>el===el.getRootNode().activeElement),true);
  await page.getByRole('spinbutton',{name:'Wake-up temperature (°F)',exact:true}).fill('69');
  assert.equal(await page.getByText('Average of all rooms · 69°F',{exact:true}).count(),1);
  assert.equal(await page.getByRole('spinbutton',{name:'Wake-up temperature (°F)',exact:true}).inputValue(),'69');
  const alarm = page
    .locator("sense-entity-picker")
    .filter({ has: page.getByRole("combobox", { name: "Next-alarm sensors", exact: true }) });
  assert.equal(await alarm.getByText("2026-10-30T09:50:00Z", { exact: true }).count(), 0);
  await openFold("weekly-schedules");
  await page.getByRole("button", { name: "+ Connect schedule" }).click();
  await page.getByRole("textbox", { name: "Schedule name", exact: true }).fill("Weekday wake-up");
  const schedule = page
    .locator("sense-entity-picker")
    .filter({ has: page.getByRole("combobox", { name: "Schedule helper" }) });
  await schedule.getByRole("combobox").fill("Weekday");
  await schedule.getByRole("option").filter({ hasText: "Weekday mornings" }).click();
  await openPage("Heating");
  await page.getByText("Protection & cycling", { exact: true }).click();
  await page.getByRole("spinbutton", { name: "Minimum on time (minutes)", exact: false }).fill("6");
  assert.equal(await page.locator("comfort-sense-panel").evaluate((el) => el.draft.min_on_seconds), 360);
  await openFold("heater-connection");
  await page.getByRole("switch", { name: "Observation only (Shadow mode)" }).uncheck();
  await page.getByRole("button", { name: "Save changes", exact: true }).click();
  assert.equal(await page.getByRole("button", { name: "Enable & save", exact: true }).isDisabled(), true);
  await page.getByRole("checkbox", { name: "I have stopped other controllers of this relay." }).check();
  assert.equal(await page.getByRole("button", { name: "Enable & save", exact: true }).isEnabled(), true);
  await page.getByRole("button", { name: "Keep editing" }).click();
  await page.getByRole("button", { name: "Discard", exact: true }).click();
  await page.setViewportSize({ width: 390, height: 844 });
  await openPage("Rooms");
  const overflow = await page.locator("comfort-sense-panel").evaluate((el) => {
    let root = el.shadowRoot;
    return [...root.querySelectorAll("main,.card,.fields,header,.top,.footer")].some(
      (e) => e.scrollWidth > e.clientWidth + 2,
    );
  });
  assert.equal(overflow, false);
  if (output) await page.screenshot({ path: path.join(output, "rooms-mobile.png"), fullPage: true });
  await openPage("Overview");
  // HA's custom-panel ancestors need not declare a definite percentage height.
  // The save bar must still stay within the viewport on a long page.
  await page.evaluate(() => {
    const wrapper = document.createElement("div");
    document.body.append(wrapper);
    wrapper.append(document.querySelector("comfort-sense-panel"));
  });
  const layout = await page.locator("comfort-sense-panel").evaluate((el) => ({
    panel: el.getBoundingClientRect().height,
    footer: el.shadowRoot.querySelector(".footer").getBoundingClientRect().bottom,
    viewport: innerHeight,
  }));
  assert.ok(layout.footer <= layout.viewport + 1);
  assert.equal(await page.locator(".footer").isVisible(), false);
  for (const width of [320, 390]) {
    await page.setViewportSize({width, height: 844});
    for (const label of ["Overview", "Rooms", "Schedules", "Settings"]) {
      const rect = await nav(label).boundingBox();
      assert.ok(rect && rect.x >= 0 && rect.x + rect.width <= width + 1 && rect.height >= 44);
    }
  }
  await page.setViewportSize({width: 320, height: 740});
  for (const name of ["Settings", "Presets", "Heating", "Solar gain", "Learning", "Overview"]) {
    await openPage(name);
    const fits = await page.locator("comfort-sense-panel").evaluate(el =>
      [...el.shadowRoot.querySelectorAll("header, main, .card, .scannable")].every(node => node.scrollWidth <= node.clientWidth + 2));
    assert.ok(fits, `${name} should fit a 320px phone`);
  }
  await page.setViewportSize({width: 390, height: 844});
  assert.ok(Math.abs(layout.panel - layout.viewport) <= 1);
  if (output) await page.screenshot({ path: path.join(output, "overview-mobile.png"), fullPage: true });
  await page.setViewportSize({ width: 1440, height: 1100 });
  await page.locator("comfort-sense-panel").evaluate((el) => {
    Object.entries({
      "--primary-background-color": "#111b21",
      "--card-background-color": "#19262e",
      "--primary-text-color": "#e6eef0",
      "--secondary-text-color": "#a4b8c1",
      "--divider-color": "#30434e",
      "--primary-color": "#61cccb",
      "--secondary-background-color": "#243640",
      "--text-primary-color": "#102226",
    }).forEach(([key, value]) => el.style.setProperty(key, value));
  });
  if (output) await page.screenshot({ path: path.join(output, "overview-dark.png"), fullPage: true });
  assert.deepEqual(errors, []);
  // Section state survives settings edits and navigation, and follows room IDs
  // rather than list positions. Each thermostat has independent view state.
  await openPage("Rooms");
  await page.getByText("Room behavior", { exact: true }).click();
  await page.getByRole("button", { name: "Fast 10 min", exact: true }).click();
  assert.equal(
    await page.locator('details[data-disclosure="room-behavior"]').evaluate((el) => el.open),
    true,
  );
  await openFold("edit-room:bedroom");
  await openFold("room-options:bedroom");
  await page.locator("comfort-sense-panel").evaluate((el) => {
    el.draft.rooms.reverse();
    el.render();
  });
  assert.equal(
    await page.locator('details[data-disclosure="room-options:bedroom"]').evaluate((el) => el.open),
    true,
  );
  assert.equal(
    await page.locator('details[data-disclosure="room-options:living"]').evaluate((el) => el.open),
    false,
  );
  await page.getByRole("button", { name: "Discard", exact: true }).click();
  await openPage("Presets");
  await openPage("Rooms");
  assert.equal(
    await page.locator('details[data-disclosure="room-behavior"]').evaluate((el) => el.open),
    true,
  );
  await openPage("Overview");
  await page.getByText("Heating & learning details", { exact: true }).click();
  await page.locator("comfort-sense-panel").evaluate(async (el) => {
    const other = JSON.parse(JSON.stringify(window.consoleData.entries[0]));
    other.entry_id = "downstairs";
    other.name = "Downstairs";
    window.consoleData.entries.push(other);
    await el.load(true);
  });
  await page.getByRole("combobox", { name: "Choose thermostat", exact: true }).selectOption("downstairs");
  assert.equal((await viewState()).open, false);
  await page.getByRole("combobox", { name: "Choose thermostat", exact: true }).selectOption("upstairs");
  assert.equal((await viewState()).open, true);
  await openPage("Presets");
  if (!await page.locator('details[data-disclosure="preset-behavior"]').evaluate((el) => el.open))
    await page.locator('details[data-disclosure="preset-behavior"] > summary').click();
  assert.equal(
    await page.getByRole("spinbutton", { name: "Manual hold duration (minutes)", exact: false }).inputValue(),
    "60",
  );
  await openPage("Overview");
  await page.locator("comfort-sense-panel").evaluate((el) => {
    el.entry.live.manual_until = Date.parse("2026-12-02T23:00:00Z") / 1000;
    el.entry.live.preset = "manual";
    el.entry.live.target_origin = "Manual hold";
    el._hass.states[el.entry.climate_entity].attributes.manual_hold_until = "2026-12-02T23:00:00Z";
    el._hass.config = { ...el._hass.config, time_zone: "America/New_York" };
    el.render();
  });
  await page.getByText("Hold until 6:00 PM", { exact: true }).waitFor();
  await page.locator('comfort-sense-panel').evaluate(async el=>{
    const entry=window.consoleData.entries[0];
    entry.revision='morning-preview';entry.config.morning_source='Average';
    entry.config.morning_target=68;entry.config.shadow=false;
    const wake=new Date();wake.setUTCHours(10,50,0,0);if(wake.getTime()<=Date.now())wake.setUTCDate(wake.getUTCDate()+1);
    const plan={binding_id:'morning_alarm',name:'Morning comfort',source:'Average',source_name:'Average',target:20,start:wake.getTime()/1000,end:wake.getTime()/1000+3600,estimated_start:wake.getTime()/1000-5400,heat_needed:true,status:'scheduled',active:false,selected:false,confidence:'learned'};
    entry.live={...entry.live,mode:'heat',preset:'sleep',morning_plan:plan,plans:[plan],morning:'Alarm connected'};
    const alarm=window.consoleData.entities.find(e=>e.entity_id==='sensor.phone_alarm');alarm.state=wake.toISOString();alarm.name='Phone wake-up alarm';
    entry.issues=[];el.dirty=false;await el.load();
  });
  await openPage("Schedules");
  await openFold("warmup-limits");
  assert.equal(await page.getByRole('combobox',{name:'Rooms to prepare',exact:true}).inputValue(),'Average');
  assert.equal(await page.getByText(/Heating starts ≈/).count(),1);
  await page.locator('comfort-sense-panel').evaluate(el=>{
    const plan=el.entry.live.morning_plan;
    const original={...plan};
    Object.assign(plan,{status:'waiting_for_sensors',waiting_for:['Study','Outdoor temperature'],estimated_start:null});
    const preview=el.planPreview();
    Object.assign(plan,original);
    if(!preview.includes('Waiting for Study, Outdoor temperature')||/Heating starts|Learned estimate|Learning estimate/.test(preview))
      throw new Error('Startup preview showed a premature heating estimate');
  });
  if(output){
    await page.setViewportSize({width:1440,height:1400});
    const plan=page.locator('[data-plan-preview]');
    assert.equal(await plan.locator('p.state-note').evaluate(el=>getComputedStyle(el).display),'block');
    await page.screenshot({path:path.join(output,'morning-average-desktop.png'),fullPage:true});
    await page.setViewportSize({width:390,height:844});
    await page.screenshot({path:path.join(output,'morning-average-mobile.png'),fullPage:true});
  }
  assert.deepEqual(errors, []);
  await openPage("Solar gain");
  await openFold("solar-room:bedroom");
  const daylight=page.locator('sense-entity-picker').filter({has:page.getByRole('combobox',{name:'Light sensor · Bedroom',exact:true})});
  await daylight.getByRole('combobox').fill('sensor.');
  assert.equal(await daylight.getByRole('option').filter({hasText:'Room daylight'}).count(),1);
  assert.equal(await daylight.getByRole('option').filter({hasText:'Furnace power'}).count(),0);
  await daylight.getByRole('option').filter({hasText:'Room daylight'}).click();
  await openFold("solar-input-options:bedroom");
  await page.locator('[data-field="rooms.0.solar_sensor_reporting"]').selectOption('on_change');
  assert.equal(await page.locator('comfort-sense-panel').evaluate(el=>el.draft.rooms[0].solar_sensor_reporting),'on_change');
  await openFold("solar-weather");
  const weather=page.locator('sense-entity-picker').filter({has:page.getByRole('combobox',{name:'Hourly weather forecast',exact:true})});
  await weather.getByRole('combobox').fill('Hourly');
  await weather.getByRole('option').filter({hasText:'Hourly home forecast'}).click();
  await openFold("solar-input-options:bedroom");
  await page.locator('[data-field$=".solar_lights_mode"]').first().selectOption('selected');
  const affecting=page.locator('sense-entity-picker').filter({has:page.getByRole('combobox',{name:'Affecting lights · Bedroom',exact:true})});
  await affecting.getByRole('combobox').fill('Bedroom lamp');
  await affecting.getByRole('option').filter({hasText:'Bedroom lamp'}).click();
  assert.deepEqual(await page.locator('comfort-sense-panel').evaluate(el=>el.draft.rooms.find(r=>r.id==='bedroom').solar_lights),['light.bedroom_lamp']);
  assert.equal(await page.locator('comfort-sense-panel').evaluate(el=>el.draft.rooms.find(r=>r.id==='bedroom').solar_lights_mode),'selected');
  await page.getByRole('switch',{name:'Enable solar gain',exact:true}).check();
  assert.equal(await page.locator('comfort-sense-panel').evaluate(el=>el.draft.solar_enabled),true);
  await page.getByRole('switch',{name:'Enable solar gain',exact:true}).uncheck();
  assert.equal(await page.locator('comfort-sense-panel').evaluate(el=>el.draft.rooms.find(r=>r.id==='bedroom').solar_sensor),'sensor.room_light');
  assert.equal(await page.locator('comfort-sense-panel').evaluate(el=>el.draft.solar_weather_entity),'weather.home');
  await page.getByText('How sunlight is credited',{exact:true}).click();
  const pickerNode=await page.locator('comfort-sense-panel').evaluate(el=>{window.solarPicker=el.shadowRoot.querySelector('sense-entity-picker');return true;});
  await page.locator('comfort-sense-panel').evaluate(async el=>{await el.load(true);});
  assert.equal(await page.locator('details[data-disclosure="solar-learning"]').evaluate(el=>el.open),true);
  assert.equal(await page.locator('comfort-sense-panel').evaluate(el=>window.solarPicker===el.shadowRoot.querySelector('sense-entity-picker')),true);
  if(output){
    await page.setViewportSize({width:1440,height:1400});await page.screenshot({path:path.join(output,'solar-desktop.png'),fullPage:true});
    await page.setViewportSize({width:390,height:844});await page.screenshot({path:path.join(output,'solar-mobile.png'),fullPage:true});
  }
  assert.deepEqual(errors,[]);
  await openPage("Heating");
  await page.locator('details[data-disclosure="heat-sources"] > summary').click();
  await page.getByRole("button", {name: "Add heat source"}).click();
  const power = page.getByRole("combobox", {name: "Activity or power", exact: true});
  await power.fill("sensor.");
  assert.equal(await page.getByRole("option").filter({hasText: "Outdoor temperature"}).count(), 0);
  await page.getByRole("option").filter({hasText: "Furnace power"}).click();
  await page.locator('details[data-disclosure="heat-source-rooms:0"] > summary').click();
  await page.locator('[data-heat-room="0"][value="living"]').check();
  assert.deepEqual(await page.locator("comfort-sense-panel").evaluate(el => el.draft.heat_sources),
    [{entity_id: "sensor.power", rooms: ["living"]}]);
  await page.locator("comfort-sense-panel").evaluate(async el => { await el.load(true); });
  assert.equal(await page.locator('details[data-disclosure="heat-sources"]').evaluate(el => el.open), true);
  assert.equal(await page.locator('[data-heat-room="0"][value="living"]').isChecked(), true);
  await page.getByRole("button", {name: "Remove source", exact: true}).click();
  assert.deepEqual(await page.locator("comfort-sense-panel").evaluate(el => el.draft.heat_sources), []);
  await openPage("Solar gain");
  await page.locator('comfort-sense-panel').evaluate(el=>{delete el.entry.config.solar_enabled;el.render();});
  assert.equal(await page.getByRole('heading',{name:'Restart Home Assistant to activate Solar gain',exact:true}).count(),1);
  assert.equal(await page.getByRole('switch',{name:'Enable solar gain',exact:true}).count(),0);
  if (output) {
    await page.locator("comfort-sense-panel").evaluate(async el => {
      el.style.cssText = "";
      const entry = window.consoleData.entries[0];
      entry.config.solar_enabled = false;
      entry.config.shadow = false;
      entry.issues = [];
      const heater = window.consoleData.entities.find(entity => entity.entity_id === entry.config.heater);
      heater.state = "off";
      const climate = el._hass.states[entry.climate_entity];
      climate.state = "heat";
      Object.assign(climate.attributes, {
        current_temperature: 68.2, temperature: 68, active_room: "Living Room",
        preset_mode: "comfort", target_origin: "Comfort preset", manual_hold_until: null,
        requested_duty_percent: 12, observed_relay_on: false, control_reason: "Room control",
      });
      el.dirty = false;
      await el.load();
    });
    await openPage("Overview");
    await page.setViewportSize({width: 1280, height: 760});
    await page.screenshot({path: path.join(output, "console-overview.png")});
    await page.setViewportSize({width: 390, height: 844});
    await openPage("Presets");
    await page.screenshot({path: path.join(output, "console-presets-mobile.png")});
    await openPage("Rooms");
    await page.screenshot({path: path.join(output, "console-rooms-mobile.png")});
  }
  console.log(
    "Console browser checks passed: live/poll refresh state, focus and scroll; settings edits, stable room IDs and thermostat isolation; entity filters, Fahrenheit payload, schedule draft, active-control review, mobile layout and logo.",
  );
  await browser.close();
})().catch((error) => {
  console.error(error);
  process.exit(1);
});
