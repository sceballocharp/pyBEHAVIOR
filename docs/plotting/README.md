# Plotting

This document describes live plotting and result visualization in `pyBEHAVIOR_v9.py`.

## Responsibilities

Plotting provides:

- Live signal display for the primary behavior signal.
- Extra task-specific signal traces, such as the Lever camera signal on `ai0` and left/right licks in tAC, tAC pretraining, and lick-triggered DMTS.
- Separate overlay traces for reward output, sound epoch timing, and trial state.
- ITI shading after trial end.
- A results window with recent trial outcomes, rates, conditions, and crossing durations.
- A simple `.bin` viewer through `open_bin()`.

## Threading Contract

Plotting happens on the Tkinter main thread. Acquisition code queues drawing work:

```python
self.plot_queue.put(("plot", (times, values)))  # Optional third item: signal traces.
self.plot_queue.put(("results", None))
self.plot_queue.put(("log", message))
```

`_drain_plot_queue()` consumes those messages on a 50 ms GUI timer. If multiple plot messages are waiting, it keeps only the newest plot payload and discards older plot frames. Log/status messages are still processed, and multiple pending results refreshes are collapsed into one redraw. This prevents the GUI from falling behind and showing delayed live traces.

## Live Plot Data Sources

| Data | State or function |
| --- | --- |
| Primary behavior trace | `time_buffer`, `data_buffer` |
| Lever camera trace | `camera_signal_buffer`, sampled from `ai0` for live plotting |
| Dual-lick task traces | `tac_left_buffer`, `tac_right_buffer` |
| Trigger/reward pulses | `trigger_pulses`, `record_trigger_pulse()` |
| Sound epoch bars | `sound_outputs`, `record_sound_output()` |
| Trial state | `trial_state_intervals`, `get_trial_state_values()` |
| ITI shading | `last_trial_end_time_s`, `next_trial_allowed_time_s` |

## Live Plot Functions

| Function | Role |
| --- | --- |
| `draw_plot(times, values)` | Redraws the live acquisition canvas with full and fast redraw paths. |
| `draw_iti_shading(...)` | Shades the current ITI interval. |
| `draw_trial_state_trace(...)` | Draws trial-state overlay. |
| `draw_trigger_trace(...)` | Draws reward/trigger pulse overlay. |
| `draw_sound_trace(...)` | Draws sound output as a lightweight epoch bar. |
| `draw_since_last_trial_timer(...)` | Shows elapsed time since last trial when idle. |
| `_draw_polyline(...)` | Helper for polyline traces. |

## Axis Model

The live plot uses:

- The left axis for the primary behavior signal.
- The right-side scale for overlay traces.

Relevant GUI fields:

- `Window s`
- `Ymin1`
- `Ymax1`
- `Ymin2`
- `Ymax2`

Overlay traces are rendered into the second y-axis range. This keeps digital-style event traces visually separate from the analog behavior signal.

## Redraw Model

`draw_plot()` uses two redraw levels:

- A full redraw clears the canvas and rebuilds axes, tick labels, legends, scale labels, and dynamic traces.
- A fast redraw deletes only canvas items tagged `plot_dynamic`, then redraws ITI shading, trial state, trigger pulses, sound epoch bars, timer text, and signal traces.

The static canvas elements are refreshed periodically and whenever plot geometry or trace labels change. This reduces canvas work during live acquisition while keeping the moving traces responsive.

DMTS markers show the current response window and reward-period start, including shifts from logged audio onset or LED completion waits. A lick-mode match HIT can deliver a reward during the response window. The reward pulse trace shows output timing.

Short gray ticks show trial triggers. The purple trial-state trace starts at the effective trial start, which follows the first logged sound onset on auditory trials. The green sound bar spans the logged playback onset and waveform duration.

In Classic Go/No-Go (IRFork or Lick) and Passive, enable **Acquisition → Plot SoundCopy** to display the acquired audio monitor waveform in a strip below the live plot. The strip uses the configured SoundCopy input (typically `ai5`) when that channel is acquired. Turning the strip on or off only changes the display.

## ITI Shading

`draw_iti_shading()` uses:

```text
last_trial_end_time_s -> next_trial_allowed_time_s
```

The shaded region marks ITI, not the active trial. It appears only after a trial has ended and while `next_trial_allowed_time_s` is later than `last_trial_end_time_s`.

## Results Window

Functions:

- `open_results_window()`
- `close_results_window()`
- `redraw_results_window()`
- `_draw_recent_trial_strip()`
- `_draw_recent_trial_column()`
- `_draw_condition_panel()`
- `_draw_crossing_duration_panel()`
- `_draw_rate_panel()`

The results window reads `trial_rows` and `dict_across_trials`. It should not mutate behavioral state.

## Event Recording For Plotting

Reward pulses are recorded by:

```python
record_trigger_pulse(pulse_s, start_s=None)
```

Sound outputs are recorded by:

```python
record_sound_output(signal, fs, sound_id=None, start_s=None)
```

Both keep full-session lists for export and windowed lists for plotting. The live plot intentionally draws sound as a green onset-to-offset rectangle instead of a waveform so sound timing remains visible without adding heavy canvas work.

## `.bin` Viewer

`open_bin()` lets the user choose a binary file and plot it using `frec` from the neighboring `parameters.dat`, with the GUI rate as a fallback. It is a viewer path, not part of live acquisition.

## Extension Notes

- Keep all canvas drawing in main-thread functions.
- If adding a new overlay, add both live state recording and rendering.
- If adding a new plot axis or trace class, update legend text and y-axis tick labels together.
- Avoid expensive per-sample work inside `draw_plot()`; it runs repeatedly during acquisition.

## Upcoming trials

Session Overview previews up to 10 planned trials for Classic Go/No-Go and DMTS when the canvas is at least 480 pixels tall. `T` is the next trial to start, followed by `T+1` and later positions. GO and Match are green at y=0. NoGo and NonMatch are blue at y=1. Blanks are marked B. The preview respects sequence wrap and Max trials and includes prepared DMTS trials and queued reminder matches. It reads the plan without advancing the sequence or drawing random numbers. SmartTask and manual regeneration can change future trials.

## Moving performance

The moving-rate panel uses up to 25 completed trials per type. A curve starts at the tenth completed trial of its type. Before then, the legend shows waiting (n/10). At each session trial, the other type carries its previous rate forward. Blanks and unfinished trials are excluded. DMTS uses Match and NonMatch categories. Wrong-choice Match trials count as misses. Go/No-Go SmartTask uses the same per-type moving rates.

The Session Overview header places trial and outcome totals alongside session-wide HIT and CR percentages for Go/No-Go, DMTS, and Lever. The trial total includes completed blanks. The rates use HIT/(HIT+MISS) and CR/(CR+FA), with `--` for a missing denominator.

Recent Go/No-Go outcomes retain the phase recorded when each trial started. Pale orange marks NoGo emphasis and pale purple marks Balanced protected. Both the recent outcomes and moving rates show session trial numbers and dashed phase boundaries. Gray marks the return to ordinary trials.
