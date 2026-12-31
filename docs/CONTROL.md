# Control design

## Occupancy and measurement

Each room has a time-weighted moving occupancy average over 10, 30 or 60 minutes
(Fast, Medium or Slow). Any selected binary sensor On counts as occupied; unavailable
occupancy is treated as no positive evidence and is flagged in diagnostics. The
leading score defines a group using symmetric relative difference (default 30%). All members have equal weight. Existing members have a 2% exit allowance. Zero tolerance follows one winner; ties retain the current room. A fully occupied old room and newly occupied room cross after half a window;
intermittent sensor events naturally change that time. Startup restores recent
Recorder or saved occupancy history, and builds from new observations when neither
is available.
Each room must meet **Minimum occupied time** before Auto can follow or group it.
The default is **5 minutes of accumulated sensor-on time** in the selected history
window. For Medium, that is 16.7%; 15% represents 4.5 minutes and does not qualify.
Short detections add together, including any off-delay in the source sensor.
If no valid room qualifies, Auto falls back to Average. A zero-minute minimum
allows any positive occupancy history to qualify. Explicit room choices and
Average bypass this filter; all room temperature guards remain active.
The minimum stays in minutes when reaction time changes, and cannot exceed the
history window. Confirmed home absence selects
Away independently. Every ordinary source uses the single thermostat comfort setpoint.

A room can use an arithmetic mean, median or adaptive estimate. Adaptive starts
at the median, which is the midpoint of two readings. After four changes per
candidate in a day, a sensor with a typical interval at least 1.5 times faster
than the next can supply a trend. With three or more devices a trend candidate
must be within 1°C of the median. Each change averages the new median with the
previous estimate plus half the trend sensor's change. The estimate stays within
0.6°C of the median and can briefly fall outside the current sensor range.
Unchanged inputs shed any residual offset between minutes 40 and 60.
Input loss or recovery resets the estimate. Room guards see the unfiltered
measurement and the absolute high limit still checks every valid reading.

The optional transition from a two-input Min/Max mean or median checks the
entity registry, members and controller signatures. Recorder replay uses only
readings available at or before each saved observation. At least 97% of the
observations in up to eight days must reproduce the helper within 0.02°C.
The two fits are scored independently on paired samples under the same validation
rules. Only the adaptive candidate can be applied in Adaptive mode.

Unknown, unavailable, nonfinite, implausible, missing-unit, and stale
readings are excluded. The default freshness allowance is three hours; choose a
limit consistent with sensor report intervals. `last_reported` includes unchanged
readings on supported HA versions. A template that keeps republishing stale upstream
data cannot be diagnosed automatically; prefer physical sensor entities.

Room controllers use their own measurements. The algorithm never differentiates a
temperature that abruptly switches from one room to another. This removes source
changes as false temperature slopes. A single room uses its room PID. An occupancy group uses a dedicated PID on the mean measurement, with conservative P/I/D from member controllers and reset history after a membership change. Manual room selection gives that room full priority.

## Falling room temperature

For one automatic room below target without a current full model, a validated,
applied Average model can supply 75% of its outdoor baseline, capped at 25 duty
percentage points. Support tapers to zero across the last 0.2°C below target.
Both raw and control temperatures must be low. A rising trend, meaningful solar
or other heat input, missing room readings, active preheat or protection blocks
this support.

With at least ten minutes of trend history, a net drop of at least 0.05°C,
no meaningful rebound and a projected deficit of 0.2°C, an automatic room
can spend positive relay credit before it has accumulated a full minimum run.
Cooling alone cannot start a zero-demand relay. The controller waits for the
minimum off time and the estimated delivery delay (bounded to 10–60 minutes).
The minimum run still applies and any extra runtime is debited from later pulses.

## Dedicated Average controller

Average is an equal-room mean, rather than a mean over all physical sensors. A room
with three sensors has the same house-average weight as a room with one sensor.
The average follows the thermostat setpoint, or the active preset/schedule target. Average has independent Kp/Ki/Kd and Manual/Automatic
tuning. Its controller produces the output directly, rather than averaging room PID
outputs. Automatic no-occupancy fallback also uses this controller.

The average's derivative and integral reset whenever valid-room membership changes.
Its learned model and gains are used only with complete configured membership;
otherwise it temporarily uses its manual fallback gains. Learning samples are only
collected when all configured rooms are valid. Unavailable-room events must be
reviewed before trusting learning or comfort predictions.

## PID and relay

Each active controller uses proportional error, a bounded integral with conditional
anti-windup, and a low-pass-filtered derivative on measurement. Inactive controllers
clear integral. Stored excess integral is removed after a substantial target setback.
An accepted automatic model can supply bounded outdoor-loss feedforward. Manual
mode never silently replaces selected gains.

Positive measured temperature slope is projected through the learned delivery delay,
or a ten-minute fallback. A projected overshoot of 0.3°C removes demand and positive
integral. This is an overshoot limiter, not a guarantee: unmodelled solar gains and
heat already stored in the system can still warm the room after the relay turns off.

Slow PWM defaults to twenty minutes with five-minute minimum on/off times. Tiny duty
requests accumulate across windows instead of disappearing below a minimum pulse
width. Actual relay state establishes dwell timing. Manual Off and invalid-input or
high-temperature shutdown override minimum-on duration. Active mode reasserts the
desired relay state every thirty seconds for retry/watchdog-compatible keepalive.
Unavailable relay feedback suppresses heat and retries Off; a failed command is
reported, not treated as confirmed actuation.

An independent equipment watchdog and original furnace limits remain important:
software cannot switch off an unreachable relay. This controls a simple heating
switch, not a compressor, modulating boiler bus, multi-stage furnace, or cooling loop.

## Passive slow-system identification

Thirty-second observations are retained for at most fourteen days. Temperature
slopes use overlapping fifteen-minute intervals on a five-minute grid to reduce
quantization noise on slow systems; relay observations are integrated
over the delayed interval. A small least-squares model estimates:

```
dT/dt = h * observed_heat(t - delay) - c * (T - outdoor) + b
```

Here `h` is °C/hour at full duty, `c` is 1/hour, and `b` is background °C/hour.
The relay is a proxy for delivered heat, so delays, burner cycling, sensor precision,
sun, windows and household gains can confound identification. An unreliable fit is
rejected rather than forcing a gain recommendation.

Delay candidates range from zero to three hours in five-minute steps. The first 75%
of observations fit/select the delay. The final 25% is an untouched chronological
holdout. All delays use the same initial coverage. At least 48 hours, 400 valid
observations, twelve heater transitions, and both heating states in the holdout are
required. Singular fits, implausible coefficients, discontinuous data, and extreme
slopes are rejected. No slope window crosses the train/holdout boundary, and
outages start new segments that cannot be bridged even if brief. Held-out slope
RMSE must be at most 0.6°C/hour and improve at
least 25% over a constant training-slope baseline. These gates are engineering
filters; they are not a calibrated statistical confidence interval.

First-day tuning uses a separate local response estimate: heating strength,
delivery delay and a baseline cooling rate near the observed conditions. It needs
at least six hours, 400 observations and six on/off transitions. Delay selection
uses training data only; a later chronological holdout must contain varied heat
input, improve slope prediction by 35%, and have RMSE at most 0.35°C/hour. The
heating-strength uncertainty filter accounts for overlapping slope windows. This
is an engineering filter, not a calibrated confidence interval. Early estimates
cannot enable outdoor compensation or learned arrival predictions.

Early fits run hourly, changing each automatic room/Average Kp and Ki by at most
25% per new hour of evidence. Automatic gain changes smooth the transfer. Manual
gains stay unchanged. Estimates and adopted gains survive a matching restart;
early gains expire after 24 hours without a confirmed update. Full models take
over after passing the existing 48-hour gates.

Validated first-order-plus-delay models yield PI recommendations based
on [Skogestad's SIMC method](https://skoge.folk.ntnu.no/publications/2003/tuningPID/README.html).
The response time is at least 30 minutes or twice the effective delivery delay,
including PWM-equivalent delay. It no longer scales with one-quarter of the
building's potentially multi-day thermal time constant. Gains are
bounded; automatic Kd is zero because this model does not identify a second thermal
lag well enough to justify an aggressive derivative term. Identification runs
hourly during initial tuning and every six hours for maintenance, off HA's
event loop.

### Changes to an active controller

When Kp changes, the old proportional output minus the new proportional
output is carried as a separate `gain_transfer` term, bounded to ±0.5 duty.
The integral keeps its previous value and continues integrating eligible error
at the new Ki. This allows a lower Ki recommendation for slow heat even when
the room is cold. The transfer holds for the effective delivery delay and
then decays exponentially with a time constant of response time plus delay.
Further changes in the same direction do not renew the hold. For a feedback
trial, persistent error has already been observed through a full window.
The transfer decays immediately with a time constant of half the effective
delay so the trial takes effect during the wait before scoring. A change of
target or an inactive controller clears the transfer. A matching short
restart ages it independently of the integral.

During a feedback trial the active model and gains stay together. The room,
Average or group continues to collect observations. Other controllers can
refit independently. The trial waits for delivery and evaluates at least one
hour, four delivery delays and three PWM windows, using the longest of these.
With no confirmed heating or no idle period it restores the last accepted
tuning. A worsened score also reduces the next trial size. Interrupted trials
are never saved as successful adjustments.

Identification only uses observations recorded during active Heat control with
available inputs and no command failure. Shadow/Off observations are excluded.
Legacy samples without control provenance remain stored but do not train either
model. Existing accepted full models are preserved. Relay feedback still cannot
prove burner operation or exclude heat from another zone; repair actuator faults
and verify sensor placement before trusting thermal identification.

PWM allocations update on each control tick. Rising demand can extend a running
call; falling demand can shorten it once minimum runtime is satisfied. Charge
observed on time against the latest requested allocation, carry timing debt, and
retain minimum off time before restarting. At 100% demand, window boundaries do
not insert an off transition. Temperature protections and explicit Off retain
priority. PID remains active throughout; there is no recovery bypass.

Models are invalidated after fourteen days without refresh or when sensor/actuator
configuration changes. Each room and Average can opt into automatic adoption
independently. Saved manual fallback settings remain the user's chosen values.

## Morning warm-up

A validated room model estimates full-power reach time from a cold start, including
cooling during delivery delay. A 15% allowance advances the start. Until a model is
available, a configurable 0.5°C/hour default and thirty-minute allowance estimate
lead time. Maximum preheat is four hours by default. This bounded fallback is a
planning estimate, not a causal tune derived from historical temperature rises.

Weekly time blocks live in native HA Schedule helpers. Equipment, room and
scheduling settings are separate. Bindings choose a target, source and priority;
optional block data can override target/source. The read-only schedule.get_schedule
action supplies future blocks so preheating can begin before a helper turns On.

The schedule evaluates weekly blocks in the HA timezone, so preheating
can start before midnight and connected overnight blocks can span a date boundary. Spring DST
nonexistent wall times roll forward by the timezone round trip; repeated autumn
times use the first occurrence. The active room controllers use the largest scheduled
demand when several morning targets compete for a shared relay. All safety and
cycling limits still apply. Each plan reports its deadline, lead time, learned versus
fallback basis, and reachability.

## References

The existing [Smart Thermostat integration](https://github.com/ScratMan/HASmartThermostat)
provides the baseline functionality this project replaces. Comfort Sense Thermostat's implementation
is original; upstream code was inspected to understand units and restored gains.
HA integration/entity boundaries follow the official [config-flow documentation](https://developers.home-assistant.io/docs/core/integration/config_flow/)
and [climate entity contract](https://developers.home-assistant.io/docs/core/entity/climate/).

## Room comfort bounds

Per-room Warm/Cold buffers bound temperatures relative to the active thermostat target. Warm latches force heat off; cold latches activate independent protective PIDs near the lower boundary. Warm protection takes priority over cold demand. Boundaries use all valid configured room readings. These protections also apply to schedules and presets, and respect Off/Shadow. Device Configuration entities update and persist values without unloading the runtime; ordinary options changes still reload. [Details](ROOM_PROTECTION.md).

## Setpoint memory and short restarts

Raising the same controller's target retains its accumulated maintenance bias, so
the proportional term can respond immediately. A target decrease greater than
0.2°C clears positive bias when the room is already at or above the new target.
A reduced target that is still above the room keeps its maintenance bias.
Smaller adjustments also preserve it. Inactive controllers,
manual Off, unavailable inputs and protection shutdowns clear integral; changes
to room-group or Average membership reset the appropriate controller history.

Only the active controller can save a restart bias, capped to ±0.5 of full duty.
It is restored only within 15 minutes with the same controller, selected room IDs,
source selection, preset, equipment, sensor configuration and PID gains. Target
change must be at most 0.2°C, room temperature change at most 1°C and outdoor
change at most 3°C. Contributing sensors must have valid reports no older than
15 minutes. A configured outdoor sensor must also be fresh; manual setups without
an outdoor sensor can restore when both stored/current outdoor values are absent.
Simultaneous independent-room schedules do not share a single saved bias.

The current source is recalculated from fresh occupancy. If Auto now chooses a
different room/group or falls back to Average, the previous bias is discarded.
Manual Off stores no bias. Corrupt, future-dated, stale, changed-context and
over-limit snapshots are rejected. Old versions without a bias snapshot start
with zero integral while retaining their existing learning and HVAC intent.

No derivative samples, relay pulse, pulse credit or dwell timer is restored.
The startup controller still confirms observed Off and waits its full minimum-off
interval. A preserved bias cannot bypass these checks or room/safety protection.

## Diagnostics

Use the integration's **Download diagnostics** action for a current snapshot of
proportional, integral, derivative, temporary gain transfer and outdoor feedforward terms, requested duty,
relay observations and limiting conditions. Values use duty fractions (1.0 means
100%); temperatures are °C. Terms describe the PID calculation before coast,
deadline and room-protection arbitration. `stored_integral` reports the current
accumulator after any later coast reset. No sensor/relay IDs, room names, phone
alarms, historical samples or credentials are included in this report.

The existing Heat demand sensor exposes only concise `limiting_condition` and
`restart_memory` attributes. It does not record all varying PID terms in HA's
state history or add more Configuration entities. Normal PWM off intervals are
distinguished from minimum-off waiting and temperature/protection cutoffs.

## Startup entity availability grace

Startup entities may be unknown, unavailable or not yet freshly reported. Saved
PID compensation waits for relevant cached room sensors, the configured outdoor
sensor, valid relay feedback and Auto occupancy inputs before comparing context.
HA states marked `restored` do not count as confirmed relay or temperature reports.
Ordinary heating still uses its normal valid-input and room protection rules;
optional bias recovery can wait independently while usable basic control resumes.

The original snapshot timestamp is preserved even if HA restarts again while
waiting. Total snapshot age, including HA downtime and input recovery, must still
be at most 15 minutes. Expired or invalid snapshots are discarded without restoring
the bias. Off, warm/absolute temperature protection, and explicit source/preset
changes discard pending memory immediately. Once all inputs are ready, the usual
context/gain/target/temperature checks still apply; a different freshly selected
Auto group is not forced back to the old group.

No grace setting is required. Waiting never replays a pulse or bypasses relay
availability, off confirmation or minimum-off time. Heat/Off intent and learned
models remain independent of the optional PID bias recovery.

## Temporary manual temperature holds

Changing the thermostat dial selects Manual for one hour by default; it does not
edit Comfort, Away, Sleep or Boost temperatures. Manual hold duration is adjustable
from 1 to 1,440 minutes under device Configuration or Settings → Presets → Holds & Sleep room.
The hold follows the existing room-source policy while temporarily pausing native
schedule and alarm targets. Its original deadline survives a restart. At expiry,
the current preset and schedule are evaluated again; missed schedule blocks are
not replayed. Selecting a preset or Off cancels the hold. Explicit external
Scheduler preset actions also supersede a hold.

A target/source change replans the PWM budget immediately. If a new request is at
least 0.3°C below target and the final protected PID demand is positive, it can
borrow one minimum run; that debt reduces later allocations. Ordinary small
demands still accumulate. Every start respects confirmed minimum off time, and
every normal stop respects minimum on time. Absolute/room protection and explicit
Off retain priority. Startup reserves a pulse after the remaining off delay.
