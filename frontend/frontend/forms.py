"""StarMap frontend Forms for entering metadata."""

from flask_wtf import FlaskForm
from wtforms import BooleanField, IntegerField, SelectField, StringField
from wtforms.validators import DataRequired, Length, NumberRange, Optional


class AcquisitionForm(FlaskForm):
    """Form used for creating a new Acquisitions."""
    acquisition_name = StringField('Acquisition Name', validators=[DataRequired(), Length(max=256)])
    acquisition_path = StringField('Acquisition Location', validators=[DataRequired(), Length(max=2048)])


class StitchParamsForm(FlaskForm):
    """Form used for creating a new stitch algorithm."""
    stitch_params_name = StringField('Name', validators=[DataRequired(), Length(max=32)])
    algorithm = SelectField('Algorithm',
                            validators=[DataRequired()],
                            choices=[('terastitch', 'Terastitcher'),
                                     ('adjacent', 'Stitch Tiles Adjacent w/ Optional Trim'),
                                     ('single_fov', 'Extract single FOV')])
    fov = IntegerField('Single-fov FOV', validators=[Optional(), NumberRange(0)])
    stitch_channel = StringField('Stitch Channel', validators=[Optional()], filters=[lambda x: x or None])
    trim_x = IntegerField('Adjacent-Stitch Trim x-direction', validators=[Optional()])
    trim_y = IntegerField('Adjacent-Stitch Trim x-direction', validators=[Optional()])
    trim_z = IntegerField('Adjacent-Stitch Trim x-direction', validators=[Optional()])
    use_gpu = BooleanField('Use GPU for Terastitch', validators=[Optional()])


class RegisterParamsForm(FlaskForm):
    """Form used for creating a new stitch algorithm."""
    register_params_name = StringField('Name', validators=[DataRequired(), Length(max=32)])
    round_base = IntegerField('Base round for registration', validators=[NumberRange(0)])
    stain_base = StringField('Stain to use for registration', validators=[DataRequired()])
    upsample_factor = IntegerField('Upsample factor',
                                   description='Images will be registered to 1/N pixels',
                                   validators=[DataRequired()])
    depth_xy = IntegerField('Maximum XY shift allowed for a chunk', validators=[DataRequired()])
