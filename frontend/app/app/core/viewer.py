"""Module to produce Neuromancer cloud viewer configurations for StarMap Cloud Volumes."""
import math

import neuroglancer as ng
import numpy as np

# Default colors for the first 6 channels of an image.
COLORS = ["red", "green", "blue", "yellow", "cyan", "magenta"]


class ViewerError(Exception):
    """Error occurred when creating viewer information."""


def viewer_state(data_paths):
    """Creates a neuroglancer ViewerState object for viewing a stage of a StarMap dataset."""
    num_paths = len(data_paths)
    num_rows = int(math.sqrt(num_paths))
    num_cols = math.ceil(num_paths / num_rows)

    state = ng.ViewerState()
    state.layout = ng.column_layout(
        [ng.row_layout(children=[]) for _ in range(num_rows)]
    )

    for idx, (name, path, channel_names, hist) in enumerate(data_paths):
        path_cv = f"precomputed://{path}"
        if hist is not None:
            shader = round_details(hist, channel_names)
            state.layers[name] = ng.ImageLayer(source=path_cv, shader=shader)
        else:
            state.layers[name] = ng.SegmentationLayer(source=path_cv)

        row = idx // num_cols
        layers = [name]
        state.layout.children[row].children.append(
            ng.LayerGroupViewer(layers=layers, layout="xy")
        )

    return state


def round_details(hist, channel_names):
    """Create fragment shader code for rendering images in cloud viewer.

    See:
    https://github.com/google/neuroglancer/blob/master/src/neuroglancer/sliceview/image_layer_rendering.md
    """
    cumsum = np.cumsum(hist, axis=1).T / np.sum(hist, axis=1)
    bins = np.arange(65536 + 1)  # +1 for upper edge of bin

    def get_quantile(quantile):
        bin_q = np.apply_along_axis(
            lambda x: np.searchsorted(x, quantile), axis=0, arr=cumsum
        )
        return bins[bin_q]

    #range_min = get_quantile(0.9)
    range_max = get_quantile(0.99)
    range_min = np.zeros_like(range_max)
    range_max = np.maximum(range_max, range_min + 15)

    window_max = get_quantile(0.995)
    window_min = get_quantile(0.001)
    window_max = np.maximum(window_max, window_min + 100)

    ranges = [list(r) for r in zip(range_min, range_max)]
    windows = [list(w) for w in zip(window_min, window_max)]

    shader = create_shader(ranges, windows, channel_names)
    return shader


def create_shader(ranges, windows, names):
    assert len(ranges) == len(windows)
    assert len(ranges) == len(names)

    controls = []
    calculations = ["vec3 value = vec3(0., 0., 0.);"]

    # Only display as many channels as there are colors
    num_channels = min(len(COLORS), len(ranges))
    for chan in range(num_channels):
        name = names[chan]
        # Upstream code may use different designations for no-encoding. <sigh>
        if not name or name == "null" or name.startswith("empty"):
            continue
        rng = list(ranges[chan])
        window = list(windows[chan])
        controls.extend(
            [
                f"#uicontrol bool onoff_{name} checkbox(default=true)",
                f'#uicontrol vec3 color_{name} color(default="{COLORS[chan]}")',
                f"#uicontrol invlerp norm_{name}(range={rng}, window={window}, channel={chan})",
            ]
        )
        calculations.append(
            f"value += float(onoff_{name}) * color_{name} * norm_{name}();"
        )

    controls = "\n".join(controls)
    calculations = "\n  ".join(calculations)

    shader = f"""
{controls}

void main() {{
  {calculations}

  emitRGB(value);
}}
"""
    return shader
