# pyBEHAVIOR v9 functions by GUI role

## Main window and layout

**`__init__`**

**`fit_initial_window`**

**`on_window_resize`**

**`log_window_size`**

**`_build_ui`**

**`build_scrollable_settings`**

**`scroll_settings`**

**`log`**

**`set_status`**

**`on_close`**

## Task settings and validation

**`_file_row`**

**`_validated_entry`**

**`_entry`**

**`sync_classic_sound_ids`**

**`on_task_type_changed`**

**`update_task_parameter_visibility`**

**`set_task_control_visible`**

**`set_widget_pair_visible`**

**`update_behavior_readouts`**

**`update_trial_duration`**

**`select_lever_release_mode`**

**`parse_float`**

**`parse_float_value`**

**`parse_int`**

**`is_lever_task`**

**`is_passive_task`**

**`is_dmts_task`**

**`is_tac_task`**

**`is_tac_pretraining_task`**

**`is_tac_family_task`**

**`is_lick_trigger`**

**`uses_dual_lick_channels`**

**`uses_lever_left_lick_channel`**

**`get_current_trigger_threshold`**

**`get_min_lick_count`**

## Rig connections and signal routing

**`update_valve_mapping_readouts`**

**`choose_ni_script`**

**`reload_ni_connections`**

**`parse_channels`**

**`get_channel_index`**

**`get_behavior_signal_channel_name`**

**`get_camera_signal_channel_name`**

**`get_light_ttl_line`**

**`get_behavior_signal_column`**

**`setup_tasks`**

**`get_ai_terminal_configuration`**

**`close_tasks`**

## Start Live, Stop, and session health

**`update_health_readouts`**

**`get_session_health_state`**

**`start_live`**

**`startup_message`**

**`_start_live_session`**

**`stop_live`**

**`_poll_stop_live`**

**`stop_at_trial_limit`**

## Live acquisition and simulation

**`acquisition_loop`**

**`normalize_read`**

**`simulate_data`**

**`handle_data`**

**`get_soundcopy_column`**

**`get_trial_state_values`**

**`get_row_channel_value`**

## Live plots and Clear

**`clear_buffers`**

**`clear_plot`**

**`_drain_plot_queue`**

**`draw_plot`**

**`draw_soundcopy_strip`**

**`draw_dmts_window_markers`**

**`draw_iti_shading`**

**`draw_since_last_trial_timer`**

**`draw_trial_trigger_ticks`**

**`draw_trial_state_trace`**

**`x_for`**

**`y_for`**

**`draw_trigger_trace`**

**`x_for`**

**`y_for`**

**`draw_sound_trace`**

**`x_for`**

## Camera controls

**`run_camera_script`**

**`check_camera`**

**`watch_camera`**

**`reset_camera_buttons`**

**`get_camera_recording_line`**

**`pulse_camera_ttl`**

**`stop_camera_recording`**

**`disarm_camera`**

**`_poll_camera_disarm`**

## Braincodec tab and light stimuli

**`_build_braincodec_tab`**

**`get_braincodec_session_metadata`**

**`get_braincodec_log_download_dir`**

**`get_braincodec_health_scan_download_dir`**

**`use_braincodec_trials`**

**`parse_trial_stimuli`**

**`make_trial_stimulus`**

**`configure_dmts_light_session`**

**`fail_dmts_light_trial`**

**`prepare_next_dmts_light_trial`**

**`trigger_dmts_light_phase`**

**`extend_dmts_light_timeline`**

**`shift_dmts_timeline`**

**`send_light_trigger_pulse`**

**`pulse_light`**

## Sound files, playback, and punishment noise

**`choose_sound_file`**

**`sequence_has_sound`**

**`session_requires_sound_file`**

**`choose_fa_noise_file`**

**`load_fa_noise`**

**`_ensure_audio_worker`**

**`play_fa_noise`**

**`_process_audio_events`**

**`load_sound_file`**

**`get_sound_by_id`**

**`get_sound_level_gain`**

**`play_loaded_sound`**

**`capture_onset`**

**`record_sound_output`**

**`reset_stim_trigger_output`**

**`digital_stim_trigger`**

**`end_pulse`**

**`play_sound_on_ni`**

## Stimulus generator window

**`open_stim_generator_window`**

**`on_close`**

**`choose_stim_wav_folder`**

**`choose_stim_mat_output`**

**`build_stim_mat_from_wavs`**

**`stim_manifest_path`**

**`write_stim_manifest`**

**`find_wav_files`**

**`stim_wav_sort_key`**

**`prepare_wav_signal_for_mat`**

**`stim_log`**

## Import parameters

**`import_parameters_file`**

**`read_parameters_file`**

**`apply_imported_parameters`**

## Closed Loop Sequence and trial display

**`classify_trial_sound`**

**`classify_light_code`**

**`classify_trial_stimulus`**

**`update_trial_display`**

**`generate_sequence`**

**`ensure_sequence_controls`**

**`_parse_number_list`**

**`update_sequence_display`**

**`shuffled_classic_probe_bag`**

**`consume_next_trial_stimulus`**

**`consume_next_sound_id`**

**`consume_next_dmts_trial_type`**

## Shared trial timing and state

**`check_trigger`**

**`create_trial`**

**`draw_trial_iti_s`**

**`start_active_trial`**

**`start_trial_state_interval`**

**`align_trial_to_stimulus`**

**`end_trial_state_interval`**

**`set_trial_end_time`**

**`get_punish_no_go_fa_s`**

**`apply_trial_timeout`**

**`store_trial_crossing_duration`**

**`get_active_trial_row`**

**`clear_active_trial`**

## Classic Go/No-Go scoring

**`start_classic_trial`**

**`add_active_lick`**

**`add_active_high_interval`**

**`get_active_crossing_total`**

**`get_active_response_sample_time`**

**`is_within_active_response_window`**

**`get_hit_threshold_s`**

**`evaluate_active_trial`**

**`evaluate_active_lick_trial`**

**`finish_active_trial`**

**`finish_active_lick_trial`**

## DMTS scoring and sound selection

**`start_active_dmts_trial`**

**`get_dmts_modality_probabilities`**

**`is_active_dmts_blank`**

**`get_dmts_lick_crossings`**

**`record_dmts_lick_choices`**

**`update_active_dmts_trial`**

**`finish_active_dmts_response`**

**`finish_active_dmts_reward_period`**

**`play_dmts_punishment_noise`**

**`finish_active_dmts_miss`**

**`get_dmts_fork_grace_s`**

**`choose_dmts_trial_sound_ids`**

**`parse_dmts_sound_ids`**

**`finish_active_dmts_timeline`**

**`update_dmts_lapse_state`**

## Lever hold and release

**`check_lever_trigger_sample`**

**`choose_lever_trial`**

**`start_active_lever_trial`**

**`get_lever_hold_time_s`**

**`get_lever_release_debounce_s`**

**`get_lever_start_debounce_s`**

**`is_lever_release_success`**

**`get_lever_release_window_s`**

**`is_lever_bonus_release`**

**`play_next_lever_sound`**

**`evaluate_active_lever_trial`**

**`finish_active_lever_trial`**

## Passive playback and lick tracking

**`track_passive_lick_onsets`**

**`validate_passive_session`**

**`check_passive_sample`**

**`queue_passive_sound`**

**`start_passive_sound`**

**`complete_passive_sound`**

**`finish_passive_trial`**

## Two-alternative choice and pretraining

**`start_tac_trial`**

**`start_active_tac_trial`**

**`get_tac_min_lick_count`**

**`get_tac_left_channel_name`**

**`get_tac_right_channel_name`**

**`get_tac_left_threshold`**

**`get_tac_right_threshold`**

**`get_tac_side_for_sound`**

**`check_tac_pretraining_sample`**

**`finish_tac_pretraining_sequence`**

**`check_tac_sample`**

**`add_active_tac_lick`**

**`get_tac_correct_side`**

**`evaluate_active_tac_trial`**

**`finish_active_tac_trial`**

## Reward delivery and manual valve controls

**`maybe_send_go_reward`**

**`send_reward_pulses`**

**`get_classic_go_reward_delay_s`**

**`get_reward_output_side`**

**`schedule_pending_go_reward`**

**`process_pending_go_reward`**

**`get_pavlov_probability`**

**`maybe_send_pavlov_reward`**

**`get_reward_pulse_s`**

**`send_output_pulse`**

**`toggle_reward_train`**

**`start_reward_train`**

**`run_reward_train_step`**

**`finish_reward_train`**

**`cancel_reward_train`**

**`update_reward_train_buttons`**

**`record_trigger_pulse`**

## SmartTask and performance feedback

**`prepare_smart_task_trial`**

**`update_smart_task`**

**`update_gonogo_smart_task`**

**`get_match_go_hit_rate`**

**`update_hit_performance_background`**

**`collect`**

## Session Overview and results panels

**`open_results_window`**

**`close_results_window`**

**`update_probe_results`**

**`redraw_results_window`**

**`get_upcoming_gonogo_trials`**

**`get_upcoming_dmts_trials`**

**`_draw_upcoming_trials`**

**`_draw_smart_task_shading`**

**`_draw_trial_number_ticks`**

**`_draw_smart_task_boundaries`**

**`_draw_recent_trial_strip`**

**`_draw_recent_trial_column`**

**`_draw_condition_panel`**

**`sort_key`**

**`_draw_crossing_duration_panel`**

**`group_sort_key`**

**`_draw_passive_lick_panel`**

**`_draw_rate_panel`**

**`_draw_polyline`**

## Session files, logs, and history

**`begin_session_history`**

**`update_session_history`**

**`get_project_folder_name`**

**`get_project_folder`**

**`build_session_folder_path`**

**`ensure_session_folder`**

**`prepare_session_folder`**

**`open_behavior_signal_file`**

**`close_behavior_signal_file`**

**`get_current_parameters`**

**`write_parameters_dat`**

**`write_trial_log`**

**`write_csv`**

**`get_parameter_block_label`**

**`write_parameters_csv`**

## Open BIN and Save NWB

**`open_bin`**

**`read_rate_from_parameters`**

**`save_nwb_placeholder`**

**`save_nwb`**

**`safe_filename_component`**

**`add_nwb_contract_tables`**

**`nwb_optional_trial_time`**

**`add_nwb_trial_columns`**

**`add`**

**`build_nwb_contract_parameters`**

**`validate_nwb_contract_hdf5`**

**`decode_hdf5_string`**

**`nwb_contract_trial_type`**

**`nwb_contract_hmcf`**

**`get_behavior_signal_binary_path`**

**`read_binary_double_trace`**

**`get_optional_binary_trace`**

**`build_trigger_trace`**

**`build_contract_sound_epochs`**

**`get_recorded_soundcopy_trace`**

**`get_nwb_contract_trial_rows`**

**`nwb_contract_trial_anchor_s`**

**`build_contract_sound_traces`**

**`build_contract_trial_type_trace`**
