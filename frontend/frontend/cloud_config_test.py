"""Tests for cloud_config.py module."""

import cloud_config


def test_create_shader():
    """Simple test to verify basic functionality."""
    shader = cloud_config.create_shader([(10, 20), (5, 25)], dtype_name='uint8', colors=['red', 'green'])
    assert shader == """
#uicontrol vec3 color0 color(default="red")
#uicontrol float brightness0 slider(default=0, min=-1, max=1, step=0.05)
#uicontrol float contrast0 slider(default=1.5, min=-5, max=5, step=0.1)
#uicontrol vec3 color1 color(default="green")
#uicontrol float brightness1 slider(default=0, min=-1, max=1, step=0.05)
#uicontrol float contrast1 slider(default=1.5, min=-5, max=5, step=0.1)

void main() {
  vec3 zeros = vec3(0., 0., 0.);
  float norm0 = (float(getDataValue(0).value) - 10.00) / 10.00;
  vec3 val0 = color0 * (norm0 + brightness0) * exp(contrast0);
  val0 = max(val0, zeros);
  float norm1 = (float(getDataValue(1).value) - 5.00) / 20.00;
  vec3 val1 = color1 * (norm1 + brightness1) * exp(contrast1);
  val1 = max(val1, zeros);

  emitRGB(val0 + val1);
}
"""
