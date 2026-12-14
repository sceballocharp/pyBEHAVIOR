"""Experimental v9.1 layout with task controls kept on screen."""

import tkinter as tk
from tkinter import ttk

from gui_validation import ValidatedEntry
from pyBEHAVIOR_v9 import BehaviorAcquisitionApp


class BehaviorAcquisitionAppV91(BehaviorAcquisitionApp):
    app_name = "pyBEHAVIOR_v9.1"

    def update_task_parameter_visibility(self):
        if not hasattr(self, "lever_hold_widgets"):
            return
        if not hasattr(self, "_task_pair_positions"):
            self._blank_entry_text = tk.StringVar(master=self, value="")
            self._inactive_entry_variables = {}
            # Trial Structure rows are shared across tasks in v9.
            trial_rows = (
                (self.reward_go_widgets, self.pavlov_widgets),
                (self.iti_widgets, self.iti_rand_min_widgets),
                (self.iti_rand_max_widgets, self.trial_duration_widgets),
                (self.response_window_widgets, self.reward_delay_widgets),
                (self.sound_delay_widgets, self.delay_widgets),
                (self.punish_no_go_fa_widgets, self.min_lick_count_widgets),
                (self.lick_threshold_widgets, self.hit_threshold_widgets),
                (self.classic_go_sound_widgets, self.classic_nogo_sound_widgets),
                (self.sound_sequence_mode_widgets, self.passive_sound_gap_widgets),
                (self.lever_go_sound_widgets, self.lever_end_sound_widgets),
                (self.lever_go_weight_widgets, self.lever_test_weight_widgets),
                (self.lever_hold_widgets, self.lever_start_debounce_widgets),
                (self.lever_release_window_widgets, self.lever_release_debounce_widgets),
                (self.lever_test_sound_widgets, self.lever_bonus_pulses_widgets),
                (self.tac_left_channel_widgets, self.tac_right_channel_widgets),
                (self.tac_left_threshold_widgets, self.tac_right_threshold_widgets),
                (self.tac_min_lick_count_widgets, self.dmts_fork_grace_widgets),
                (self.sample_sound_widgets, self.test_sound_widgets),
                (self.dmts_misses_widgets, self.dmts_reminders_widgets),
                (self.dmts_sound_ids_widgets,),
            )
            self._task_pair_positions = {
                pair: (row, column * 2)
                for row, pairs in enumerate(trial_rows, start=1)
                for column, pair in enumerate(pairs)
            }
            self._task_pair_positions[self.classic_probe_sound_ids_widgets] = (
                self._task_pair_positions[self.dmts_sound_ids_widgets]
            )
            self._task_control_positions = {
                self.lever_release_check: {"row": 21},
                self.lever_window_check: {"row": 21},
                self.dmts_blank_timeout_check: {"row": 22},
                self.dmts_nonmatch_fa_noise_check: {"row": 23},
                self.no_lick_period_check: {"row": 23},
                self.fa_noise_file_frame: {"row": 24},
                self.dmts_random_nonmatch_check: {"row": 1, "column": 0},
                self.dmts_random_match_check: {"row": 2, "column": 0},
                self.dmts_nonmatch_only_sounds_check: {"row": 3, "column": 0, "sticky": "w"},
            }
        super().update_task_parameter_visibility()
        self.dmts_sound_ids_widgets[1].grid_configure(columnspan=3, sticky="ew")
        self.set_control_available(self.trigger_selector, not self.is_passive_task())
        self.set_task_control_visible(
            self.smart_task_check, not (self.is_lever_task() or self.is_tac_family_task()),
        )

    def set_widget_pair_visible(self, widgets, visible, row, col):
        if widgets == self.dmts_fork_grace_widgets:
            visible = self.is_dmts_task() and not self.is_lick_trigger()
        row, col = self._task_pair_positions.get(widgets, (row, col))
        if widgets in (self.dmts_sound_ids_widgets, self.classic_probe_sound_ids_widgets,
                       self.sequence_values_widgets, self.classic_test_probability_widgets,
                       self.classic_blank_weight_widgets):
            super().set_widget_pair_visible(widgets, visible, row, col)
            return
        super().set_widget_pair_visible(widgets, True, row, col)
        for widget in widgets:
            self.set_control_available(widget, visible)

    def set_task_control_visible(self, widget, visible, **layout):
        layout.update(self._task_control_positions.get(widget, {}))
        widget.grid(**layout)
        controls = widget.winfo_children() if isinstance(widget, ttk.Frame) else (widget,)
        for control in controls:
            self.set_control_available(control, visible)

    def set_control_available(self, control, available):
        validated = isinstance(control, ValidatedEntry)
        widget = control.entry if validated else control
        widget.state(["!disabled" if available else "disabled"])
        if not isinstance(widget, ttk.Entry):
            return

        # Keep the draft and active value connected to validation while the
        # disabled widget displays a separate, empty variable.
        variables = self._inactive_entry_variables
        if not available and widget not in variables:
            variables[widget] = widget.cget("textvariable")
            widget.configure(textvariable=self._blank_entry_text)
        elif available and widget in variables:
            widget.configure(textvariable=variables.pop(widget))
        if validated:
            control.show_error(control.manager.model.errors.get(control.name, ""))


if __name__ == "__main__":
    app = BehaviorAcquisitionAppV91()
    app.protocol("WM_DELETE_WINDOW", app.on_close)
    app.mainloop()
