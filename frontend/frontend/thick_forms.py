"""StarMap frontend Forms for entering metadata."""

from flask_wtf import FlaskForm
from wtforms import BooleanField, Field, FloatField, IntegerField, SelectField, StringField, TextField
from wtforms.validators import DataRequired, Length, NumberRange, Optional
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


class TupleOrInt(Field):
    widget = TextInput()

    def _value(self):
        if self.data:
            print(type(self.data))
            return self.data
        return ''

    def process_formdata(self, valuelist):
        result = valuelist
        if valuelist:
            result = tuple(int(v) for v in valuelist[0].split(','))
            if len(result) == 1:
                result = result[0]
        self.data = result


class NucleusDetectForm(FlaskForm):
    """Form for specifying heuristic parameters for nucleus detection."""
    nucleus_detect_params_name = StringField('Name', validators=[DataRequired(), Length(max=32)])
    filter_size = TupleOrInt('Preprocessing Median Filter Size', validators=[DataRequired()])
    gaussian_sigma = TupleOrInt('Preprocessing Gaussian Filter Sigma', validators=[DataRequired()])
    clip_sigma = TupleOrInt('Heurestic Clipping Sigma', validators=[DataRequired()])
    hysteresis_sigma = TupleOrInt('Heurestic Lo/Hi Sigma', validators=[DataRequired()])
    fill_volume = IntegerField('Postprocessing Hole Filling Maximum Volume', validators=[DataRequired()])
    depth = TupleOrInt('# Neighboring Pixels to include in parallel chunking', validators=[DataRequired()])


class NucleusSegmentForm(FlaskForm):
    """Form for specifying parameters for nucleus segmentation."""
    nucleus_segment_params_name = StringField('Name', validators=[DataRequired(), Length(max=32)])
    segment_filter_size = TupleOrInt()
    segment_gaussian_sigma = TupleOrInt()
    maxima_method = SelectField()
    maxima_footprint = TextField()
    watershed_connectivity = TextField()
    watershed_metric = SelectField()

    model_type = SelectField()
    depth = TupleOrInt()
    gpu = SelectField()
    net_avg = SelectField()
    tile = SelectField()
    cellprob_threshold = FloatField()
    nucleus_segment_algorithm = SelectField()


class CellBodySegmentForm(FlaskForm):
    """Form for specifying parameters for cell body segmentation."""
    cell_body_segment_params_name = StringField('Name', validators=[DataRequired(), Length(max=32)])
    footprint = TextField()
    iterations = IntegerField()


class AnalyzeForm(FlaskForm):
    """Form for specifying parameters for analysis."""
    analyze_params_name = StringField('Name', validators=[DataRequired(), Length(max=32)])
