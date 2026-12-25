# Dashboard cards

[Overview](../README.md) · [User guide](USER_GUIDE.md)

Comfort Sense includes its dashboard cards. Updating the integration updates the
cards too; there is no separate frontend repository or JavaScript file to copy.
The existing Comfort Sense logo and OLED-friendly black background are included.

## Add a card

1. Install or update Comfort Sense and restart Home Assistant.
2. Refresh the browser. Edit a dashboard, choose **Add card → By card**, and search
   for **Comfort Sense**.
3. Choose **Full**, **Medium**, or **Compact**. Use the visual editor to change the
   size later. Leave **Thermostats** empty to include every Comfort Sense zone, or
   select particular thermostats.

Select **one thermostat** for an individual card with its own border, branding,
Controls/History navigation and native Sections sizing. Add another card for a
second heating zone. Controls fit the card's width, including fractional targets;
no card-mod font overrides are needed. Leaving the selection empty retains the
combined view of all configured thermostats.

Room names, sensor assignments, occupancy, available room choices, and zone names
come from the integration. Adding, renaming, or removing a room updates the card
and its history legends. An unavailable sensor retains its place and shows
Offline. Changing readings does not reset the selected page, focused control,
or pinned graph reading.

Tap **−** or **+** to adjust the heating target by 1°F or 0.5°C. Each tap
updates the number immediately. **Setting…** means Home Assistant has yet to
confirm the new target. Keep tapping to adjust it further. While a request is
in progress, the card collects those taps and sends the final value next.
If the request fails or goes unconfirmed for 10 seconds, the card shows the
reported target and a message. The heating indicator still follows the relay,
which may stay on until its minimum run time ends.

Every size also shows forthcoming alarm warm-up: the alarm time, selected room or
average, wake-up target, and estimated heating start. **At target now** means the
selected source currently needs no early heat. Off, Shadow, and temporary
overrides show an explicit pause instead of promising a furnace start. The row
clears when the alarm is canceled, invalid, or its comfort period expires.

| Size | What it shows |
| --- | --- |
| **Full** | All selected zones, temperature and preset controls, active rooms, occupancy, heat demand, PID status, and interactive temperature/room/occupancy history. Optional cooling and furnace runtime. |
| **Medium** | The same zone controls in a narrower wall-panel layout. Tabs choose the zone; a separate History page keeps the main display clear. |
| **Compact** | Current temperature, target, active room, heating state, and quick preset controls. Alarm preheating and manual holds remain visible. |

### Full

![Full Comfort Sense card with sample data](assets/card-full.png)

### Medium

![Medium Comfort Sense card with sample data](assets/card-medium.png)

### Compact

![Compact Comfort Sense card with sample data](assets/card-compact.png)

*Previews use sample thermostat states.*

## Tap for details

Tap a temperature, room name, occupancy score, active-room label, heating state,
heat demand, PID status, or equipment reading to open that entity's native
**More Info** dialog. Each room's temperature and occupancy open their respective
Comfort Sense sensors. Unavailable entities still open for troubleshooting.

The plus/minus, power, preset, room selector, and navigation controls perform
their labeled actions. Temperature changes use Comfort Sense's temporary manual
hold; they do not overwrite the selected preset's temperature.

Hover over a graph to inspect readings. Tap to pin a timestamp, drag to select
another, or use arrow keys. Tap a value in the graph tooltip or a room legend to
open More Info. Escape or the tooltip's × clears the selection.

### Reading a warm-up

- **Amber dashes** show the regular target. While preheating, the card keeps
  the prior target visible when the same preset has a recorded reading before
  warm-up. If that reading is missing, the card leaves a gap.
- **Purple with a diamond** shows the temporary preheat goal. Tap the line to
  see the goal, whether an alarm or schedule requested it, and the Ready by time.
  The Preheat legend appears only in time ranges that include warm-up.
- **Orange shading** tracks the furnace or heat call independently. The furnace
  can cycle during the purple interval.

For example, Sleep can remain at 65°F while an alarm calls for 68°F by 6 AM.
The purple line shows 68°F during warm-up. When Comfort takes over at 6 AM,
the amber line moves to 68°F. Existing recorded Comfort Sense history works
without adding any helpers.

## Optional equipment

Expand **Optional equipment** in the visual editor to choose:

- **Actual furnace running sensor:** an on/off sensor or switch reporting physical
  furnace operation. It supplies the orange graph shading and Furnace indicator.
  Without it, each zone's graph uses its configured heating relay and labels the
  shading **Heat call**.
- **Daily furnace runtime:** a sensor reporting today's runtime in hours, for the
  Today indicator and seven-day history. Without this sensor those displays hide.
- **Furnace power:** an optional reading in watts.
- **Additional cooling thermostats:** optional native climate controls on a
  separate Cooling page. Leave empty to hide the page.

Outdoor temperature is discovered from the zone's configuration. Heat demand is
requested heater on-time over the PWM cycle, from 0–100%. Minimum run/off times
and protection can change the actual timing. The physical furnace sensor and zone
relay are different measurements; the card labels the selected source explicitly.

## YAML examples

```yaml
type: custom:comfort-sense-card
layout: full   # full, medium, or compact
```

The three entries in the card picker also work directly:

```yaml
type: custom:comfort-sense-medium-card
```

To show selected zones and optional equipment:

```yaml
type: custom:comfort-sense-card
layout: full
entities:
  - climate.example_thermostat
furnace: binary_sensor.example_furnace_running
runtime: sensor.example_furnace_hours_today
```

The original `custom:comfort-sense-dashboard` type and `tablet`, `wall`, and
`summary` variants remain compatible. Their room lists are discovered from the
integration.

## Resources and upgrades

Storage-managed dashboard resources register automatically with the integration
version in the URL. An old `/local/comfort-sense-dashboard.js` registration is
migrated to the packaged module. Other resources and dashboard layouts are left
alone. Refresh an already-open browser after an integration update.

If you manage dashboard resources in YAML, add this once and reload resources:

```yaml
lovelace:
  resource_mode: yaml
  resources:
    - url: /comfort_sense_static/comfort-sense-card.js
      type: module
```

The dashboard discovery API is read-only and works for normal and read-only HA
users. It respects entity read permissions. The configuration console continues
to require administrator access; service actions retain Home Assistant's normal
permission checks.

Full and Medium show **Auto minimum · 5 min in 30 min** (using the thermostat’s
current settings). Tap it to open the Minimum occupied time Configuration entity.
Occupancy percentages and graphs keep their raw history; below-minimum scores
are muted, and More Info shows occupied minutes, the window and Auto eligibility.
