"""Tests for cloud_config.py module."""
import numpy as np

import cloud_config

def test_create_shader():
    """Simple test to verify basic functionality."""
    shader = cloud_config.create_shader([(10, 20), (5, 25)])
    assert shader == """
#uicontrol vec3 color0 color(default="red")
#uicontrol float brightness0 slider(min=-1, max=1)
#uicontrol float contrast0 slider(min=-3, max=3, step=0.01)
#uicontrol vec3 color1 color(default="green")
#uicontrol float brightness1 slider(min=-1, max=1)
#uicontrol float contrast1 slider(min=-3, max=3, step=0.01)

void main() {
    float norm0 = (float(getDataValue(0).value) - 10.00) / 10.00;
    float val0 = color0 * (norm0 + brightness0) * exp(contrast0);
    float norm1 = (float(getDataValue(1).value) - 5.00) / 20.00;
    float val1 = color1 * (norm1 + brightness1) * exp(contrast1);

    emitRGB(val0 + val1);
}
"""
