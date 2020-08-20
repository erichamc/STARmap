"""Front-end forms for entering metadata shared between thin and thick section."""

from flask_wtf import FlaskForm
from wtforms import BooleanField, IntegerField, SelectField, StringField
from wtforms.validators import DataRequired, Length, NumberRange, Optional
from form_utils import TupleField, TupleSize


class AcquisitionForm(FlaskForm):
    """Form used for creating a new Acquisitions."""
    acquisition_name = StringField('Acquisition Name', validators=[DataRequired(), Length(max=256)])
    acquisition_done_file = StringField('Acquisition Done File', validators=[DataRequired(), Length(max=2048)])


class StitchForm(FlaskForm):
    """Form used for creating a new stitch algorithm."""
    stitch_params_name = StringField('Name', validators=[DataRequired(), Length(max=32)])
    algorithm = SelectField('Algorithm',
                            validators=[DataRequired()],
                            choices=[('terastitch', 'Terastitcher'), ('adjacent', 'Adjacent: concatenate tiles'),
                                     ('single_fov', 'Single FOV')])
    chunks = TupleField('Output chunk size',
                        validators=[TupleSize(3)],
                        description='Comma-separated list of length 3: z, y, x')
    stitch_channel = StringField('Stitch Channel [Terastitcher]',
                                 validators=[Optional()],
                                 filters=[lambda x: x or None])
    num_threads = IntegerField('Number of threads [Terastitcher]', validators=[Optional()])
    use_gpu = BooleanField('Use GPU [Terastitch]', validators=[Optional()])
    trim = TupleField('FOV size [Adjacent]',
                      validators=[Optional(), TupleSize(3)],
                      description='Comma-separated list of length 3: z, y, x')
    fov = IntegerField('FOV # [Single FOV]', validators=[Optional(), NumberRange(0)])
