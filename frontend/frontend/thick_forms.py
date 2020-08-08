"""StarMap frontend Forms for entering metadata."""

from flask_wtf import FlaskForm
from wtforms import BooleanField, Field, FloatField, IntegerField, SelectField, StringField
from wtforms.validators import DataRequired, Length, NumberRange, Optional, ValidationError
from wtforms.widgets import TextInput


class AcquisitionForm(FlaskForm):
    """Form used for creating a new Acquisitions."""
    acquisition_name = StringField('Acquisition Name', validators=[DataRequired(), Length(max=256)])
    acquisition_done_file = StringField('Acquisition Done File', validators=[DataRequired(), Length(max=2048)])


class StitchForm(FlaskForm):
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
    trim_y = IntegerField('Adjacent-Stitch Trim y-direction', validators=[Optional()])
    trim_z = IntegerField('Adjacent-Stitch Trim z-direction', validators=[Optional()])
    use_gpu = BooleanField('Use GPU for Terastitch', validators=[Optional()])


class RegisterForm(FlaskForm):
    """Form used for creating a new stitch algorithm."""
    register_params_name = StringField('Name', validators=[DataRequired(), Length(max=32)])
    round_base = IntegerField('Base round for registration', validators=[NumberRange(0)])
    stain_base = StringField('Stain to use for registration', validators=[DataRequired()])
    upsample_factor = IntegerField('Upsample factor',
                                   description='Images will be registered to 1/N pixels',
                                   validators=[DataRequired()])
    depth_xy = IntegerField('Maximum XY shift allowed for a chunk', validators=[DataRequired()])


class DetectVolumeForm(FlaskForm):
    """Form used for specifying which image to use for nucelus detection."""
    detect_volume_params_name = StringField('Name', validators=[DataRequired(), Length(max=32)])
    round_base = IntegerField('Base round for nucleus and cell detection', validators=[NumberRange(0)])
    stain_base = StringField('Stain to use for registrnucleus and cell detectionation', validators=[DataRequired()])


class TupleField(Field):
    widget = TextInput()

    def _value(self):
        if self.data:
            return ', '.join(str(d) for d in self.data)
        return ''

    def process_formdata(self, valuelist):
        if valuelist:
            self.data = tuple(int(v) for v in valuelist[0].split(','))


class TupleSize:
    def __init__(self, size):
        self.size = size
        self.size_message = f'Must be length {size}'

    def __call__(self, unused_form, field):
        if not isinstance(field.data, tuple):
            raise ValidationError('Must be a tuple')
        if len(field.data) != self.size:
            raise ValidationError(self.size_message)


class NucleusDetectForm(FlaskForm):
    """Form for specifying heuristic parameters for nucleus detection."""
    nucleus_detect_params_name = StringField('Name', validators=[DataRequired(), Length(max=32)])
    filter_size = TupleField('Preprocessing Median Filter Size',
                             validators=[DataRequired(), TupleSize(3)],
                             description='Comma-separated list of length 3: z, y, x')
    gaussian_sigma = TupleField('Preprocessing Gaussian Filter Sigma',
                                validators=[DataRequired(), TupleSize(3)],
                                description='Comma-separated list of length 3: z, y, x')
    clip_sigma = TupleField('Heurestic Clipping Sigma',
                            validators=[DataRequired(), TupleSize(2)],
                            description='Comma-separated list of length 2: lo, hi')
    hysteresis_sigma = TupleField('Heurestic Lo/Hi Sigma',
                                  validators=[DataRequired(), TupleSize(2)],
                                  description='Comma-separated list of length 2: lo, hi')
    fill_volume = IntegerField('Postprocessing Hole Filling Maximum Volume', validators=[DataRequired()])
    depth = TupleField('# Neighboring Pixels to include in parallel chunking',
                       validators=[DataRequired(), TupleSize(3)],
                       description='Comma-separated list of length 3: z, y, x')


class NucleusSegmentForm(FlaskForm):
    """Form for specifying parameters for nucleus segmentation."""
    nucleus_segment_params_name = StringField('Name', validators=[DataRequired(), Length(max=32)])

    nucleus_segment_algorithm = SelectField(choices=[('cellpose', 'Cellpose'), ('heurestic', 'Heurestic')])
    depth = TupleField('Parallel chunking overlap',
                       validators=[DataRequired(), TupleSize(3)],
                       description='Comma-separated list of length 3: z, y, x')

    segment_filter_size = TupleField('Heurestic - Preprocessing Median Filter Size',
                                     validators=[DataRequired(), TupleSize(3)],
                                     description='Comma-separated list of length 3: z, y, x')
    segment_gaussian_sigma = TupleField('Heurestic - Preprocessing Gaussian Filter Sigma',
                                        validators=[DataRequired(), TupleSize(3)],
                                        description='Comma-separated list of length 3: z, y, x')
    maxima_method = SelectField('Heurestic - Method for maxima detection',
                                choices=[('local_max', 'Local (faster, less accurate)'),
                                         ('region_max', 'Region (slower, more accurate)')])
    maxima_footprint = TupleField('Heurestic - Maxima footprint (ellipse radii)',
                                  validators=[DataRequired(), TupleSize(3)],
                                  description='Comma-separated list of length 3: z, y, x')
    watershed_connectivity = TupleField('Heurestic - Watershed connectivity (ellipse radii)',
                                        validators=[DataRequired(), TupleSize(3)],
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
                           validators=[DataRequired(), TupleSize(3)],
                           description='Comma-separated list of length 3: z, y, x')
    iterations = IntegerField('Number of iterations', validators=[NumberRange(1)])


class AnalyzeForm(FlaskForm):
    """Form for specifying parameters for analysis."""
    analyze_params_name = StringField('Name', validators=[DataRequired(), Length(max=32)])
