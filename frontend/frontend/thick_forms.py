"""StarMap frontend Forms for entering metadata."""

from flask_wtf import FlaskForm
from wtforms import BooleanField, FloatField, IntegerField, SelectField, StringField
from wtforms.validators import DataRequired, Length, NumberRange, Optional, ValidationError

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
                                     ('single_fov', 'Single FOB: extract one FOV')])
    chunks = TupleField('Output chunk size',
                        validators=[TupleSize(3)],
                        description='Comma-separated list of length 3: z, y, x')
    stitch_channel = StringField('Stitch Channel [Terastitcher]',
                                 validators=[Optional()],
                                 filters=[lambda x: x or None])
    use_gpu = BooleanField('Use GPU [Terastitch]', validators=[Optional()])
    trim = TupleField('FOV size [Adjacent]',
                      validators=[Optional(), TupleSize(3)],
                      description='Comma-separated list of length 3: z, y, x')
    fov = IntegerField('FOV # [Single FOV]', validators=[Optional(), NumberRange(0)])


class RegisterForm(FlaskForm):
    """Form used for creating a new stitch algorithm."""
    register_params_name = StringField('Name', validators=[DataRequired(), Length(max=32)])
    round_base = IntegerField('Base round for registration', validators=[NumberRange(0)])
    stain_base = StringField('Stain to use for registration', validators=[DataRequired()])
    upsample_factor = IntegerField('Upsample factor',
                                   description='Images will be registered to 1/N pixels',
                                   validators=[DataRequired()])
    depth = TupleField('# Neighboring Pixels to include in parallel chunking',
                       validators=[TupleSize(3)],
                       description='Comma-separated list of length 3: z, y, x')

    def validate_depth(self, field):
        if field.data[0] != 0:
            raise ValidationError('Registration depth does not support non-zero z yet.')


class DetectVolumeForm(FlaskForm):
    """Form used for specifying which image to use for nucelus detection."""
    detect_volume_params_name = StringField('Name', validators=[DataRequired(), Length(max=32)])
    round_base = IntegerField('Base round for nucleus and cell detection', validators=[NumberRange(0)])
    stain_base = StringField('Stain to use for registrnucleus and cell detectionation', validators=[DataRequired()])


class NucleusDetectForm(FlaskForm):
    """Form for specifying heuristic parameters for nucleus detection."""
    nucleus_detect_params_name = StringField('Name', validators=[DataRequired(), Length(max=32)])
    filter_size = TupleField('Preprocessing Median Filter Size',
                             validators=[TupleSize(3)],
                             description='Comma-separated list of length 3: z, y, x')
    gaussian_sigma = TupleField('Preprocessing Gaussian Filter Sigma',
                                validators=[TupleSize(3)],
                                description='Comma-separated list of length 3: z, y, x')
    clip_sigma = TupleField('Heurestic Clipping Sigma',
                            validators=[TupleSize(2)],
                            description='Comma-separated list of length 2: lo, hi')
    hysteresis_sigma = TupleField('Heurestic Lo/Hi Sigma',
                                  validators=[TupleSize(2)],
                                  description='Comma-separated list of length 2: lo, hi')
    fill_volume = IntegerField('Postprocessing Hole Filling Maximum Volume', validators=[DataRequired()])
    depth = TupleField('# Neighboring Pixels to include in parallel chunking',
                       validators=[TupleSize(3)],
                       description='Comma-separated list of length 3: z, y, x')


class NucleusSegmentForm(FlaskForm):
    """Form for specifying parameters for nucleus segmentation."""
    nucleus_segment_params_name = StringField('Name', validators=[DataRequired(), Length(max=32)])

    nucleus_segment_algorithm = SelectField(choices=[('cellpose', 'Cellpose'), ('heurestic', 'Heurestic')])
    depth = TupleField('Parallel chunking overlap',
                       validators=[DataRequired(), TupleSize(3)],
                       description='Comma-separated list of length 3: z, y, x')

    segment_filter_size = TupleField('Heurestic - Preprocessing Median Filter Size',
                                     validators=[TupleSize(3)],
                                     description='Comma-separated list of length 3: z, y, x')
    segment_gaussian_sigma = TupleField('Heurestic - Preprocessing Gaussian Filter Sigma',
                                        validators=[TupleSize(3)],
                                        description='Comma-separated list of length 3: z, y, x')
    maxima_method = SelectField('Heurestic - Method for maxima detection',
                                choices=[('local_max', 'Local (faster, less accurate)'),
                                         ('region_max', 'Region (slower, more accurate)')])
    maxima_footprint = TupleField('Heurestic - Maxima footprint (ellipse radii)',
                                  validators=[TupleSize(3)],
                                  description='Comma-separated list of length 3: z, y, x')
    watershed_connectivity = TupleField('Heurestic - Watershed connectivity (ellipse radii)',
                                        validators=[TupleSize(3)],
                                        description='Comma-separated list of length 3: z, y, x')
    watershed_metric = SelectField('Heurestic - Watershed Metric',
                                   choices=[('data', 'Raw data values'), ('distance', 'Distance from boundary')])

    model_type = SelectField('Cellpose - model type', choices=[('cyto', 'Cytoplasm'), ('nuclei', 'Nucleus')])
    gpu = BooleanField('Cellpose - GPU acceleration', default=True)
    net_avg = BooleanField('Cellpose - multi-model averaging', default=True)
    tile = BooleanField('Cellpose - Use tile-averaging', default=True)
    cellprob_threshold = FloatField('Cellpose - cell probability threshold')


class CellBodySegmentForm(FlaskForm):
    """Form for specifying parameters for cell body segmentation."""
    cell_body_segment_params_name = StringField('Name', validators=[DataRequired(), Length(max=32)])
    footprint = TupleField('Footprint for iterative expansion (ellipse radii)',
                           validators=[TupleSize(3)],
                           description='Comma-separated list of length 3: z, y, x')
    iterations = IntegerField('Number of iterations', validators=[NumberRange(1)])


class AnalyzeForm(FlaskForm):
    """Form for specifying parameters for analysis."""
    analyze_params_name = StringField('Name', validators=[DataRequired(), Length(max=32)])
