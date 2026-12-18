# Behavior Rules

This document describes trial start, scoring, and reward logic in `pyBEHAVIOR_v9.py`.

## Trial timing by task

All times are in seconds relative to acquisition start. The trigger requests the stimulus. The effective start, `trial_start_s`, is the later of the trigger and the first logged sound onset. Silent, light-only, and synchronous playback without an onset timestamp use the trigger. Passive waits for its first audio start event. `T` is the logged `trigger_time_s`, `W` is `ResponseWindow_s`, and `R` is `RewardDelay_s`. A trial can stay active after its response window closes to deliver a scheduled reward.

| Task | Trial start (`T`) | Response window | Normal trial end |
| --- | --- | --- | --- |
| Classic Go/No-Go · IRFork | Rising fork crossing after the ITI and any timeout, with at least 1 s continuously below threshold immediately before the crossing. | Opens at the later of `T` and logged `sound_onset_s`, or at `T` when no onset was logged. Closes `W` later. Only fork occupancy inside the window counts. | Window close, extended through a scheduled delayed GO reward when it ends later. |
| Classic Go/No-Go · Lick | First eligible sample after the ITI and any timeout. A rising lick on that sample can count. | Effective start through effective start + `W`. Count upward lick crossings. | Window close, extended through a scheduled delayed GO reward when it ends later. |
| Lever | Rising press crossing after the ITI and a below-threshold reset. The trial is accepted after `LeverStartDebounce_s`, with the original crossing recorded as `T`. | Uses press duration and release timing. See [Lever timing](#lever-timing). | Confirmed release or the GO sound cutoff when applicable. |
| DMTS · IRFork | Rising fork crossing after the ITI, any timeout, and a below-threshold reset. Optional **NoLick period** also gates trial start. | Opens after the scheduled test epoch. Auditory test onset and LED completion waits can move the window. See [DMTS timing](#dmts-timing). | Scheduled reward period end, or an earlier fork abort. |
| DMTS · Lick | First eligible sample after the ITI and any timeout. With **NoLick period** enabled, both inputs must be quiet for an additional second. | Same timeline as IRFork. Only upward lick crossings during the window count. | Scheduled reward period end. A Match HIT can trigger reward during the window while the timeline continues. |
| tAC | First eligible sample after the ITI and any timeout. The trial trigger requests the cue. | Effective start through effective start + `W`. The first side to reach `TACMinlickcount` locks the choice. Left wins a same-sample tie. | Window close, extended through a scheduled delayed correct-choice reward when it ends later. |
| tAC pretraining | The row is created when an opposite-side lick completes the pair. The most recent first-side crossing is recorded as `T`. | Event-based pairing with no fixed scoring window. Repeating the first side updates its timestamp. | The opposite-side crossing. The next pair can start immediately. |
| Passive | First eligible sample after the ITI. The first sound is queued after `Sounddelay_s` when the audio worker is available. | Licks are monitored and plotted without a scoring window. An enabled reward is scheduled from the first logged sound onset plus `R`. | The later of the last clip's logged onset plus waveform duration and the reserved reward end. A measured reward pulse end can extend it. |

### Lever timing

The hold duration is measured from the effective start to the initial downward crossing. The press crossing is still the trigger and starts debounce. The release must remain below threshold for `LeverReleaseDebounce_s` and the normal release-based trial end is the sample that confirms it. Simple hold can score and reward at effective start + `LeverHoldTime_s` while the trial stays active. Release + bonus accepts a release from `LeverHoldTime_s - LeverReleaseWindow_s` onward. Window-only release accepts the inclusive interval from `LeverHoldTime_s` through `LeverHoldTime_s + LeverReleaseWindow_s`.

With sound playback enabled, the GO cutoff is the final clip's logged playback onset (or the request time if onset is unavailable) plus its waveform duration. A release already in progress at cutoff can finish debouncing. An unavailable GO clip can close the trial early. Test/Probe trials use their own sequence and end on confirmed release.

### DMTS timing

Let `D = SoundDuration_s` and `G = Delay_s`. The test is initially scheduled at `sample onset + D + G`. For audio, the sample anchor is `sound_onset_s`, with `T` as the fallback. The response opens at `test_sound_onset_s + D`, with the scheduled test time as the fallback. The window closes `W` later. The program uses configured `D` for the epoch duration, even when the loaded waveform has a different length.

For light trials, the initial schedule uses `T` as the sample anchor. Waiting for the sample presentation to complete can move the test and all later boundaries. Waiting for test completion can move the response window and all later boundaries. The window duration stays `W`. Blank trials use the scheduled timeline with silent sample and test epochs.

The reward period opens at `response close + R`. The scheduled trial end is that time plus the longer of the left and right reward pulse durations. An unscored IRFork Match can end early after a below-threshold spell reaches `DMTSForkGrace_s`. For NonMatch, the spell must begin before the scheduled test start. The log backdates that early trial end to the downward crossing. In either trigger mode, enabled **NoLick period** requires a quiet second after the ITI and timeout, including before the first trial. IRFork still requires its rising crossing.

### Timing in the saved data

- `trigger_time_s` records the event that initiated the trial. `trial_start_s` and `trial_end_s` are the trial-state boundaries. `sound_onset_s` and DMTS `test_sound_onset_s` are playback-start timestamps reported by software. Use the acquired SoundCopy or stimulus-loopback signal for hardware timing.
- NWB stores the trial boundaries as `/intervals/trials/start_time` and `stop_time`. These boundaries can enclose a shorter response window.
- For timed tasks, the next trial is eligible at `trial_end_s + drawn ITI + any outcome timeout`, subject to the task's trigger and quiet rules. Pending punishment audio can delay the next trial further.
- The table describes normal completion. Stopping acquisition can finalize an active trial at the last available sample, bounded by its scheduled end. Playback or LED errors can also interrupt a trial.

## Shared Concepts

Trials are created by `create_trial()` and stored in `self.trial_rows`. The currently active trial is tracked by:

- `active_trial_index`
- `active_trial_start_s`
- `active_trial_end_s`
- `active_high_start_s`
- `active_crossing_total_s`
- `active_lick_count`
- `active_left_lick_count`
- `active_right_lick_count`
- `active_choice_side`
- `active_reward_decided`
- `active_reward_sent`
- `active_trial_base_iti_s`
- `active_trial_extra_timeout_s`

Task state is reset by `clear_active_trial()`.

`check_trigger()` is the central dispatcher for non-lever tasks. Lever has a dedicated `check_lever_trigger_sample()` path.

## Trial Outcome Fields

Each `TrialLog.csv` row has:

- `HIT`
- `MISS`
- `CR`
- `FA`
- `ResultType`

Use these fields for behavioral outcome. Reward delivery is related but not identical, especially with `Pavlov`.

## Classic Go/No-Go

Set **Blank weight (silent)** in **Closed Loop Sequence** to add sound ID `0` alongside GO and NoGo. It is a relative weight. For example, GO/NoGo weights of `0.5 0.5` and a blank weight of `0.25` give an expected mix of 40% GO, 40% NoGo, and 20% blank. Use **ReGenerate Sequence** to apply edits during a session. The protocol key is `BlankWeight`, with a default of `0` for older protocols.

Blanks follow the usual trigger, response-window, and ITI timing. They log licks or fork occupancy and finish with `ResultType=BLANK`. They do not trigger reward or a false-alarm timeout, and are excluded from HIT and CR rates. The blank weight applies to locally generated sound sequences. Braincodec supplies its own trial types.

Task identifier:

```text
TaskType=ClassicGoNoGo
```

### Trial Start

Classic trial creation uses `start_classic_trial()`.

For `TriggerTypeDropDown=IRFork`:

- A rising crossing starts a trial once the ITI and any timeout have elapsed and the signal has stayed continuously below threshold for at least 1 second immediately before the crossing.
- Every high sample resets the quiet timer, including crossings during ITI or timeout. Low time during ITI counts. At session start, the quiet period begins at the first observed low sample.

For `TriggerTypeDropDown=Lick`:

- Trial starts when the ITI has elapsed.
- Lick threshold crossings are counted during the active response window.
- A lick that starts during ITI is not meant to be the required trial-start event.

In v9 Classic Go/No-Go with IRFork, the recorded sound playback onset opens the response window. If playback is disabled or no onset is recorded, the window opens at the trial trigger. Lick mode also opens at the effective start, using the same onset rule. The window lasts `ResponseWindow_s`.

### IRFork Scoring

Functions:

- `evaluate_active_trial(sample_time_s)`
- `finish_active_trial(trial_end_s)`
- `add_active_high_interval(crossing_end_s)`
- `get_active_crossing_total(sample_time_s)`
- `get_hit_threshold_s()`

Only fork occupancy inside the response window counts. A hold that starts before sound onset contributes from onset onward if the fork is still occupied. For GO trials, HIT requires total time at or above the voltage threshold to reach:

```text
ResponseWindow_s * HITThreshold_percent / 100
```

The runtime interprets settings from 0 through 1 as seconds and settings above 1 as percentages, capped at 100%. For no-go trials, reaching the same duration criterion is FA; otherwise CR.

### Lick Scoring

Functions:

- `add_active_lick()`
- `evaluate_active_lick_trial(row)`
- `finish_active_lick_trial(row, trial_end_s)`

For GO trials, HIT requires:

```text
active_lick_count >= Minlickcount
```

For no-go trials, reaching `Minlickcount` is FA; otherwise CR.

### Regular and Test/Probe trials

**GO Sound IDs** and **NoGo Sound IDs** in Trial Structure accept a single ID or a list separated by spaces, commas, or semicolons. Each regular trial type plays its own list once per shuffled round. The first GO and NO-GO IDs must differ. Any sound shared between lists follows the rules of the trial type that selected it. Regenerating the sequence or changing SmartTask phases preserves each round unless its pool or seed changes.

The sequence uses GO and NO-GO weights first. **NO-GO Probe Prob.** gives the chance that a selected NO-GO trial becomes a Test/Probe trial. The regular NO-GO share is 1 minus that probability. `ClassicTestProbability` defaults to 0, including for older protocols. With 50% NO-GO and a 20% probe setting, probes make up 10% of all trials in expectation.

Probe trials play each distinct ID in **Probe Trials IDs** (`ClassicProbeSoundIds`) once per shuffled round. The round advances when a probe trial starts and resumes after a SmartTask pause. A new session or a change to the pool or random seed starts a fresh round. Enter positive integer IDs separated by spaces, commas, or semicolons. A blank list uses the NO-GO sound. Probes score as NO-GO in both trigger modes. A qualifying response is FA and a response below criterion is CR. Both outcomes use the ordinary ITI, with no reward or punishment. The trial log marks probes as `2 Test/Probe noGo`, and NWB keeps trial type code 2 with a separate `is_test_probe` flag. SmartTask uses regular trials for its rates and block lengths. During NO-GO emphasis and the protected balanced block, effective NO-GO Reg/Test probabilities are 1/0. The configured split applies again when SmartTask returns to monitoring or is disabled.

### Reward Rules

`maybe_send_go_reward()` sends response-contingent rewards for GO HITs using `RewardGo`.

`maybe_send_pavlov_reward()` can reward GO trials independently of behavior using `Pavlov`.

Current contract:

- `RewardGo` applies after a GO HIT.
- In classic Go/No-Go, `RewardDelay_s` sends that GO HIT reward at `HIT_time + RewardDelay_s`.
- `Pavlov` applies to GO trials regardless of HIT/MISS.
- `Pavlov=1` rewards every GO trial.
- Pavlov water is delivered at the opening of the response window. A later HIT still scores as HIT and earns no extra pulse.
- HIT/MISS scoring remains behavioral even when Pavlov reward is delivered.
- No-go trials are not Pavlov rewarded.

## Lever

Task identifier:

```text
TaskType=Lever
```

Main functions:

- `check_lever_trigger_sample(sample_time_s, value, threshold)`
- `start_active_lever_trial(trigger_time_s, iti_s)`
- `evaluate_active_lever_trial(sample_time_s)`
- `finish_active_lever_trial(trial_end_s, success, hold_end_s=None, no_release=False)`
- `is_lever_release_success(release_time_s)`

### Trial Start

Lever trials require:

1. ITI has elapsed.
2. Lever signal has been observed below `LeverThreshold`.
3. New upward crossing occurs.
4. Signal remains above threshold for `LeverStartDebounce_s`.

The trial trigger time remains the original upward crossing time, not the later debounce-confirmation sample.

### Simple Hold Mode

When:

```text
LeverReqRelBonus=0
LeverReqRelWindow=0
```

Reward logic is triggered once the signal has remained above threshold for `LeverHoldTime_s`.

### Press-Hold-Release Mode

When:

```text
LeverReqRelBonus=1
```

The animal must release after a valid hold. Release is accepted after the signal has stayed below threshold for `LeverReleaseDebounce_s`.

The current success check in `is_lever_release_success()` uses the lower edge of the release window:

```text
hold_s >= LeverHoldTime_s - LeverReleaseWindow_s
```

Reward size then depends on where release happened:

```text
LeverHoldTime_s - LeverReleaseWindow_s <= hold_s <= LeverHoldTime_s + LeverReleaseWindow_s
```

This target window sends the configured **Bonus pulses** count (`LeverBonusPulses`, default 3). The setting can be edited during acquisition and is read when the release is scored. Releases later than the upper edge and by the sequence cutoff still count as HIT and can earn one pulse at `RewardGo`. The default release window is `0.25` s.

### Window-Only Release Mode

With `LeverReqRelWindow=1`, a release is successful only when:

```text
LeverHoldTime_s <= hold_s <= LeverHoldTime_s + LeverReleaseWindow_s
```

For a 1 s target and 0.25 s window, 1–1.25 s inclusive is HIT; earlier and later releases are MISS. A HIT gets one reward opportunity, subject to `RewardGo` and enabled output. Reaching the target while still holding does not score HIT or send reward. The trial ends on confirmed release, even after the upper limit. Scoring uses the initial downward crossing, not the later debounce confirmation. Short dips retain the existing debounce behavior.

The new flag defaults to 0. Both release flags off selects simple hold. GUI controls are mutually exclusive; importing both flags as 1 selects window-only and reports the conflict. Existing bonus timing and reward counts are unchanged.

### Lever Sound Playback

`play_next_lever_sound()` advances through consecutive sound IDs during a hold, with a gap between clips. GO trials use the inclusive range from `StartSeq` to `EndSeq` (defaults 1 through 6). When the final clip ends, a trial still waiting for release closes as a MISS. A release that began by the cutoff can finish debouncing and then be scored normally. A hold-only HIT already scored is preserved.

Test/Probe trials start at their separate Test sound ID. The GO cutoff applies with sound playback enabled. If a GO clip is unavailable, the runtime logs it and ends the trial. On a cutoff MISS with no release in progress, **No release noise** queues the shared [punishment WAV](../parameters/README.md#standalone-punishment-noise) when enabled.

## DMTS

DMTS sequences support three relative weights: `GoWeight` for match (code `1`), `NoGoWeight` for non-match (code `2`), and `BlankWeight` for blank (code `0`). The protocol generator exposes all three by name. The runtime sequence uses values `1 2 0` and weights in match/non-match/blank order. Old protocols default to `BlankWeight=0`.

Blank trials play neither sample nor test sound (`sample_sound_id=0`, `test_sound_id=0`) while retaining the normal sample/delay/test/response/reward-period timing and ITI. Left and right licks are recorded independently during the response window, and never select a choice or trigger reward. With `DMTSBlankLickTimeout=1`, any recorded response-window lick adds `PunishNoGoFA` to the ITI while the outcome stays BLANK. Completed blanks use `TrialType=0 DMTS-blank`, `ResultType=BLANK`, and all HIT/MISS/CR/FA flags are zero. IRFork blanks also retain their full timeline without aborting on fork release. NWB exports retain blank trials with type code `0`, no scored HMCF outcome, and the trial start as their anchor.

With **NoLick period** off (the default), lick-mode DMTS starts on the first eligible sample at session start and starts subsequent trials after the ITI and any timeout. When the option is on, both lick inputs must stay quiet for one second after the ITI and timeout. The first trial also requires a quiet second. A high signal on either input resets the quiet timer. IRFork mode also requires its usual reset and rising crossing. Only upward lick crossings in the post-test response window count toward the response.

Task identifier:

```text
TaskType=DMTS
```

Main functions:

- `start_active_dmts_trial()`
- `update_active_dmts_trial()`
- `finish_active_dmts_response()`
- `finish_active_dmts_reward_period()`
- `finish_active_dmts_miss()`
- `finish_active_dmts_timeline()`
- `choose_dmts_trial_sound_ids()`

### Trial Structure

DMTS timing is:

```text
sample sound
delay
test sound
response window
reward delay
reward period / final scoring
```

For audio trials, the test is scheduled at the recorded sample playback start (`sound_onset_s`) plus `SoundDuration_s` and `Delay_s`. The response window opens one `SoundDuration_s` after the recorded test playback start (`test_sound_onset_s`) and stays open for `ResponseWindow_s`. The reward period starts at response-window end plus `RewardDelay_s`. If an onset timestamp is unavailable, the test schedule falls back to the trial trigger for a missing sample onset, and the response window falls back to the scheduled test time for a missing test onset.

With `DMTSRandomMatchSounds=1`, audio Match trials draw one ID from `DMTSSoundIds` on each trial and repeat it for the test. With the setting off or an empty list, audio Match repeats `SampleSoundId`. Older protocols default to random Match selection. Audio NonMatch trials draw two distinct IDs from the list when `DMTSRandomMatchTrials=1`, and use the fixed sample and test IDs when it is off.

### Response Modes

DMTS can use either:

- IRFork time-above-threshold percentage.
- Independent left/right lick counts: `TACLeftChannel`/`TACRightChannel` default to `ai0`/`ai1`, with separate `TACLeftThreshold`/`TACRightThreshold` voltages. Counts are never combined. On match trials, the first side to reach `Minlickcount` locks the outcome: left HIT, right MISS. If neither side reaches criterion, the trial is also a MISS. Same-sample ties favor left. On non-match trials, left counts below `Minlickcount` throughout the response window give CR; reaching criterion gives FA. Right licks are recorded but do not affect non-match scoring. Upward crossings before the response window do not count, including signals held high into that window.

The response window starts after the test stimulus. For IRFork DMTS, a below-threshold spell lasting `DMTSForkGrace_s` aborts an unscored match as MISS. For a non-match, the spell must begin before the test starts to cause an abort.

### DMTS Outcomes

At the reward-period decision, **IRFork mode** retains these outcomes:

| Trial relation | Response met | Outcome |
| --- | --- | --- |
| sample == test | yes | HIT |
| sample == test | no | MISS |
| sample != test | no | CR |
| sample != test | yes | FA |

In IRFork mode, a HIT triggers a response-contingent reward attempt when the reward period starts. A non-match FA can add the no-go timeout.

In **Lick mode**, a Match HIT triggers a left reward attempt (`port2/line6`) as soon as the left lick count reaches `Minlickcount` first. The response window stays open for its full duration, and the trial follows its normal end timing. A NonMatch CR triggers a right reward attempt (`port2/line7`) at response-window end plus `RewardDelay_s`, without requiring any right licks. Both rewards use the configured reward probability and require reward output to be enabled. A right-first Match MISS and a NonMatch FA both run to their normal end and add `PunishNoGoFA` to the ITI. A Match MISS with no qualifying choice uses the regular ITI. When **Punishment WN (MISS / FA)** is enabled, DMTS plays the same white noise for MISS and FA at the outcome decision, including an early IRFork MISS. Later licks cannot override the first qualifying side on a match trial, but right licks never prevent a subsequent left FA on a non-match trial.

In either mode, an eligible match can receive left Pavlov water when the post-test response window opens. This includes reminder and SmartTask Pavlov trials. A later HIT still scores as HIT and earns no extra pulse.

Both raw lick traces are plotted and recorded as `LeftLick.bin` and `RightLick.bin` when binary recording is enabled, and exported to NWB through the existing optional-trace export. Both configured channels must be distinct and included in `Channels`. Trial logs preserve `left_lick_count` and `right_lick_count`. For match trials, `choice_side` stores the first qualifying side, `correct_side` is left, and `lick_count` holds the chosen side's count (zero without a choice). For non-match trials, `choice_side` is left only for a left-criterion FA, `correct_side` is empty because no side response is required, and `lick_count` holds the left count. Existing single-threshold protocols import their `Lickthreshold` as the default for both side thresholds unless side-specific values are supplied.

## tAC

Task identifier:

```text
TaskType=tAC
```

tAC is a two-alternative choice task with no fork/IR requirement. The trial starts automatically when the ITI has elapsed. The first closed-loop sequence value is treated as the left-correct sound and the second value as the right-correct sound.

Main functions:

- `start_tac_trial()`
- `start_active_tac_trial()`
- `check_tac_sample()`
- `add_active_tac_lick()`
- `evaluate_active_tac_trial()`
- `finish_active_tac_trial()`

### tAC Trial Start

After `next_trial_allowed_time_s`, `check_tac_sample()` starts the next trial immediately. It does not wait for an IRFork crossing and does not require an animal-present signal.

### tAC Choice Scoring

Left and right licks are read from independent channels:

```text
TACLeftChannel=ai0
TACRightChannel=ai1
```

Each side has its own threshold:

```text
TACLeftThreshold
TACRightThreshold
```

The first side to reach `TACMinlickcount` during `ResponseWindow_s` becomes the choice.

When Pavlov is enabled, water can be delivered to the correct side at response-window opening. Choice scoring still runs for the full window, and a HIT after Pavlov water earns no extra pulse.

| Correct side | Chosen side | Outcome |
| --- | --- | --- |
| left | left | HIT |
| left | right | FA |
| right | right | HIT |
| right | left | FA |
| left/right | no choice | MISS |

Correct choices use `maybe_send_go_reward()` with `RewardGo` and `RewardDelay_s`. Wrong choices add the `PunishNoGoFA` timeout.

tAC uses side-specific reward outputs:

- Left-correct HIT: `Device/port2/line6`
- Right-correct HIT: `Device/port2/line7`

The GUI `Device` value supplies the device name, for example `Dev1/port2/line6` and `Dev1/port2/line7`.

## tAC Pretraining

Task identifier:

```text
TaskType=tACPretraining
```

tAC pretraining is an event-based shaping mode for exploration. It does not present sounds, does not wait for ITI, and does not open a response window. It continuously watches the left and right lick channels.

Main functions:

- `check_tac_pretraining_sample()`
- `finish_tac_pretraining_sequence()`

The rule is:

1. Wait for an upward crossing on either `TACLeftChannel` or `TACRightChannel`.
2. Store the first lick side and time.
3. If the opposite side licks next, send reward to the first side.
4. `left -> right` sends left/default reward on `Device/port2/line6`.
5. `right -> left` sends right reward on `Device/port2/line7`.
6. Log one `TrialLog.csv` event as `tAC-pretraining`, `ResultType=HIT`, and `choice_side=<first>-then-<second>`.
7. Reset immediately to wait for the next first lick.

Repeating the same side updates the stored first lick and keeps waiting for the opposite side. `MaxTrials` acts as a maximum reward-event count; `0` means unlimited. `PlaySound` is forced off for this task at runtime.

## Reward Output

`send_output_pulse()` controls the reward digital outputs. Left/default rewards use `Device/port2/line6`; right rewards use `Device/port2/line7`. It also records pulses for plotting and export through `record_trigger_pulse()`.

`trigger_output_on_crossing` must be enabled for behavioral rewards to physically send pulses.

Manual GUI reward controls call the same output path:

- **Left Reward** sends one left/default pulse.
- **Right Reward** sends one right pulse.
- **100 Left** sends a train of 100 left/default pulses.
- **100 Right** sends a train of 100 right pulses.

## Extension Notes

- Do not update GUI widgets directly from behavior logic running in the acquisition thread; use `plot_queue`.
- Keep trial creation in `create_trial()` so CSV and parameter rows remain synchronized.
- If adding a new outcome or reward path, decide separately whether it changes behavior scoring, reward delivery, or both.
- For any new task, implement explicit start, update, finish, and clear behavior rather than spreading state changes across unrelated functions.

## Go/No-Go SmartTask

When enabled, the latest 25 completed GO trials and latest 25 completed NoGo trials independently define HIT/(HIT+MISS) and CR/(CR+FA). At least 10 completed trials of each type are required, matching the moving-rate plot. Strictly above 90% HIT and below 25% CR starts a 25-completed-trial block with GO/NoGo weights `0.2 0.8`. The following 25 completed trials use `0.5 0.5`; SmartTask cannot change weights during that protected block. After those 25 trials, the controller can trigger again if the moving rates still qualify. Decisions occur between trials; repeated checks do not advance the counters. Disabling SmartTask restores `0.5 0.5`, and each new session resets the cycle. Sound IDs, Pavlov and reward parameters are unchanged. This rule applies to classic fork- and lick-triggered Go/No-Go; DMTS retains its existing SmartTask behavior.

The NoGo emphasis block length is configurable in Closed Loop Sequence as NoGo emphasis trials (positive integer, default 25; protocol key SmartTaskNoGoEmphasisTrials). Its value is captured when a block begins, so edits apply to the next emphasis block. The following Balanced protected block always remains 25 completed trials.
