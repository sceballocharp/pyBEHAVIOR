# Acquisition

This document describes the live acquisition path in `pyBEHAVIOR_v9.py`.

## Responsibilities

The acquisition subsystem:

- Opens NI-DAQ tasks or simulation mode.
- Reads analog samples in chunks.
- Converts raw NI reads into per-channel sample rows.
- Builds session-relative sample times from acquisition rate and sample index.
- Writes continuous binary streams when enabled.
- Sends each chunk to behavior logic and plotting.
- Keeps hardware I/O out of the Tkinter main thread.

## Key Entry Points

| Function | Role |
| --- | --- |
| `start_live()` | Resets runtime state, prepares session folder, opens binary files, initializes NI or simulation mode, loads any required audio, and starts the acquisition thread. |
| `stop_live()` | Finishes active trial when possible, closes tasks/files, optionally saves NWB. |
| `setup_tasks()` | Creates NI analog input and digital reward output tasks. |
| `close_tasks()` | Closes NI tasks defensively. |
| `acquisition_loop()` | Worker-thread loop that reads NI or simulated samples. |
| `normalize_read(raw, count)` | Normalizes NI output into rows of channel values. |
| `simulate_data(count, rate)` | Generates synthetic signal chunks for testing without hardware. |
| `handle_data(times, rows)` | Appends buffers, writes binary streams, invokes trigger logic, queues plot updates. |

## Runtime Flow

```text
Start Live button
  -> start_live()
      -> clear_buffers()
      -> prepare_session_folder()
      -> open_behavior_signal_file()
      -> setup_tasks() or simulation mode
      -> load the task sound bank and/or punishment WAV when required
      -> acquisition_loop() in a worker thread

acquisition_loop()
  -> read NI chunk or simulate chunk
  -> normalize_read()
  -> handle_data()
      -> write continuous binary streams
      -> check_trigger()
      -> queue live plot update
```

## Timing Model

`acq_sample_index` is the source of acquisition time. For a chunk of `count` samples at `rate`, sample times are derived from:

```text
sample_time_s = (acq_sample_index + sample_offset) / rate
```

This makes timing independent of GUI refresh rate and mostly independent of Python scheduling jitter. Behavior rules should use these sample times, not `time.time()` or `perf_counter()`, when deciding trial timing.

## Channels

The GUI `Channels` field is parsed by `parse_channels()`. The default channel string follows the rig convention:

```text
ai6,ai5,ai1,ai0,ai4
```

The current code treats:

- `ai6` as the primary behavior signal for IRFork and Lever tasks.
- `ai0` as the primary behavior signal for classic lick-triggered Go/No-Go.
- `TACLeftChannel` as the primary behavior signal for dual-lick tasks.
- `ai0` as the camera signal during Lever tasks. Lever triggering and reward logic use `ai6`.
- `ai0` and `ai1` as the default left/right lick channels for tAC, tAC pretraining, and lick-triggered DMTS.
- `ai5` as `SoundCopy` when available.
- `ai4` as the recorded stimulus marker. Wire the configured digital stimulus output to `ai4` to capture the approximately 100 ms pulse issued for each task sound or light stimulus.

`handle_data()` uses `get_behavior_signal_channel_name()` and `get_behavior_signal_column()` to select the active behavior signal from the channel list. If the selected channel is missing, the code logs a warning and falls back to the first acquired channel.

For Lever, `handle_data()` also plots the camera signal from `ai0` and writes it to `CameraSignal.bin` when binary recording is enabled. For dual-lick tasks, `handle_data()` fills separate live buffers for `TACLeftChannel` and `TACRightChannel`. These are plotted as independent left/right lick traces so `ai0` and `ai1` can be inspected separately during the task.

Because lick mode uses `ai0`, the `Channels` field should include `ai0` whenever lick-triggered behavior is run. For dual-lick tasks, include both configured channels in `Channels`. The left and right channels must be distinct.

If adding a new channel-dependent feature, keep `normalize_read()`, `handle_data()`, binary writing, live plotting, and NWB export aligned.

## Threading Contract

The acquisition loop runs outside the Tk main thread. It should not directly update widgets or draw canvases. It communicates through:

```python
self.plot_queue.put((kind, payload))
```

Then `_drain_plot_queue()` handles messages on the main thread.

Common queue message kinds:

- `"plot"`: redraw live signal. `_drain_plot_queue()` keeps only the newest pending plot payload if the GUI falls behind.
- `"log"`: append text to output log.
- `"status"`: set status indicator color.
- `"results"`: redraw results window.

## Binary Writing During Acquisition

When `Write BehaviorSignal.bin` is enabled, `open_behavior_signal_file()` opens:

- `BehaviorSignal.bin`
- `SoundCopy.bin`
- `TrialState.bin`
- `LeftLick.bin` and `RightLick.bin` for tAC, tAC pretraining, and lick-triggered DMTS

`handle_data()` writes continuous double-precision samples to those files. `TrialState.bin` is generated from `trial_state_intervals`, not acquired from hardware.

## NWB Export

The exporter writes `nwb.trials` as a PyNWB `TimeIntervals` table and `nwb.acquisition["Parameters"]` as an HDMF `DynamicTable`. The existing HDF5 paths for the trial columns and parameter key/value pairs remain available.

Trial intervals use the logged `trigger_time_s` and `trial_end_s` on the acquisition clock. The task-state end can precede post-trial punishment and the inter-trial interval. Rows without valid intervals are available in `nwb.scratch["TrialsWithoutIntervals"]` when present. The 10 Hz `TrialType` trace remains available for legacy displays. Use the trials table for full-resolution timing.

The exporter checks the NWB schema and reopens the temporary file with PyNWB before publishing it. These exports use core signal types and require no sound extension.

## Extension Notes

- Add new live signal streams in `handle_data()` and close them in `close_behavior_signal_file()`.
- If a new signal needs plotting, also update the plotting scale and legend.
- If a new signal needs NWB export, update `save_nwb()` and its validation.
- Keep acquisition-time decisions based on sample time, not wall-clock GUI time.



## Asynchronous punishment playback

DMTS MISS/FA punishment noise and Lever No release noise use the same dedicated worker in `audio_worker.py`. No Tk variables/widgets are accessed by that worker; its job contains a waveform, sample rate, device name, and simulation flag captured by the caller. The acquisition loop continues reading inputs while the worker owns its NI AO task (or sounddevice stream). The three repetitions remain one contiguous waveform at the configured relative WN gain.

A busy flag prevents a new trial from being prepared while punishment is queued or playing. Completion additionally establishes a session-time boundary: older buffered samples cannot trigger a trial that would overlap playback. Existing ITI and timeout rules still apply. Sample/test and manual sound requests are rejected if punishment is busy, rather than silently delayed. The NI sample/test path and audio worker share a nonblocking output lock. Normal sample/test NI playback runs synchronously.

Worker events are drained by acquisition; standalone Test events are drained on the GUI thread while acquisition is stopped. Software playback-start and end timestamps are saved separately from the requested trial timeline. Completed waveform outputs are recorded at their reported start; cancellation records an estimated partial waveform. These software timestamps are not a hardware measurement; the acquired SoundCopy channel remains the physical timing reference.

Stop/window close requests cancellation and polls asynchronously until acquisition and audio threads have exited. Only then are pending audio events drained, files/tasks closed, history saved and NWB exported. NI audio tasks are stopped, closed, and their AO channel returned to zero by the audio worker. Max trials waits for the final punishment before stopping automatically. Audio errors are logged and request session cleanup; simulated punishment waits without opening hardware.
