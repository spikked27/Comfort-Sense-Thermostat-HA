<p align="center">
  <img src="docs/assets/logo.png" alt="Comfort Sense Thermostat logo" width="160" />
</p>

<h1 align="center">Comfort Sense Thermostat</h1>

<p align="center"><strong>Comfort in the rooms you use. Warmth when you need it.</strong><br />
Room-aware PID heating for Home Assistant, with occupancy-based room selection and learned Ready by preheating for schedules and phone alarms.</p>

<p align="center">
  <a href="https://github.com/spikked27/Comfort-Sense-Thermostat-HA/actions/workflows/validate.yml"><img src="https://github.com/spikked27/Comfort-Sense-Thermostat-HA/actions/workflows/validate.yml/badge.svg" alt="Validation status" /></a>
  <img src="https://img.shields.io/badge/Home_Assistant-2026.10%2B-18BCF2" alt="Home Assistant 2026.10 or newer" />
  <img src="https://img.shields.io/badge/HACS-custom_repository-41BDF5" alt="HACS custom repository" />
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-green" alt="MIT license" /></a>
  <img src="https://img.shields.io/badge/status-alpha-orange" alt="Experimental alpha" />
</p>

<p align="center">
  <a href="https://my.home-assistant.io/redirect/hacs_repository/?owner=spikked27&amp;repository=Comfort-Sense-Thermostat-HA&amp;category=integration"><img src="https://my.home-assistant.io/badges/hacs_repository.svg" alt="Add Comfort Sense Thermostat to HACS" /></a>
</p>

<p align="center"><a href="docs/GETTING_STARTED.md">Getting started</a> · <a href="docs/USER_GUIDE.md">User guide</a> · <a href="docs/MIGRATION.md">Switching from Smart Thermostat</a> · <a href="https://github.com/spikked27/Comfort-Sense-Thermostat-HA/issues">Help &amp; issues</a></p>

## What it does

**Visual setup is built in.** Open **Comfort Sense** in the HA sidebar for a live
thermostat overview, expandable room editors, searchable sensor pickers and
upcoming warm-up plans. Open **Settings** for heating
inputs, preset temperatures and solar gain.
[Console guide →](docs/CONSOLE.md)

[![Comfort Sense console with example data](docs/assets/console.png)](docs/CONSOLE.md)

Most thermostats measure one spot in your home. Comfort Sense uses the rooms you
actually spend time in. Add your room temperature and occupancy sensors, choose
one thermostat target, and let Auto follow the most occupied room using a moving occupancy window.

Occupancy scores measure occupied time in the trailing 10, 30 or 60 minutes for
Fast, Medium or Slow reaction. After a restart or configuration reload, Comfort
Sense rebuilds that window from Home Assistant Recorder so room selection does
not start over. When Recorder is unavailable, saved recent observations provide
a fallback; unobserved downtime is not counted as occupied time.
You can also pin a room or use the whole-home average.

| Feature | What it means for you |
|---|---|
| **Room-aware comfort** | One thermostat target follows the most occupied room or equally averages rooms within an adjustable occupancy tolerance. |
| **A proper Average mode** | An equal-room average has its own PID controller and tuning settings, including in Away mode. |
| **Your choice of tuning** | Automatic tuning uses larger initial steps and smaller adjustments as tracking improves. It preserves accumulated error through gain changes and checks each trial before refitting. Manual tuning is available for each room and Average. |
| **PID memory and diagnostics** | Keep maintenance compensation on target increases; safely recover it after brief restarts. Download P/I/D diagnostics without extra controls. |
| **Learning for slow heat** | Learns from ordinary heating, rather than forcing a rapid on/off autotune experiment. |
| **Multiple sensors in one room** | Select Adaptive, Average or Median in Rooms. See the mean or median and the spread between sensors. Adaptive follows quicker changes and smooths delayed readings. Compare prediction errors in Learning. |
| **Outdoor temperature** | Helps estimate heat loss and how early a room needs to start warming. |
| **Optional solar gain** | Configure room light sensors and an hourly weather source in the sidebar GUI. Learn validated daylight heat contributions without speculative pre-dawn reductions. |
| **Ready by heating** | Aim for your target by a Scheduler Comfort event, a native Schedule block, or a phone alarm. |
| **Away, Sleep and Boost** | Use a lower away target, focus on a sleeping room, or run a timed Boost that keeps its end time when you save routine settings. |
| **[Guest mode](docs/USER_GUIDE.md#guest-mode)** | Average two bedrooms during Sleep, even when nobody is moving. Switch it off after the visit. |
| **Try it alongside your thermostat** | Shadow mode calculates demand without commanding your heater. Thermal identification pauses without zone heat feedback. |

Comfort Sense controls **one heating switch for one shared heating zone**. All rooms
receive heat together; Auto follows the leading occupancy group. Independent heating zones need separate hardware. Operation and learning stay local to Home Assistant.

## Install with HACS

[![Add Comfort Sense Thermostat to HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=spikked27&repository=Comfort-Sense-Thermostat-HA&category=integration)

1. Click the button above and open your Home Assistant instance.
2. Add the repository when prompted, then **download Comfort Sense Thermostat** in HACS.
3. **Restart Home Assistant.**
4. Go to **Settings → Devices & services → Integrations → Add integration** and choose
   **Comfort Sense Thermostat**.
5. Choose your heating switch, outdoor temperature sensor, and home-presence source.
   Keep **Shadow mode enabled**, then add your rooms and their sensors.
6. Review the setup and select **Heat** on the new thermostat to start shadow evaluation.

**Requirements:** Home Assistant 2026.10+, HACS for button installation, one heating
switch, and at least one room temperature sensor. Occupancy and home-presence sensors
enable room priority and automatic Away. Outdoor temperature enables thermal learning;
manual PID works without it.

If the button cannot open your instance, add
https://github.com/spikked27/Comfort-Sense-Thermostat-HA through **HACS → Custom
repositories**, choose **Integration**, and download it. This is a custom repository;
it is not yet included in the default HACS catalog.

[Full installation, manual installation, and troubleshooting →](docs/GETTING_STARTED.md)

> [!IMPORTANT]
> **Experimental alpha — start in Shadow mode.** Active control needs commissioning
> on your heating system. Heat/Off choices survive restarts and options reloads.
> New installs and the first upgrade from versions without saved HVAC mode start Off; select Heat once. Disable the previous controller before
> turning Shadow off. Temperature fields and the climate card use your
> Home Assistant **Celsius or Fahrenheit** preference.

## Everyday use

**Dashboard cards are included.** Choose **Comfort Sense · Full, Medium, or Compact**
in the native card picker. Rooms and sensors follow the integration automatically.
Tap **−** or **+** to see the requested target immediately. **Setting…** stays
visible until Home Assistant confirms it. Tap readings for Home Assistant's
More Info dialog. [Cards and previews →](docs/DASHBOARD.md)

On the [temperature graph](docs/DASHBOARD.md#reading-a-warm-up), purple shows
preheating, amber dashes show the regular target, and orange shading shows
furnace activity. Tap a purple segment for the alarm or schedule deadline.

| Control | Use it for |
|---|---|
| **Thermostat card** | Heat/Off, the temperature target, and Comfort, Away, Sleep, Boost and Vacation presets. |
| **Temperature source** | Auto, Average, or a particular room. |
| **Active room and Room occupancy** | Seeing which room Auto follows and its recent occupancy score. |
| **Schedules** | View the next warm-up, connect a native Schedule helper, or follow Comfort events from Scheduler. |
| **Room and Average temperature sensors** | Readings, learning status and excluded sensors. |
| **Heat demand and Control status** | Understanding heat requests and Shadow behavior. |

Turning the thermostat dial starts a **temporary hold**, one hour by default. While nobody is home, selecting any regular preset starts the same hold at that preset's temperature. This applies to automations too. Normal presence and schedule control resumes when the hold expires. Adjust the duration under device **Configuration** or **Settings → Presets → Holds & Sleep room**. Away uses its configured target and Average controller. At home, Boost uses its own timer.

Select **Vacation** to hold the current target indefinitely. Adjust it with the dial and select another preset to end Vacation. Automatic Away, schedules and alarm warm-up pause until you exit. Vacation and its target survive a Home Assistant restart.

Relay limits are under **Settings → Heating → Protection & cycling** or the native **Configure → Advanced** flow.

Under **Settings → Heating → Other heat sources**, add an on/off entity or a power sensor for a shared furnace, fireplace or appliance. Choose the rooms it warms, or leave the room list clear to include all rooms. Comfort Sense observes the sources and learns their heat contribution during periods when the zone relay is off. A validated contribution can reduce baseline PID demand while its heat is present. An unavailable input provides no heat credit.

Open **Comfort Sense → Schedules** to see the next Ready by deadline and estimated
heating start. If you use **Scheduler**, schedule the thermostat's **Comfort**
preset in your existing Scheduler card. Comfort Sense reads those times directly.
You can also connect a native Home Assistant **Schedule helper** or use an alarm
from a selected phone. A lower target takes effect at its scheduled time. Warm-up
estimates depend on the room model and available heating capacity.

After a restart, [Ready by waits for the temperature sensors](docs/SCHEDULING.md#when-sensors-reconnect)
before planning an early start. The Schedules page lists missing readings.
The thermostat continues normal heating and room protection with valid inputs.

**Samsung Clock** can report Sleep mode as a wake-up alarm. Comfort Sense skips
likely Sleep mode events exactly three seconds past the minute. The **Ready by**
sensor lists skipped events under `ignored_alarms`.
[How the Samsung filter works](docs/SCHEDULING.md#wake-up-window-and-samsung-sleep-mode)

[Scheduler, native schedules, and phone alarms](docs/SCHEDULING.md)

[Presets, schedules, tuning choices and diagnostics explained →](docs/USER_GUIDE.md)

[Dashboard cards for active room, temperatures and occupancy →](docs/DASHBOARD.md)

[Occupancy grouping, live Configuration entities and room protection →](docs/ROOM_PROTECTION.md)

## Documentation and support

- [Getting started](docs/GETTING_STARTED.md) — installation, first room and commissioning.
- [Visual console](docs/CONSOLE.md) — room setup, entity selection and live input health.
- [Solar gain](docs/SOLAR.md) — optional room light sensors, daylight learning and forecast timing.
- [User guide](docs/USER_GUIDE.md) — controls, schedules, tuning and common questions.
- [Migration](docs/MIGRATION.md) — replace Smart Thermostat and room templates.
- [Control design](docs/CONTROL.md) — PID units, thermal models and learning quality gates.
- [Ready by heating](docs/SCHEDULING.md) covers Scheduler, native Schedule helpers and phone alarms.
- [Verification](docs/TESTING.md) — control/runtime and real Home Assistant integration tests.
- [Changelog](CHANGELOG.md) · [Contributing](CONTRIBUTING.md) · [Security and privacy](SECURITY.md).

For help, [open an issue](https://github.com/spikked27/Comfort-Sense-Thermostat-HA/issues/new/choose)
with your version, symptoms and redacted diagnostics. Keep household histories and
credentials out of public reports. Field comfort and warm-up performance still need
validation on real heating systems.

MIT licensed. An independent community project, not an official Home Assistant integration.

### Card learning indicators and popups

Full cards show the active controller’s estimated solar warming rate (degrees per hour), PID tracking stage, solar model validation and outdoor model validation. These are evidence-based training stages, not accuracy percentages. A rejected candidate leaves the accepted model available while learning continues.

Set `expand_on_tap: true` on a Compact card to open a Full card with tabs for all permitted Comfort Sense thermostats. Rooms and thermostat tabs follow the integration automatically. Quick temperature buttons still act directly; detailed readings in the popup open native More Info. Full cards also accept `zone_tabs: true` independently.

Under **Settings → Solar gain**, choose each room’s illuminance sensor. Expand **Reporting & room lights** to select which lights affect it. Automatic detection uses its HA area. **Choose lights** lets you include only lamps visible to that sensor and exclude unrelated grow lights, decorative lights or indicator LEDs. Leave the selected list empty when no artificial lights affect the reading. Selected lights that are on or unavailable pause uncertain sunlight observations. Daylight, weather, sensor freshness and model validation remain required. Set **Light sensor reporting** to **Only when lux changes** for sleepy devices. This accepts the last valid reading for up to 24 hours while the sensor is available. Regular updates mode checks for a new report within 15 minutes. Changing the affecting lights resets that room’s solar calibration and Average solar calibration; ordinary thermal/PID learning is retained.
