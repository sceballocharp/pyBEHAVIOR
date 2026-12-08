# GUI

This document describes how the main `pyBEHAVIOR_v8.py` Tkinter GUI is built and how to change the visual structure without changing acquisition, task rules, or saved-data behavior.

## Core Principle

`_build_ui()` should be treated as layout and widget wiring. It creates Tk variables, frames, entries, buttons, checkboxes, and canvases. The behavior of the experiment lives in other functions such as `start_live()`, `check_trigger()`, `evaluate_active_trial()`, `finish_active_trial()`, `save_nwb()`, and the task-specific DMTS/lever functions.

Safe GUI-only changes usually include:

- Moving a widget to another frame, row, or column.
- Renaming a visible label while keeping the same Tk variable.
- Changing widget widths or padding.
- Grouping related controls differently.
- Showing or hiding existing controls for a task type.

Risky changes include:

- Renaming a Tk variable attribute such as `self.reward_go`.
- Changing a button command.
- Changing values in a combobox without checking downstream logic.
- Removing a widget whose variable is used by parameter import/export.
- Moving task logic into `_build_ui()`.

## Main GUI Builder

The main GUI is built in:

```python
def _build_ui(self):
```

The main window is a `ttk.Notebook` with two top-level tabs:

| Tab | Main responsibility |
| --- | --- |
| `Behavior` | NI acquisition, behavior rules, sound/reward controls, live plot, trial log, and session files. |
| `Braincodec` | Reusable `BraincodecTkPanel` for LED-array trial generation, upload to the PYNQ runner, remote start/stop/status, and remote log download. |

The `Behavior` tab currently contains these sections:

| Section | Frame title | Main responsibility |
| --- | --- | --- |
| Left column, top | `Control And Files` | Start/stop, import parameters, NWB save, `.bin` viewer, simulation, file selectors, left/right reward trains, stim generator. |
| Left column | `Session` | User, mouse, project, output format, save root. |
| Left column | `Trigger And Sound` | Trigger source, binary writing, automatic reward toggle, manual left/right reward buttons, sound playback, threshold, pulse duration, sound ID/level, task-specific checkboxes. |
| Left column, center | `Live Acquisition` | Live plot canvas. For Lever, this draws the `ai6` lever/IR fork signal plus the `ai0` camera trace. For tAC, tAC pretraining, and lick-triggered DMTS, this draws separate left/right lick traces from `TACLeftChannel` and `TACRightChannel`. |
| Left column, bottom | `Output` | Text log. |
| Right parameter column, top | `Closed Loop Sequence` | Sequence length, values, weights, seed, max trials, sequence status. |
| Right parameter column | `Acquisition` | NI device, channel list, acquisition rate, plotting window, callback size, and scaling. Terminal configuration is kept internal. |
| Right parameter column | `Session Health` | Observed rate, callback timing, dropped plot frames, reward count, trial count, and current state. |
| Right parameter column, bottom | `Trial Structure` | Task timing, response criteria, reward settings, task-specific fields. |

The root frame is split into two main columns. `build_scrollable_settings()` places a canvas and vertical scrollbar in root column `1`, spanning rows `0` through `5`. The parameter panels sit inside the canvas and scroll with the wheel over the settings pane. `fit_initial_window()` sizes the initial window to fit the available screen, using the work area on Windows. The operational controls, live plot, and log are placed in root column `0`. Parameter panels are arranged as two label-entry groups per row, using grid columns `0/1` and `2/3`.

`Trigger And Sound` also includes read-only status text for the selected behavior channel, active task rule, reward valve mapping, and light trigger TTL line. These labels are backed by `behavior_channel_var`, `behavior_rule_var`, `left_valve_var`, `right_valve_var`, and `light_ttl_var`, and are refreshed by `update_behavior_readouts()` or `update_valve_mapping_readouts()`.

## Braincodec Tab

`_build_braincodec_tab(parent)` creates the Braincodec tab. It imports and embeds `BraincodecTkPanel` from `braincodec.tk_panel`.

The embedded panel receives three callbacks from `pyBEHAVIOR_v8.py`:

- `session_metadata_provider=self.get_braincodec_session_metadata`
- `on_trials_generated=self.use_braincodec_trials`
- `local_log_dir_provider=self.get_braincodec_log_download_dir`

`use_braincodec_trials(codes, path)` is the bridge from Braincodec trial generation to the Behavior tab. In v8, Braincodec light identity and acoustic sound identity are intentionally separate. The generated trial file uses two columns:

| Column | Meaning |
| --- | --- |
| `LightCode` | Braincodec/PYNQ light pattern code. |
| `SoundId` | Optional pyBEHAVIOR sound ID. `0` means no sound. |

Generated files currently set `SoundId=0` for every trial. pyBEHAVIOR builds a simple `TrialStimulus` dictionary per trial:

```python
{"light_code": 1, "sound_id": 0, "trial_type": "GO"}
```

Behavioral trial type is defined from `LightCode`: `1` is GO, `0` is BLANK, and any other nonzero light code is scored as no-go. Sound playback is independent and occurs only when `SoundId > 0`.

For compatibility with the existing PYNQ Braincodec driver, the upload path sends only the first column (`LightCode`) to the board, while pyBEHAVIOR keeps both columns locally.

## Layout System

The GUI uses Tkinter `ttk` widgets with the `grid()` geometry manager for most controls.

Important patterns:

- Parent frames are usually `ttk.LabelFrame`.
- The live plot and log text use `pack()` inside their local frames.
- Most labeled entries are created by `_entry()`.
- File selector rows are created by `_file_row()`.
- Dynamic task controls are shown/hidden by `update_task_parameter_visibility()`.

Avoid mixing `pack()` and `grid()` inside the same parent frame.

## Helper Methods

### `_entry(parent, col, label, var, width=10, row=0, state="normal")`

Creates a label and entry pair, places them with `grid()`, and returns:

```python
(label_widget, entry_widget)
```

Use this helper for normal parameter fields. If the field needs to be hidden for some task types, save the returned pair:

```python
self.example_widgets = self._entry(trial, 0, "Example", self.example_var, row=4)
```

Then control it in `update_task_parameter_visibility()`.

### `_file_row(parent, row, label, var, command)`

Creates one row with:

- Label
- Entry
- Browse button

Use this only for file/path fields.

### `set_widget_pair_visible(widgets, visible, row, col)`

Shows or hides a label/entry pair created by `_entry()`. It calls `grid()` or `grid_remove()` without destroying the widgets.

This is the preferred way to conditionally show task-specific parameter fields.

### `update_task_parameter_visibility()`

Central visibility controller for fields that differ across:

- Classic Go/No-Go
- Lever
- DMTS
- Lick trigger
- IRFork trigger

If a GUI control should appear only for one task type, put that rule here instead of scattering `grid_remove()` calls elsewhere.

## Tk Variables

Most GUI state is stored in Tk variables:

- `tk.StringVar`
- `tk.BooleanVar`

These variables are not just visual. Many are used by:

- Parameter import in `apply_imported_parameters()`.
- Runtime parameter snapshot in `get_current_parameters()`.
- Trial logging in `create_trial()`.
- Behavior logic such as `check_trigger()` and scoring functions.
- Plotting and saving.

Because of that, visible labels can change freely, but variable attribute names should be treated as API.

Examples:

| Attribute | Used for |
| --- | --- |
| `self.trigger_type` | Trigger source: `IRFork`, `Lick`, `None`. |
| `self.task_type` | Runtime protocol family. |
| `self.reward_go` | Response-contingent GO reward probability. |
| `self.pavlov` | GO reward probability independent of response. |
| `self.threshold_v` | Threshold for IRFork/lever-style signals. |
| `self.lick_threshold` | Lick threshold when trigger is lick. |
| `self.lever_require_release` | Optional press-hold-release lever mode. |

## Button Commands

Buttons connect UI actions to runtime functions. Changing a button command changes behavior.

Examples:

| Button | Command |
| --- | --- |
| Start Live | `self.start_live` |
| Stop | `self.stop_live` |
| Clear | `self.clear_plot` |
| Import parameters | `self.import_parameters_file` |
| Save NWB | `self.save_nwb_placeholder` |
| Open `.bin` | `self.open_bin` |
| Session Overview | `self.open_results_window` |
| 100 Left | `self.toggle_reward_train("left")` |
| 100 Right | `self.toggle_reward_train("right")` |
| Left Reward | `self.send_output_pulse(reward_side="left")` |
| Right Reward | `self.send_output_pulse(reward_side="right")` |
| Test Sound | `self.play_loaded_sound(use_sequence=False)` |
| ReGenerate Sequence | `self.generate_sequence` |

For layout-only edits, keep these command bindings unchanged.

Set **Save root**, **User**, **Project**, and **Mouse** in the **Session** panel before starting. **Stop** exports automatically when **NWB** is selected. **Save NWB** exports manually from saved binary data. See [Saving Data](../saving-data/README.md).

## Current Dynamic Visibility Rules

`update_task_parameter_visibility()` currently handles:

- `Sound delay s` visible for Classic Go/No-Go.
- `Delay s` visible for DMTS.
- `Min licks` hidden for lever and tAC.
- `Lick thresh` visible for classic lick-triggered Go/No-Go.
- `Resp. hold %` visible for non-lever, non-tAC non-lick trigger.
- Lever shows hold and debounce settings, `StartSeq`, `EndSeq`, and `Test start ID`.
- `Require release + bonus` and `Require release within window` checkboxes visible for lever in `Trial Structure`.
- **Random Match sounds** draws one audio sound from **Sound IDs** per Match trial and repeats it as the test. Turn it off to repeat **Sample Sound ID** on every audio Match.
- **Random NonMatch sounds** draws different audio sounds from **Sound IDs**. Turn it off to use **Sample Sound ID** and **Test Sound ID**. If the two IDs are equal, the test uses the sample ID plus one.
- The shared punishment WAV controls appear as **No release noise** and **Noise file** for Lever, and **Punishment WN (MISS / FA)** and **Noise file** for DMTS.
- Left/right channel and threshold fields appear for tAC, tAC pretraining, and lick-triggered DMTS.
- tAC choice-lick count is used by normal tAC; tAC pretraining rewards alternating left/right or right/left sequences.

When adding a task-specific control, add it to this visibility function.

## Trace Callbacks

Some variables trigger UI updates when edited:

```python
var.trace_add("write", lambda *_: self.update_trial_duration())
self.task_type.trace_add("write", lambda *_: (self.update_task_parameter_visibility(), self.update_trial_duration()))
self.trigger_type.trace_add("write", lambda *_: self.update_task_parameter_visibility())
```

Trace callbacks are GUI refresh logic. Keep them lightweight. Do not run acquisition, hardware, file writes, or behavioral scoring from a trace callback.

## Safe Examples

### Move A Field To A New Row

This changes layout only:

```python
self._entry(trial, 6, "Pavlov", self.pavlov, width=6, row=1)
```

The behavior stays the same because the same `self.pavlov` variable is used.

### Rename A Label

This changes only visible text:

```python
self._entry(trial, 6, "Pavlov prob", self.pavlov, width=6, row=0)
```

Do not rename `self.pavlov` unless every import/export/runtime reference is updated.

### Move A Checkbox Between Frames

This is safe if the same variable and command are preserved:

```python
ttk.Checkbutton(new_parent, text="Require release + bonus", variable=self.lever_require_release)
```

If the checkbox is task-specific, update `update_task_parameter_visibility()` so it appears/disappears correctly.

## Adding A New GUI Parameter

If the new field is purely visual and does not affect behavior or saving:

1. Create a Tk variable.
2. Add a widget in `_build_ui()`.
3. Add visibility rules if needed.

If the new field affects runtime or should be saved, follow the full parameter checklist in [Parameters](../parameters/README.md):

1. GUI variable and widget.
2. Import mapping.
3. `get_current_parameters()`.
4. `write_parameters_dat()`.
5. Trial parameter row.
6. NWB metadata.
7. `protocol_generator.py`.
8. Example protocol `.dat`.
9. Documentation.

## GUI-Only Change Checklist

Before finishing a GUI restructuring change:

1. Confirm no behavior function was edited unless intentionally requested.
2. Confirm existing Tk variable names are unchanged.
3. Confirm button `command=` bindings are unchanged.
4. Confirm task-specific visibility still works for Classic Go/No-Go, Lever, DMTS, tAC, and tAC pretraining.
5. Run:

```powershell
.venv\Scripts\python.exe -m py_compile pyBEHAVIOR_v8.py
```

6. If possible on the rig computer, open the GUI and switch between or import protocols for all five task types to check layout.

## Common Pitfalls

- Creating a second Tk variable for an existing parameter breaks import/export unless the rest of the code is updated.
- Forgetting to store the return value from `_entry()` makes it harder to hide/show a task-specific field.
- Changing combobox option text can break logic that compares exact strings, such as `self.trigger_type.get().strip().lower() == "lick"`.
- Destroying widgets instead of using `grid_remove()` can break later visibility toggles.
- Running hardware or file operations from `_build_ui()` makes the GUI hard to open safely.



The lever-only `Require release + bonus` and `Require release within window` checkboxes are placed in `Trial Structure` with the lever timing fields. `Require release within window` uses `self.lever_req_rel_window`. Selecting it clears the bonus checkbox, and selecting bonus clears window-only. The generator uses the same mutually exclusive choices.

## Inline entry validation (v8)

Editable main-window fields keep separate draft and runtime values. Invalid/incomplete drafts show red text/highlighting with a short adjacent explanation; the last valid value remains active. Valid drafts update the runtime variables, while sequence application still follows the existing ReGenerate Sequence workflow. Sequence values/weights, axis limits, ITI bounds, and paired channels must be consistent before edited pairs are applied. Optional blank protocol defaults remain allowed. Read-only fields have no editor, and output-format/trigger dropdowns are restricted to supported choices. Runtime-generated settings and imported protocols refresh the editors. Paths are checked for syntax and expected file extension; disk/network availability and hardware readiness remain startup checks. This validation applies to the main Behavior GUI, not the separate Braincodec panel or stimulus-generator window.

## Investigating Go/No-Go SmartTask exits

Use `run_pyBEHAVIOR_v8_diagnostics.bat` to launch the normal GUI with per-computer, per-run logs in `diagnostics/`. The launcher keeps its console open after exit. Logs contain GUI messages, SmartTask phase transitions, Python callback/thread exceptions, full acquisition tracebacks, and native fault traces when supported by Python faulthandler. They include a NORMAL GUI EXIT marker for an ordinary return from the event loop; operating-system kills may provide no native traceback. Diagnostic files are local and ignored by Git. Run `python diagnose_pyBEHAVIOR_v8.py --check` to test the logger without starting the GUI or hardware.

Compare Simulation sessions with SmartTask off/on, then repeat with Session Overview closed/open. Keep protocol, seed and task settings the same, and exercise entry to NoGo emphasis, return to Balanced protected, and re-entry after its 25 trials. Simulation cannot validate NI drivers or physical output timing. If the GUI vanishes, preserve the latest log from the computer where it happened.

The hardware-free test `test_gonogo_smart_task_integration.py` runs the actual SmartTask, sequence generation and overview drawing methods through 2000 trial updates with the overview present and absent, using a Canvas stub that rejects access from a worker thread. Sequence refreshes from SmartTask now go through the GUI event queue rather than drawing directly in the acquisition thread. This test does not reproduce native Tk or hardware-driver crashes.
