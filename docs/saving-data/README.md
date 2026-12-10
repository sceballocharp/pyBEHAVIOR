# Saving Data

This document describes files written by `pyBEHAVIOR_v9.py` and the export contract used for downstream analysis.

## Session Folder

The GUI's **Save root** defaults to `\\helix.pasteur.fr\projects\Bathellierlab\Data\Behavior`. Set **User**, **Project**, and **Mouse** before starting. The program creates this session path under the selected root.

```text
<SaveRoot>\<UserName>\<ProjectName>\M<MouseId>\<YYYYMMDD>\<HHMMSS>_<ProjectName>_Data
```

Windows-invalid characters in the project name are replaced with underscores. A blank project name uses `UnnamedProject`. If a session folder already exists, the program adds a suffix such as `_001` before `_Data`. Braincodec health scans use the same user, project, and mouse folders, followed by `health_scans\<YYYYMMDD>`.

`prepare_session_folder()` writes `parameters.dat` and initializes the log paths.

- `trial_log_path`
- `parameters_log_path`

## Files Written During A Session

| File | Writer | Description |
| --- | --- | --- |
| `parameters.dat` | `write_parameters_dat()` | Session-level parameter snapshot written at session start. |
| `TrialLog.csv` | `write_trial_log()` | Trial-by-trial behavioral outcomes and timing. |
| `TrialLog.tsv` | `write_trial_log()` | Same trial rows as the CSV, tab-separated with a UTF-8 BOM. |
| `Parameters.csv` | `write_parameters_csv()` | Trial-by-trial parameter rows and block labels. |
| `BehaviorSignal.bin` | `handle_data()` | Continuous selected behavior signal as binary doubles. Older sessions may contain the legacy name `IRFork.bin`. |
| `LeftLick.bin` | `handle_data()` | Continuous left lick signal from `TACLeftChannel`. |
| `RightLick.bin` | `handle_data()` | Continuous right lick signal from `TACRightChannel`. |
| `SoundCopy.bin` | `handle_data()` | Continuous recorded sound-copy channel as binary doubles. |
| `TrialState.bin` | `handle_data()` | Continuous 0/1 trial-state trace as binary doubles. |
| `*.nwb` | `save_nwb()` | NWB export with acquisition, stimulus, trial, and compatibility datasets. |

When binary recording is enabled, the separate lick streams are written for tAC, tAC pretraining, and lick-triggered DMTS.

## CSV Writing

`write_csv(path, rows)` is the shared CSV helper.

It is used by:

- `write_trial_log()`
- `write_parameters_csv()`

The helper writes nothing if `path` or `rows` is empty. Field names come from the first row, so all rows in a given CSV should use a stable schema.

## TrialLog.csv

DMTS blanks are logged as `TrialType=0 DMTS-blank`, `ResultType=BLANK`, with zero sample/test sound IDs and zero HIT/MISS/CR/FA flags. Their left/right lick counts are retained. `BlankWeight` is saved in the session parameters and NWB metadata, and `blank_weight` in per-trial parameter rows. Blank NWB trial anchors use the trigger/start time rather than a nearby sound epoch.

Trial rows are created by `create_trial()` and finalized by task-specific finish functions.

Important fields:

- `trial`
- `timestamp`
- `trigger_time_s`
- `trial_end_s`
- `trigger_sample`
- `crossing_duration_s`
- `TrialType`
- `HIT`
- `MISS`
- `CR`
- `FA`
- `ResultType`
- `sound_id`
- `sample_sound_id`
- `test_sound_id`
- `lick_count`

## Parameters.csv

Parameter rows are created inside `create_trial()`. They capture the active protocol settings at trial creation time and include a `Block` label from `get_parameter_block_label()`.

`Block` is intended to group trials by stable protocol settings, not by trial number. The block signature comes from `get_current_parameters()`, so per-trial stimulus values such as `LightCode` and `SoundId` do not split blocks.

## Binary Stream Contract

Binary files contain native-endian 64-bit doubles packed in chunks with `struct.pack` (little-endian on Windows).

Readers should use the acquisition rate from `parameters.dat` to reconstruct sample times.

Current binary streams:

- `BehaviorSignal.bin`: selected behavior signal used for trial detection and scoring.
- `LeftLick.bin`: Left lick signal for dual-lick tasks.
- `RightLick.bin`: Right lick signal for dual-lick tasks.
- `SoundCopy.bin`: acquired sound-copy samples when a sound-copy column is available.
- `TrialState.bin`: synthetic trial-state trace.

## Sound And Reward Event State

These in-memory lists support plotting and export:

- `full_trigger_pulses`
- `full_sound_outputs`
- `trigger_pulses`
- `sound_outputs`

`full_*` lists are session-wide. Non-full lists are windowed for live plotting.

Live plotting shows playback intervals as green bars. The analog SoundCopy input defaults to `ai5` and is saved to `SoundCopy.bin` during binary recording. NWB uses the captured samples when available and otherwise exports an amplitude envelope derived from software playback records.

## NWB Export

Main functions:

- `save_nwb(silent=False)`
- `add_nwb_contract_tables(nwbfile, rate, sample_count, sound_epochs)`
- `build_nwb_contract_parameters(rate, exported_trial_count=None)`
- `validate_nwb_contract_hdf5(path)`
- `get_nwb_contract_trial_rows(sample_count, rate, sound_epochs)`
- `build_contract_sound_epochs(sample_count, rate)`
- `build_contract_sound_traces(sample_count, rate, sound_epochs)`
- `build_contract_trial_type_trace(ir_sample_count, ir_rate, trial_rows, sound_epochs)`

Selecting **NWB** as the output format exports on stop. **Save NWB** runs the same exporter manually. Export requires a saved behavior binary with samples. The exporter builds typed NWB objects, writes a temporary file, validates it against the NWB schema, reopens it with PyNWB, and checks the HDF5 compatibility paths before replacing the destination.

## NWB/HDF5 Compatibility Paths

The exporter preserves these HDF5 paths. The compatibility check requires the core traces and tables. Optional acquisition traces depend on the session's recorded binary data.

- `/acquisition/IRFork/data`
- `/acquisition/BehaviorSignal/data`
- `/acquisition/CameraSignal/data` when `CameraSignal.bin` contains recorded samples.
- `/acquisition/StimTrigger/data` when `StimTrigger.bin` contains recorded AI4 samples. With the configured digital output wired to AI4, the trace captures the approximately 100 ms marker for each task sound or light stimulus.
- `/acquisition/LeftLick/data` when `LeftLick.bin` exists.
- `/acquisition/RightLick/data` when `RightLick.bin` exists.
- `/stimulus/presentation/SoundCopy/data`
- `/intervals/trials/start_time` and `/intervals/trials/stop_time`
- `/acquisition/Parameters/key`
- `/acquisition/Parameters/value`

The NWB export writes the selected behavior signal at `/acquisition/BehaviorSignal/data` and at the compatibility path `/acquisition/IRFork/data`. Lick traces are exported when the corresponding binary files contain samples. The typed trials table and Parameters table preserve their HDF5 paths. Add new exported fields through the PyNWB objects and update validation when fields become mandatory.

See the [NWB data contract](../NWB_BEHAVIOR_GUI_DATA_CONTRACT.md) for downstream compatibility paths.

## Trial Timing in NWB

The `start_time` and `stop_time` columns in `nwb.trials` come from `trial_start_s` and `trial_end_s`. Older trial rows without `trial_start_s` use `trigger_time_s` as the start. The original trigger remains a separate NWB column. Times are relative to acquisition start. Punishment playback and the inter-trial interval can extend past the task-state trial end. The session timestamps use the host clock captured at acquisition start when available. `NWBSessionClock` identifies the clock source.

The separate 10 Hz `TrialType` display trace uses this `NWBTrialAnchor` policy.

```text
sound_epoch_start_or_trigger_time
```

Multiple anchors can fall in the same 100 ms bin. Use `nwb.trials` for full-resolution timing. Rows with unavailable or invalid boundaries or an anchor outside the recording are saved in `nwb.scratch["TrialsWithoutIntervals"]` when present. `NWBExportedTrials` counts the rows in `nwb.trials`, and `NWBOriginalTrialRows` counts the source rows.

## Data-Saving Pitfalls

- If a new parameter affects analysis, include it in `parameters.dat`, `Parameters.csv`, and NWB metadata.
- tAC side-specific reward routing is saved as `LeftRewardLine=port2/line6` and `RightRewardLine=port2/line7`.
- Lever mode plots the camera signal from `ai0` and saves its raw voltage samples as binary doubles in `CameraSignal.bin` when binary recording is enabled.
- If a new trial outcome is added, update CSV rows and NWB trial-type conversion helpers.
- If a new continuous stream is added, write it, close it, export it, and validate it.
- Avoid changing existing field names unless downstream analysis is updated at the same time.


