"""Front-end forms for entering metadata shared between thin and thick section."""

from flask_wtf import FlaskForm
from wtforms import BooleanField, IntegerField, SelectField, StringField
from wtforms.validators import DataRequired, Length, NumberRange, Optional

from form_utils import TupleField, TupleSize

NAME_MAX_LEN = 30
PATH_MAX_LEN = 2000
STRING_MAX_LEN = 200


class JobForm(FlaskForm):
    """Form used for deleting DataJoint Jobs."""
    all_jobs = BooleanField('Delete all Jobs', description='If not set, only delete error jobs')


class AcquisitionForm(FlaskForm):
    """Form used for creating a new Acquisitions."""
    acquisition_name = StringField('Acquisition Name', validators=[DataRequired(), Length(max=STRING_MAX_LEN)])
    acquisition_done_file = StringField('Acquisition Done File', validators=[DataRequired(), Length(max=PATH_MAX_LEN)])


class AcquisitionRoundPrefixForm(FlaskForm):
    """Form use for adding a new acquisition round with it prefix."""
    acquisition_round = SelectField('Acquisiton Round', validators=[DataRequired()])
    acquisition_round_prefix = StringField('Acquisition Round Prefix',
                                           validators=[DataRequired(), Length(max=STRING_MAX_LEN)])


class StitchForm(FlaskForm):
    """Form used to specify how to stitch fields-of-view together."""
    stitch_params_name = StringField('Params Name', validators=[DataRequired(), Length(max=NAME_MAX_LEN)])
    algorithm = SelectField('Stitching algorithm',
                            choices=[('terastitch', 'Terastitcher'), ('adjacent', 'Adjacent'),
                                     ('single_fov', 'Single Field of View')])
    chunks = TupleField('[All] Chunk-size of final output data',
                        validators=[TupleSize(3)],
                        description='Comma-separated list of length 3: z, y, x',
                        default=(512, 512, 512))
    # TODO: Make this the stain?  Allow it to be different per round?
    stitch_channel = IntegerField('[Terastitch] Channel to use for stitching', validators=[Optional(), NumberRange(0)])
    num_threads = IntegerField('[Terastitcher] Number of threads', validators=[Optional()])
    use_gpu = BooleanField('[Terastitcher] Use GPU', validators=[Optional()])
    # TODO: Allow trim to be a tuple of tuples to specify min/max on each tile.
    trim = TupleField('[Adjacent] Size pixels to make each field of view ',
                      validators=[Optional(), TupleSize(3)],
                      description='Comma-separated list of length 3: z, y, x')
    #    layout = TextField('[Adjacent] Layout of Fields of View ',
    #                       description='3-d array, e.g., [[[1,2],[3,4]]]',
    #                       validators=[Optional()])  # TODO: validate
    fov = IntegerField('[Single Field of View] Field of View', validators=[Optional()])


class SpecificationForm(FlaskForm):
    specification_params_name = StringField('Specification Name', validators=[DataRequired(), Length(max=NAME_MAX_LEN)])


class ProcessingForm(FlaskForm):
    acquisition_name = SelectField('Acquisition Name', validators=[DataRequired()])
    specification_params_name = SelectField('Specification Name', validators=[DataRequired()])
