# pyBEHAVIOR v8 Parameters

This document describes the `parameters.dat` fields used by the current protocol workflow.

`protocol_generator.py` can generate four protocol families:

- `ClassicGoNoGo`
- `Lever`
- `DMTS`
- `tAC`
- `tACPretraining`

`pyBEHAVIOR_v9.py` currently imports and runs Classic Go/No-Go, Lever, DMTS, tAC, and tAC pretraining. DMTS can generate match and non-match trial types, with random sample/test sounds from a sound ID list such as `1:16`. tAC is a two-alternative choice task with one sound followed by left/right lick choice. tAC pretraining is a shaping mode with no sound and no ITI, where left-then-right triggers a left reward and right-then-left triggers a right reward.

## Braincodec v8 Trial Stimuli

Braincodec-generated trial files now separate light identity from sound identity:

| Column | Meaning |
| --- | --- |
| `LightCode` | Braincodec/PYNQ light pattern code. |
| `SoundId` | Optional pyBEHAVIOR sound ID. `0` means no sound. |

Generated Braincodec files currently keep the light codes as before and set `SoundId=0` for every trial. Internally, pyBEHAVIOR builds one `TrialStimulus` per trial, for example `{"light_code": 1, "sound_id": 0, "trial_type": "GO"}`.

For Braincodec classic Go/No-Go sessions, behavioral trial type comes from `LightCode`: `1` is GO, `0` is BLANK, and any other nonzero code is no-go. Sound playback happens only when `SoundId > 0`.

`LightTTLLine=port0/line2` documents the light trigger TTL line. This line is pulsed at Braincodec trial start independently of sound playback.

## Common Parameters

These are shared by every protocol tab.

| Parameter | GUI label | Meaning |
| --- | --- | --- |
| `UserName` | User | User/session owner name used in the output path. |
| `MouseId` | Mouse ID | Mouse identifier, saved under `M<MouseId>`. |
| `ProjectName` | Project | Project label stored in session metadata and used as the folder between the user and mouse folders. |
| `NICard_filename` | NI script | Path to the NI setup script. |
| `Sound_filename` | Sound file | Path to the sound `.mat` or `.wav` file. |
| `frec` | Acquisition rate Hz | Acquisition sampling rate in Hz. |
| `bin` | Callback/bin s | Acquisition callback/read chunk duration in seconds. |
| `TriggerTypeDropDown` | Trigger | Response signal source: `IRFork`, `Lick`, or `None`. |
| `OuputformatDropDown` | Output format | Output format selector. Note the historical misspelling is preserved for compatibility. |

The GUI `Channels` field should include `ai6,ai5,ai1,ai0` for the current rig layout. Runtime behavior signal selection is trigger-dependent: IRFork and Lever use `ai6`; Lick uses `ai0`; tAC defaults to left `ai0` and right `ai1`; SoundCopy uses `ai5`. During Lever tasks, `ai0` is also shown as a live lick trace, but lever trial start/reward logic still uses `ai6`. The selected behavior signal is written to `BehaviorSignal.bin` and recorded as `BehaviorSignalChannel` in session metadata.

Reward outputs use two digital lines. Left/default rewards use `Device/port2/line6`; right rewards use `Device/port2/line7`. The GUI has manual **Left Reward** and **Right Reward** buttons for single pulses, plus **100 Left** and **100 Right** buttons for reward-train testing.

Each reward button has its own **Pulse ms** entry, used for manual pulses, automatic rewards, and reward trains on that side. `Rewardduration_ms` stores the left/default duration and `RightRewardduration_ms` stores the right duration. Importing an older protocol with only `Rewardduration_ms` sets both sides to that duration. Trial timing reserves enough time for either valve when the reward side is not yet known.

## Classic Go/No-Go

Saved with:

```text
TaskType=ClassicGoNoGo
```

### Task

| Parameter | GUI label | Meaning |
| --- | --- | --- |
| `TaskType` | Task type | Protocol identifier, `ClassicGoNoGo`. |
| `MaxTrials` | Max trials | Maximum number of accepted trials. `0` means no limit. |
| `GoWeight` | Go weight | Relative probability weight for GO trials. |
| `NoGoWeight` | No-go weight | Relative probability weight for no-go trials. |
| `GoSoundId` | Go sound ID | Sound ID used for GO trials. |
| `NoGoSoundId` | No-go sound ID | Sound ID used for no-go trials. |
| `SoundLevel` | Sound level | Multiplicative gain for sound playback. |
| `RandomSeed` | Random seed | Seed for reproducible sound/trial sequence generation. |

### Timing

| Parameter | GUI label | Meaning |
| --- | --- | --- |
| `ITI_s` | ITI | Base inter-trial interval measured from trial end. |
| `ITIrandMin_s` | rand min | Minimum random ITI addition. |
| `ITIrandMax_s` | rand max | Maximum random ITI addition. |
| `Sounddelay_s` | Sound delay s | Delay from trial start to sound onset. |
| `SoundDuration_s` | Sound duration s | Duration of the sound stimulus. |
| `TrialDuration_s` | Trial duration s | Saved compatibility value from the generator; computed as the longer of sound end or latest possible delayed reward end. Runtime scoring follows the [trial timing rules](docs/behavior-rules/README.md#trial-timing-by-task). |
| `ResponseWindow_s` | Response window s | Classic Go/No-Go scoring duration. In Lick mode it starts at the trial trigger. In IRFork mode it starts at the later of trigger time and logged sound onset, or at the trigger when no onset was logged. |
| `RewardDelay_s` | Reward delay s | For classic GO HITs, delay from the moment the HIT criterion is reached to the reward pulse. For DMTS, it sets the delay from response-window end to the start of the reward period. Lick-mode Match HITs trigger a reward attempt immediately at criterion. |

### Outcome

| Parameter | GUI label | Used when | Meaning |
| --- | --- | --- | --- |
| `Rewardduration_ms` | Reward duration ms | All response modes | Water valve/trigger pulse duration in ms. |
| `RewardGo` | RewardGo Prob | GO HITs | Saved reward probability key for GO HITs, from `0` to `1`. `RewardGoProb` is accepted as an import alias. |
| `Pavlov` | Pavlov | GO and DMTS match trials | Probability of reward independent of the animal response, if no reward was already sent or scheduled. `0` disables Pavlov reward; `1` guarantees it with Trigger reward enabled. DMTS delivers this reward on the left at the reward period, only for match trials; non-match and blank trials receive no Pavlov reward. Behavioral scoring and normal response-based rewards remain unchanged. |
| `PunishNoGoFA` | Timeout false alarms | no-go FA | Timeout duration after a no-go false alarm, in seconds. |
| `HITThreshold_percent` | HIT threshold % | `TriggerTypeDropDown=IRFork` | Percentage of `ResponseWindow_s` that the IR beam signal must remain above threshold to count as HIT/FA. |
| `Minlickcount` | Min lick count | `TriggerTypeDropDown=Lick` | Number of upward crossings over `Lickthreshold` required to count as HIT/FA. |
| `Lickthreshold` | Signal threshold V | `TriggerTypeDropDown=Lick` | Voltage threshold used to detect lick crossings. |

### Response Mode Distinction

For IR beam scoring:

```text
TriggerTypeDropDown=IRFork
HITThreshold_percent=<0-100>
```

`HITThreshold_percent` is converted to seconds:

```text
required_time_above_threshold = ResponseWindow_s * HITThreshold_percent / 100
```

For lick-port scoring:

```text
TriggerTypeDropDown=Lick
Lickthreshold=<volts>
Minlickcount=<count>
```

A response is scored when the signal crosses above `Lickthreshold` at least `Minlickcount` times during the response window. In classic Go/No-Go, that response window starts at trial start, so the sound is shown inside the scoring window when the protocol preview is drawn. If `RewardDelay_s` is greater than zero, a GO HIT is scored immediately but the output reward pulse is sent at `HIT_time + RewardDelay_s`.

Classic Go/No-Go starts trials differently depending on the trigger source. With `TriggerTypeDropDown=IRFork`, the next rising crossing can start a trial after the ITI and any timeout, with at least one continuous second below threshold immediately before the crossing. With `TriggerTypeDropDown=Lick`, the next trial starts as soon as the ITI has elapsed; licks are then counted during the response window.

## Lever

GO sound sequences stop before `LeverTestSoundId`: with GO start `1` and Test start `10`, GO plays only IDs `1` through `9`, then remains silent while the lever trial continues. Hold/release scoring and rewards are unchanged. The limit is captured at trial start; edits apply to the next trial. If the GO start ID is at or above the Test start ID, the GO trial is silent. Test sequences are not capped by this limit.

Lever trials are selected independently at each accepted press using relative **GO weight** (`LeverGoWeight`, default `1`) and **Test weight** (`LeverTestWeight`, default `0`). For example, `0.8` and `0.2` give an 80% GO / 20% Test probability, not fixed counts. The live Trial Structure controls also expose **GO start ID** (`GoSoundId`, default `1`) and **Test start ID** (`LeverTestSoundId`, default `10`). Changes affect subsequent trials. This uses weighted random selection like Classic, but draws at press acceptance rather than consuming the Classic sound sequence; Classic sequence controls and its seed do not control these draws.

GO sequences start at `GoSoundId`; Test sequences start at `LeverTestSoundId`. Both advance through consecutive IDs with the same sound timing and lever scoring. Test trials are unrewarded by default. Enable **Reward Test/Probe Trials** in **Trigger and Sounds** (`LeverRewardTestTrials=1`) to give Test trials the same reward rules as GO trials: simple hold and strict-window single rewards use `RewardGo`; Release + bonus guarantees in-window triple rewards and applies `RewardGo` to late single rewards. **Trigger reward** must still be enabled. The checkbox is captured at trial start, so live edits apply to subsequent trials. Older protocols reset it to `0`; the protocol generator offers the same setting. Trial logs label trials `1 Lever-GO` or `2 Lever-Test`, retain HIT/MISS scoring, and record the actual starting `sound_id` and captured `lever_reward_test_trials` flag. Session parameters also store `LeverRewardTestTrials`. Old protocols without the selection settings reset to GO-only selection. Invalid live weights fall back to GO-only selection; the protocol generator rejects invalid weights.

Saved with:

```text
TaskType=Lever
```

| Parameter | GUI label | Meaning |
| --- | --- | --- |
| `TaskType` | Task type | Protocol identifier, `Lever`. |
| `LeverThreshold` | Lever threshold V | Voltage threshold crossed by the lever signal to start a lever response. |
| `GoSoundId` | GO sound ID | Sound ID triggered when the lever threshold is crossed. |
| `SoundLevel` | Sound level | Multiplicative gain for sound playback. |
| `LeverHoldTime_s` | Lever hold time s | Time the lever signal must remain above threshold before reward logic is triggered. |
| `LeverStartDebounce_s` | Start debounce s | Time a new upward crossing must remain above `LeverThreshold` before the trial is accepted. Default is `0.1` s. |
| `LeverReleaseDebounce_s` | Release debounce s | Time the lever signal must remain below `LeverThreshold` before a release is accepted. Default is `0.05` s. This can be changed live during behavior. |
| `LeverReqRelBonus` | Require release + bonus | Optional second-level lever behavior. `0` rewards once hold time is reached; `1` rewards when the animal releases. The release timing determines MISS, bonus HIT, or normal HIT. |
| `LeverReqRelWindow` | Require release within window | Default `0`. When `1`, release from `LeverHoldTime_s` through `LeverHoldTime_s + LeverReleaseWindow_s` (inclusive) scores HIT with one reward opportunity. Early or late release scores MISS. |
| `LeverReleaseWindow_s` | Release window s | Timing window around `LeverHoldTime_s`. With Require release + bonus enabled, releases before `LeverHoldTime_s - LeverReleaseWindow_s` are MISS. Releases within `LeverHoldTime_s +/- LeverReleaseWindow_s` are HIT and send three reward pulses total. Releases later than this window still count as HIT and send the normal single reward pulse. |
| `Rewardduration_ms` | Reward duration ms | Water valve/trigger pulse duration in ms. |
| `RewardGo` | RewardGo Prob | Probability that a successful lever response is rewarded, from `0` to `1`. In Release + bonus mode, applies only to late-release single rewards; in-window triple rewards have probability `1`. Other lever modes use this probability for every HIT. |

Lever trials also require a clean reset between trials: after the trial ends and the ITI has elapsed, the lever signal must be observed below `LeverThreshold` before the next upward crossing can start a new trial. A new lever press must then remain above `LeverThreshold` for `LeverStartDebounce_s` before the trial is accepted, preventing single-sample noise from starting trials. The live plot shows both the lever/IR fork signal from `ai6` and licks from `ai0`; only `ai6` controls the lever behavior.

With Require release + bonus enabled, `LeverReleaseWindow_s` controls the timing zone around the target hold time. For example, with `LeverHoldTime_s=1.0` and `LeverReleaseWindow_s=0.25`, releasing before `0.75` s is MISS, releasing from `0.75` to `1.25` s is HIT with three reward pulses total, and releasing after `1.25` s remains a HIT but sends only one reward pulse.

In this example, `RewardGo=0.5` rewards approximately half of late releases with one pulse, while every in-window release receives three pulses. `RewardGo=0` disables late-release rewards but preserves triple rewards. The GUI **Trigger reward** switch must still be enabled for any automatic reward. A HIT stays a HIT when its single reward is probabilistically omitted.

## DMTS

Saved with:

```text
TaskType=DMTS
```

DMTS means delayed match to sample. Trial type `1` is match (same sample/test sound ID); `2` is non-match (different IDs). Audio Match draws and repeats one ID from `DMTSSoundIds` when `DMTSRandomMatchSounds=1`. When the setting is off or the list is empty, audio Match repeats `SampleSoundId`. Audio NonMatch draws from the list when `DMTSRandomMatchTrials=1` and uses the fixed pair when it is off. In Lick mode, the first side reaching `Minlickcount` on a match trial locks the outcome: left HIT, right MISS. If neither side reaches criterion, the trial is also a MISS. Simultaneous qualifying crossings favor left. On non-match trials, left licks below `Minlickcount` give CR; reaching criterion gives FA. Right licks are recorded but do not affect non-match scoring. A Match HIT triggers a left reward attempt immediately when the left side reaches criterion first, and the response window stays open for its full duration. A NonMatch CR triggers a right reward attempt at response-window end plus `RewardDelay_s`. Both use the configured reward probability and require reward output to be enabled. Right-first Match misses and NonMatch false alarms continue to normal end, then add the configured timeout to the ITI. When Punishment WN is enabled, DMTS plays the same cue for misses and false alarms. IRFork mode retains its existing scoring and fork-hold requirement.

With **NoLick period** off (the default), DMTS in Lick mode starts trials automatically after the previous trial ends and its ITI plus any false-alarm timeout have elapsed. The first trial starts on the first acquired sample. No lick or below-threshold reset is required to start a trial; licks count only during the response window after the test sound. With **NoLick period** on, both lick inputs must remain quiet for one second after the ITI and any timeout. The first trial also requires a quiet second. IRFork mode requires its usual reset and rising crossing.

### Task

| Parameter | GUI label | Meaning |
| --- | --- | --- |
| `TaskType` | Task type | Protocol identifier, `DMTS`. |
| `MaxTrials` | Max trials | Maximum number of accepted trials. |
| `GoWeight` | Match weight | Relative probability for DMTS trial type `1`, match. |
| `NoGoWeight` | Non-match weight | Relative probability for DMTS trial type `2`, non-match. |
| `BlankWeight` | Blank weight (silent) | Relative probability for DMTS trial type `0`. Default `0`, including older protocols. Normal timing and lick recording continue with silent stimuli and no reward. The optional blank lick timeout can extend the ITI. |
| `GoSoundId` | Match trial type | Fixed runtime value `1` for match trials. |
| `NoGoSoundId` | Non-match trial type | Fixed runtime value `2` for non-match trials. |
| `SampleSoundId` | Sample sound ID | First/sample sound stimulus. |
| `TestSoundId` | Test sound ID | Second/test sound stimulus. |
| `DMTSRandomMatchTrials` | Random NonMatch sounds | `0` uses fixed `SampleSoundId`/`TestSoundId` and `1` draws from the list. |
| `DMTSRandomMatchSounds` | Random Match sounds | `0` repeats `SampleSoundId` and `1` draws and repeats one ID from the list. Older protocols default to `1`. |
| `DMTSSoundIds` | Sound IDs | Sound ID list for randomized DMTS sounds. `1:16` selects IDs from 1 through 16. Match trials use one ID twice; non-match trials use two different IDs. Comma/space lists such as `1,2,5,9` are also accepted. |
| `SoundLevel` | Sound level | Multiplicative gain for sound playback. |
| `RandomSeed` | Random seed | Seed for reproducible trial sequence generation. |

### Timing

| Parameter | GUI label | Meaning |
| --- | --- | --- |
| `ITI_s` | ITI | Base inter-trial interval measured from trial end before the next sample sound can start. |
| `ITIrandMin_s` | ITI min | Minimum random ITI addition. |
| `ITIrandMax_s` | ITI max | Maximum random ITI addition. |
| `SoundDuration_s` | Sound duration s | Duration of each sound stimulus. |
| `Delay_s` | Delay s | Delay between the end of sample sound and start of test sound. |
| `ResponseWindow_s` | Response window s | DMTS scoring duration. In audio trials, it starts at logged test onset plus `SoundDuration_s`, with scheduled test time as the fallback. See [DMTS timing](docs/behavior-rules/README.md#dmts-timing) for the light timeline and reward period. |
| `RewardDelay_s` | Reward delay s | Delay from response-window end to the start of the reward period, when lick-mode NonMatch CR, IRFork HIT, and eligible Pavlov rewards are attempted. Lick-mode Match HIT reward attempts occur immediately at criterion while the response window continues. |
| `DMTSForkGrace_s` | Fork grace s | IRFork-only grace/debounce duration. The fork signal must remain below threshold for this long before the trial stops as a MISS. |

### Outcome

| Parameter | GUI label | Meaning |
| --- | --- | --- |
| `Rewardduration_ms` | Reward duration ms | Water valve/trigger pulse duration in ms. |
| `RewardProb` | Reward prob | Probability that a correct DMTS response is rewarded, from `0` to `1`. |
| `HITThreshold_percent` | Threshold of RW for HIT % | Percentage of the response window required for HIT classification. |
| `Minlickcount` | Min licks | Match: first side reaching this count locks HIT (left) or MISS (right). Non-match: left below this count gives CR, otherwise FA; right counts do not affect scoring. |
| `TACLeftChannel` / `TACRightChannel` | Left/right lick channel | DMTS Lick mode inputs, default `ai0` / `ai1`; both must be in `Channels`. |
| `TACLeftThreshold` / `TACRightThreshold` | Left/right threshold | Independent lick thresholds in volts, default `1` each. Older `Lickthreshold` imports provide the fallback for both. |

## tAC

Saved with:

```text
TaskType=tAC
```

tAC means two-alternative choice. Trials start automatically when the ITI has elapsed, like lick-triggered Classic Go/No-Go. There is no IRFork/fork-entry requirement for this task. The closed-loop sequence defines which sound is presented: the first sequence value is the left-correct sound and the second sequence value is the right-correct sound.

| Parameter | GUI label | Meaning |
| --- | --- | --- |
| `GoSoundId` | Left sound ID | Sound ID for left-correct trials. |
| `NoGoSoundId` | Right sound ID | Sound ID for right-correct trials. |
| `GoWeight` | Left weight | Relative probability of left-correct trials. |
| `NoGoWeight` | Right weight | Relative probability of right-correct trials. |
| `TACLeftChannel` | Left chan | AI channel used for left licks. Default `ai0`. |
| `TACRightChannel` | Right chan | AI channel used for right licks. Default `ai1`. |
| `TACLeftThreshold` | Left thresh | Voltage threshold for left lick crossings. |
| `TACRightThreshold` | Right thresh | Voltage threshold for right lick crossings. |
| `TACMinlickcount` | Choice licks | Number of crossings required for a side choice. |
| `TACLeftBinary` | saved metadata | Continuous left lick file, `LeftLick.bin`, written for tAC sessions. |
| `TACRightBinary` | saved metadata | Continuous right lick file, `RightLick.bin`, written for tAC sessions. |

tAC outcomes:

| Event | Outcome |
| --- | --- |
| Correct side reaches `TACMinlickcount` first | HIT |
| Wrong side reaches `TACMinlickcount` first | FA |
| No side reaches the criterion before response-window end | MISS |

Correct choices use `RewardGo` and `RewardDelay_s`. Wrong choices use `PunishNoGoFA` as the timeout.

tAC reward outputs:

| Correct side | Digital output |
| --- | --- |
| left | `Dev1/port2/line6` |
| right | `Dev1/port2/line7` |

The actual device name comes from the GUI `Device` field, so `Dev1` changes if that field changes. Session metadata stores `LeftRewardLine=port2/line6` and `RightRewardLine=port2/line7`.

## tAC Pretraining

Saved with:

```text
TaskType=tACPretraining
```

tAC pretraining is an exploration/shaping mode for tAC. It uses the same left/right lick channels and thresholds as tAC, but does not play sounds, does not use ITI, and does not use a response window.

| Parameter | GUI label | Meaning |
| --- | --- | --- |
| `TACLeftChannel` | Left lick channel | Channel for the first lick in the required sequence. Default `ai0`. |
| `TACRightChannel` | Right lick channel | Channel for the second lick in the required sequence. Default `ai1`. |
| `TACLeftThreshold` | Left threshold V | Voltage threshold for detecting left upward crossings. |
| `TACRightThreshold` | Right threshold V | Voltage threshold for detecting right upward crossings. |
| `Rewardduration_ms` | Reward duration ms | Duration of the left reward pulse. |
| `RewardGo` | RewardGo Prob | Reward probability for completed alternating lick sequences. Default `1`. |
| `MaxTrials` | Max rewards | Maximum number of rewarded alternating lick events. `0` means unlimited. |

Runtime rule:

```text
left lick -> right lick -> left reward on Device/port2/line6
right lick -> left lick -> right reward on Device/port2/line7
```

Each completed alternating sequence is logged as a `tAC-pretraining` HIT event in `TrialLog.csv`.

## Import Compatibility

`pyBEHAVIOR_v9.py` still accepts several legacy aliases:

| Legacy key | Current meaning |
| --- | --- |
| `OutputformatDropDown` | Alias for `OuputformatDropDown`. |
| `HIT`, `HIT_s`, `HITThreshold_s` | Legacy names for the HIT threshold field. |
| `RewardGoProb` | Alias for the saved `RewardGo` reward probability field. |
| `PunishInterval` | Legacy punishment field; prefer `PunishNoGoFA`. |

## Parameter Blocks

`Parameters.csv` stores one row per accepted trial. The `Block` column groups consecutive trials that used the same protocol/settings. It is intended to change only when an experiment parameter changes, not simply because a new trial starts.

Block labels are assigned from the stable `get_current_parameters()` snapshot. Trial-specific fields such as `trial`, `timestamp`, `LightCode`, `SoundId`, per-trial sample/test IDs, `trigger_time_s`, `trigger_sample`, and the drawn per-trial `iti_s` do not split blocks. The ITI settings (`ITI_s`, `ITIrandMin_s`, and `ITIrandMax_s`) are still part of the block signature, so changing the protocol's ITI configuration starts a new block.

## Runtime Status

### DMTS Trial Structure controls

| Protocol key | GUI control | Default / behavior |
| --- | --- | --- |
| `DMTSMissesBeforeReminder` | Match misses | Positive integer, default 5. Consecutive match misses before reminders. |
| `DMTSReminderTrials` | Reminder trials | Positive integer, default 3. Number of forced match-only reminder trials. |
| `DMTSBlankLickTimeout` | Timeout for licking during blank response window | Unchecked (`0`) by default. Any left or right response-window lick adds `PunishNoGoFA` seconds after the blank trial, in addition to its ITI. The trial stays BLANK with FA=0. Licks outside the window do not trigger it. |

These controls appear in Trial Structure for DMTS, and are saved/imported with protocols and recorded in parameter logs. Old protocols reset them to 5, 3, and off. The protocol generator exposes the same settings, plus the shared FA / blank lick timeout duration (0–10 seconds).

### DMTS lick lapse recovery

DMTS in Lick mode automatically detects `DMTSMissesBeforeReminder` consecutive misses among match trials (default 5). Non-match and blank trials do not change this streak; a match HIT resets it. The next `DMTSReminderTrials` trials (default 3) are forced to match, without consuming entries from the normal sequence. Each receives a left Pavlov reward with probability 1 when reward output is enabled, regardless of the normal `Pavlov` value. An existing correct-response reward is not duplicated. Normal sound selection, response windows, reward timing, and ITIs still apply.

Engagement means at least one left or right lick during any reminder response window, before its scheduled Pavlov reward. All configured reminder trials complete. If engagement occurred, normal sequencing resumes and the miss streak resets. Otherwise, acquisition stops after the final reminder trial finishes and uses the normal stop/save routine. Reminder trials may extend beyond `MaxTrials` so the reminder block can complete; the limit applies again afterward. This rule resets on each new session and does not apply to IRFork DMTS.

`TrialLog.csv` marks these trials with `dmts_reminder=1` (ordinary trials use 0). Outcomes retain their normal HIT/MISS/FA scoring. Recovery and automatic-stop decisions are also written to the session log.

| Protocol | Generated by `protocol_generator.py` | Imported by `pyBEHAVIOR_v9.py` | Runtime behavior in `pyBEHAVIOR_v9.py` |
| --- | --- | --- | --- |
| Classic Go/No-Go | Yes | Yes | Implemented. |
| Lever | Yes | Yes | Implemented. |
| DMTS | Yes | Yes | Initial sample-delay-test structure implemented with same-ID matching and optional randomized same-ID sound lists. |
| tAC | Yes | Yes | Implemented as automatic-start left/right lick choice with no fork/IR requirement. |
| tACPretraining | Yes | Yes | Implemented as alternating lick shaping with no sound and no ITI. |

`LeverReqRelBonus` is the canonical lever release/bonus parameter. The runtime and protocol generator still accept `LeverRequireRelease` as an import alias; when both are present, `LeverReqRelBonus` takes precedence. New exports use `LeverReqRelBonus`. The internal variable and trial-log field `lever_require_release` are unchanged.

The release modes are mutually exclusive in the GUI. If both flags are enabled in an imported file, window-only mode takes precedence and a message is shown. Missing `LeverReqRelWindow` resets it to `0` on import. With both flags off, simple hold behavior is unchanged.
