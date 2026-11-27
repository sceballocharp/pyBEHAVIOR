"""Load and validate pyBEHAVIOR's NI wiring configuration."""

import json
import re
from pathlib import Path


def load_rig_connections(path):
    path = Path(path)
    try:
        config = json.loads(path.read_text(encoding="utf-8-sig"))
        if not isinstance(config, dict):
            raise ValueError("Expected a JSON object")

        patterns = {
            "device": r"[\w-]+",
            "input_terminal_mode": r"RSE|NRSE|DIFF",
            "ir_fork_input": r"ai\d+",
            "lever_input": r"ai\d+",
            "classic_lick_input": r"ai\d+",
            "left_lick_input": r"ai\d+",
            "right_lick_input": r"ai\d+",
            "sound_copy_input": r"ai\d+",
            "lever_camera_input": r"ai\d+",
            "stim_trigger_input": r"ai\d+",
            "left_reward_output": r"port\d+/line\d+",
            "right_reward_output": r"port\d+/line\d+",
            "light_trigger_output": r"port\d+/line\d+",
            "speaker_output": r"ao\d+",
            "stim_trigger_output": r"(?:ao\d+|port\d+/line\d+)",
        }
        grouped_roles = config.get("input_roles_by_channel")
        if grouped_roles is not None:
            if not isinstance(grouped_roles, dict):
                raise ValueError("input_roles_by_channel must be a JSON object")
            for channel, roles in grouped_roles.items():
                if not re.fullmatch(r"ai\d+", channel) or not isinstance(roles, list) or not roles:
                    raise ValueError(f"Invalid input role list for {channel}")
                for role in roles:
                    if not isinstance(role, str) or role not in patterns or not role.endswith("_input"):
                        raise ValueError(f"Unknown input role {role!r}")
                    if role in config:
                        raise ValueError(f"Input role {role} is assigned more than once")
                    config[role] = channel

        # Older profiles shared the IR fork input with Lever.
        config.setdefault("lever_input", config.get("ir_fork_input"))
        for name, pattern in patterns.items():
            value = config.get(name)
            if not isinstance(value, str) or not re.fullmatch(pattern, value):
                raise ValueError(f"Missing or invalid {name}")

        inputs = config.get("analog_inputs")
        if not isinstance(inputs, list) or not all(
            isinstance(channel, str) and re.fullmatch(r"ai\d+", channel)
            for channel in inputs
        ):
            raise ValueError("analog_inputs must be a list of NI analog input channels")
        if len(inputs) != len(set(inputs)):
            raise ValueError("analog_inputs contains duplicate channels")
        for name in patterns:
            if name.endswith("_input") and config[name] not in inputs:
                raise ValueError(f"{name} must be listed in analog_inputs")
        outputs = [config[name] for name in patterns if name.endswith("_output")]
        if len(outputs) != len(set(outputs)):
            raise ValueError("Output connections must use distinct lines")
        if config["left_lick_input"] == config["right_lick_input"]:
            raise ValueError("Left and right lick inputs must use distinct channels")
    except (OSError, ValueError) as exc:
        raise ValueError(f"Could not load rig connections from {path}: {exc}") from exc
    return config
