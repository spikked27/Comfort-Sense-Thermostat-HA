# Using Comfort Sense Thermostat

[← Overview](../README.md) · [Installation](GETTING_STARTED.md)

## Choose which rooms matter

| Temperature source | Behavior |
|---|---|
| **Auto** | Equally averages rooms within the grouping tolerance of the occupancy leader. Zero tolerance follows one winner. Little meaningful occupancy falls back to Average. |
| **Average** | Controls the equal-room mean through Average's own PID. A room with three sensors has the same weight as a room with one. |
| **A room name** | Pins that room. Losing all its valid temperature readings suppresses heating instead of silently choosing another room. |

### Use more than one thermometer in a room

In **Comfort Sense → Rooms**, select the original temperature sensors. **Temperature calculation** appears when you select two or more. Choose either the individual sensors or a helper that combines them. Selecting both counts the same readings twice.

| Calculation | When to use it |
|---|---|
| **Adaptive** | One device changes frequently and another updates in steps. The faster device helps track changes, while the middle reading anchors the estimate. This is the default for new rooms. |
| **Average** | Every valid reading should contribute equally. |
| **Median** | At least three devices report and one sometimes reads too high or low. With two, the result equals Average. Existing multi-sensor rooms keep this setting when upgrading. |

Sensors at different heights can read different temperatures by design. With two sensors, Adaptive uses their equal-weight mean as its reference and follows changes from the quicker device. **Rooms** shows the unfiltered reference and the spread between the warmest and coolest readings. A persistent difference is informational. Comfort Sense leaves both calibrations alone.

The room uses the remaining valid inputs during an outage. Learning pauses for incomplete readings. A room with one valid sensor uses its value directly.

**Learning** compares raw and adaptive prediction error on paired data when both fits can be scored. A lower number means the model predicted the rate of temperature change more accurately. It does not measure thermometer accuracy or guarantee smaller setpoint errors.

To switch from a Home Assistant Min/Max mean or median with two sensors, replace the helper in that room with both original sensors in a single save. Keep the helper available during the change. Comfort Sense checks for matching history automatically and leaves the helper intact. Without suitable Recorder history it learns from new readings.

All rooms on a shared relay still receive heat together. If an automatic room is cold and still learning, it can temporarily use part of the validated Average outdoor compensation. A sustained drop may start a requested pulse earlier. **Heat demand** shows temporary support and early starts in its attributes.

## Temperature and presets

The main dial starts a temporary **Manual hold** (one hour by default), leaving saved preset temperatures unchanged. The selected preset resumes when the hold ends. The target stays the same as Auto changes rooms or you select a room or Average. The **Active room** sensor shows the actual room being followed, even when the selector says Auto. Temperature fields follow HA's Celsius/Fahrenheit preference.

Choose reaction on the thermostat **device page → Configuration → Occupancy reaction time** (also available in the options flow):

| Reaction | Occupancy window | Typical sustained room-change buffer |
|---|---|---|
| Fast | 10 minutes | About 5 minutes |
| Medium (default) | 30 minutes | About 15 minutes |
| Slow | 60 minutes | About 30 minutes |

**Minimum occupied time** is entered in minutes, under **Rooms → Room behavior** or the thermostat device’s **Configuration** section. The default is 5 minutes within the selected history window. At Medium, 15% means 4½ minutes in the last 30 minutes; five minutes corresponds to 16.7%. Several short detections can add up to the minimum. Auto follows or groups only rooms that individually qualify, and uses Average when none qualify. This does not change household Away detection or disable room temperature protection.

These are moving averages, not fixed timers. Intermittent motion changes the crossover time. Room occupancy sensors expose the percentage of each window occupied. Recent history is restored from Recorder, with saved recent observations as a fallback; downtime is not counted as occupied.

| Preset | What happens |
|---|---|
| **Comfort** | The thermostat setpoint and your selected source. |
| **Away** | The Away target and dedicated Average PID. Automatic Away follows confirmed absence after its delay. |
| **Sleep** | The Sleep target, optionally pinned to a sleeping room selected in system options. |
| **Boost** | The Boost target and Average PID for a bounded time, then a return to Comfort. |

Unknown home presence does not mean Away. Confirmed automatic Away takes priority
over Boost and morning schedules. Changing presets does not turn an Off thermostat
on; select Heat when required.

## Guest mode

For overnight visitors, use **Guest mode** on a thermostat with at least two rooms.

1. Open **Comfort Sense → Settings → Presets → Holds & Sleep room** and choose your usual Sleep room.
2. Open **Guest mode**, choose a different room, turn on the switch and save.
3. After the visit, turn off **Guest mode** on the thermostat device. The room choice stays saved for next time.

The switch stays on across restarts and future nights. The **Sleep** preset determines
when the two rooms share control. No extra timer or motion threshold is needed.
For example, if the two bedrooms read 64°F and 66°F, the group PID controller
uses 65°F against the existing Sleep target. A dial hold still controls the target.
Active schedules and morning preheating keep their configured room choices.

**Active room** shows both names. If one bedroom loses its temperature reading,
the other controls heating by itself until both readings return. If both are missing,
Comfort Sense suspends the call for heat. Room protection and relay timing still apply.
The thermostat's `guest_mode` attribute shows the saved switch setting, while
`guest_mode_active` indicates that the guest room is currently included during Sleep.

## Weekly schedules and morning comfort

Create a native **Schedule helper** in HA and draw weekly blocks in its time-grid
editor. Connect it through **Comfort Sense → Configure → Scheduling**, choosing a
room, Auto or Average, a scheduled target, and whether to warm up before the block.
Room and equipment configuration contain no scheduling fields.

Comfort Sense estimates how early to warm that room. A validated model uses heating
response, outdoor heat loss and delivery delay. Before learning is ready, it uses
your fallback warm-up rate. **Maximum morning preheat** bounds the lead time.

After a restart, **Schedules** shows which temperature readings are still
missing. [Ready by waits for those readings](SCHEDULING.md#when-sensors-reconnect)
before starting early. Normal heating and room protection continue with a
valid control source and the current target.

Automatic PID tuning can make bounded hourly adjustments during the first day,
starting after six hours and three heating cycles if independent later observations
confirm the response. The room and Average learning statuses show this early stage.
Full outdoor-loss and arrival prediction models still need at least 48 hours plus
validation. Shadow mode evaluates proposed control but pauses thermal identification
without zone heat feedback. Manual PID values remain unchanged.

Morning rooms have priority while their plans are active. Sleep permits morning
warm-up; Away suppresses it. Manual Boost temporarily overrides the plan. Several
morning rooms use the largest scheduled demand, within relay and temperature limits.

The room's `schedule` diagnostic reports `lead_seconds`, `deadline`, `reachable` and
whether the estimate is `learned` or `fallback`. False reachability means the model
or allowed lead cannot support the requested arrival. True is still an estimate,
not a guarantee of hitting the target under every weather condition.

## Manual or automatic tuning

Automatic tuning needs no manual gain edits. During establishment it can increase
gains by up to 50% per new hour of validated observations; model-driven decreases
are capped at 25%. As confirmed heating cycles hold the selected target closely,
the adjustment bound tapers toward 5%. Idle calendar time, Shadow, outages and
unselected rooms do not count as successful tracking.

**Why can Ki decrease while a room is cold?** Ki sets how quickly the integral
changes. A validated model of a slow heater may recommend a lower Ki while
positive temperature error continues to add heat demand. Automatic gain
changes use a separate temporary adjustment to keep output smooth. In
**Download diagnostics**, compare `integral` and `gain_transfer` under
`control.terms`. Multiply each by 100 to get its contribution in percentage
points of heat demand.

After the full outdoor-loss model is validated, a separate delay-aware loop can
refine the P/I response together if a stable target has persistent undershoot or
overshoot. It waits for the measured heating delay, evaluates a bounded trial
over a separate response window, and restores the previous tune if measured
tracking worsens. Model updates for that controller wait until the trial
finishes. An incomplete heating cycle restores the previous gains. Successful
tracking reduces subsequent changes. Sustained error can reopen larger
corrections. Failed trials reduce the trial step size.
This preserves the model-derived integral time instead of simply increasing I
until delayed cycling becomes worse. Manual tuning is never adjusted.

The diagnostic shows **Establishing control**, **Refining control** or **Fine
tuning**, plus adjustment size, successful tracking hours and trial results.
Early tuning still means a local heating-response estimate; learning the full
outdoor model has separate quality gates. Room and Average controllers retain
their own learned adjustments; an occupancy group evaluates its own combined
control and does not stack all of its members' response multipliers.

Choose independently in each room's settings. Average's gains and mode are in
**Configure → Advanced → Average PID tuning**.

| Mode | Behavior |
|---|---|
| **Manual** | Your Kp/Ki/Kd values control that room or Average. Learning can improve morning planning, but does not replace your gains. |
| **Automatic validated tuning** | Uses the manual fallback until a model passes quality checks, then applies conservative learned PI gains. Automatic Kd is zero. |

Learning observes ordinary heating without deliberately forcing relay oscillations.
Poor fits are rejected. Diagnostics show mode, current and recommended gains,
model quality, and whether tuning is applied.

Average uses its learned tune only with complete valid-room membership. Missing
rooms temporarily use its manual fallback. A membership change clears derivative
history so a changed average is not mistaken for sudden cooling or warming.

Manual gains use normalized heating demand and Celsius. Read [gain units](CONTROL.md)
before copying another integration's values or making large adjustments.

## Read the status

| Status | Meaning |
|---|---|
| **Off** | Climate mode is Off. |
| **Room control** | Normal room or Average control. |
| **Away average** | Away uses its target and dedicated Average PID. |
| **Schedule preheat / Scheduled comfort** | A connected weekly schedule is warming up or holding a scheduled target. |
| **No valid temperatures** | All configured readings are missing or invalid. |
| **Selected room has no valid temperature** | The pinned room lost its input. |
| **Safety temperature limit** | A valid room sensor reached the configured maximum. |
| **Heater unavailable / Heater command failed** | Inspect relay connectivity and HA logs. |

**Heat demand is 0–100% requested furnace on-time**, not measured furnace power. At a 20-minute PWM cycle, 25% requests about 5 minutes On and 15 minutes Off; 50% requests about 10 minutes On. Minimum On/Off times and safety checks can alter the timing. Small requests accumulate over several cycles into a minimum-length pulse. The entity exposes `cycle_minutes` and `nominal_on_minutes`, plus proposed/observed relay state. Nominal time is not a countdown or a guaranteed pulse length.
Shadow proposals can differ from the relay controlled by the old thermostat and
do not prove how the house will respond after switching controllers.

## Common questions

**Will it eliminate overshoot?** PID guards and coast prediction limit avoidable
overshoot. Sun, stored heat, weather and imperfect models can still warm a room
after the relay switches off.

**Can two rooms reach different targets independently?** Shared heating warms them
together. Ordinary control uses one setpoint; schedules can temporarily prioritize a room. Independent zones need their own hardware.

**Does it need internet?** Control and learning are local. HACS uses GitHub for
installation and updates.

**Why did a restart stop heating?** Versions through 0.5.2 deliberately started Off. Version 0.5.3 saves Heat/Off immediately and restores it after restart or reload. Older versions did not save this choice, so select Heat once after the first upgrade. New installs, invalid saved modes, and changes to the heating relay or Shadow mode start Off. No old output pulse is restored: the controller confirms the relay is Off and waits its full minimum-off time before heating. Missing inputs and room protections still prevent output.

**Where is learning data?** A bounded buffer is kept in HA `.storage`. It can reveal
household heating patterns; do not attach it to a public issue.

[Native weekly scheduling, block overrides and priority →](SCHEDULING.md)

## Occupancy groups and room protection

On the device page, open **Configuration** to change grouping tolerance, reaction time, the overall Room protection buffer, tuning choices, optional manual gains and preset temperatures. Changes persist immediately without restarting the controller. [Behavior and buffer examples](ROOM_PROTECTION.md).

Automatic PID tuning is the default. Manual gain entities are hidden by default; the Advanced/room Manual forms remain available. See [phone-alarm morning comfort](SCHEDULING.md#phone-alarm-morning-comfort) for ready-by heating.

Preset temperatures are grouped under **Temperature Preset Away**, **Temperature Preset Boost**, **Temperature Preset Comfort** and **Temperature Preset Sleep** on the device Configuration page. Comfort edits the saved normal thermostat target; it stays synchronized with the dial. Editing Comfort during Away, Sleep, Boost or a schedule does not interrupt that active mode or plan. Existing preset entity IDs stay unchanged on upgrade.

## Furnace timing protections

Open **Settings → Devices & services → Comfort Sense → Configure → Advanced → Relay timing and safety**. **Minimum relay on time** and **Minimum relay off time** default to **300 seconds (5 minutes)**; **Slow PWM period** defaults to **1200 seconds (20 minutes)**. Small heat requests accumulate into minimum-length pulses. Off, warm-room protection and absolute safety limits can terminate a run early.

The separate **Room protection buffer** is on the thermostat **device page → Configuration**; it sets the warm/cold temperature boundaries for all rooms. Timing settings remain in Advanced to keep the ordinary Configuration list short.

## Understanding PID demand

Each thermostat has an enabled **PID tuning status** sensor under the device's
**Diagnostic** section. Its status follows Auto, a pinned room, an occupancy
group, or Average. Other rooms and Average remain listed in its `controllers`
attributes. Manual tuning is reported explicitly.

- **Learning:** collecting observations or waiting for a candidate to pass validation.
- **Early tuning:** validated local heat-response tuning is applied, while the full
  outdoor-loss model is still collecting (on releases supporting early tuning).
- **Validated:** every selected automatic controller is using an accepted full model.
  A rejected newer candidate does not discard the working model.
- **Establishing / Refining / Fine tuning:** an accepted full model is in use and
  automatic control refinement is active. These replace the generic Validated
  label when adaptive tracking evidence is available; none means learning stops.
- **Mixed automatic/manual:** selected rooms use different tuning modes.
- **Paused:** Shadow, Off, a missing outdoor reading, or unavailable/failed relay
  feedback prevents trustworthy learning. Accepted model details remain visible.

`data_readiness_percent` is the lowest selected automatic controller's coverage
of the full identifier's **48-hour span, 400 samples and 12 heat transitions**.
It measures collection prerequisites, not PID accuracy or time remaining. At
100%, noisy data or insufficient heat/outdoor variation can still fail validation.
`observed_hours` excludes gaps and segment changes; `observation_span_hours`
includes elapsed gaps, matching the identifier's collection gate.

Each controller shows its accepted model's held-out `prediction_rate_rmse` in
**°F/h or °C/h** and `validation_improvement_percent` relative to a constant-rate
baseline. This error describes predicted heating/cooling *rates*, not degrees
away from the thermostat target or a percentage guarantee of accurate control.
The main attributes include outdoor temperature, compensation status, learned
Ke (`outdoor_coefficient`, duty fraction per °C), and compensation demand.
Controller attributes show the observed outdoor and indoor–outdoor temperature
ranges. Early tuning cannot claim a learned outdoor coefficient.

Raising the target now keeps the same room/controller's maintenance compensation. A larger setback clears positive accumulated bias. Brief restarts can restore bounded compensation only if fresh readings and the selected room/group, target, equipment and gains still match; Off and safety/protection resets win. See [control details](CONTROL.md#setpoint-memory-and-short-restarts).

Use **Download diagnostics** on the integration menu for P/I/D/outdoor contribution details. **Heat demand** attributes show the current limiting condition and restart-memory result without adding more everyday controls.
