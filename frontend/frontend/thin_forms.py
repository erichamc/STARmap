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


class PreprocessForm(FlaskForm):
    """Form used for creating a new set or preprocessing parameters."""
    preprocess_params_name = StringField('Name', validators=[DataRequired(), Length(max=32)])
    deconv_psf_dirname = StringField('Deconvolution PSF Name', validators=[DataRequired(), Length(max=32)])
    deconv_chunk_xy = IntegerField('Size of Deconvolution Parallel Chunks',
                                   validators=[NumberRange(0)],
                                   description='pixels')
    deconv_depth_psf_multiplier = FloatField(
        'Amount of neighboring chunks (in PSF widths) to include when deconvolving', validators=[NumberRange(0)])
    deconv_iters = IntegerField('Number of Richardson-Lucy Deconvolution Iterations', validators=[NumberRange(1)])

    tophat_selem = TupleField('TopHat footprint (ellipse radii)',
                              validators=[TupleSize(3)],
                              description='Comma-separated list of length 3: z, y, x')
    filter_sigma = TupleField('Post-TopHat Gaussian Filter Sigma',
                              validators=[TupleSize(3)],
                              description='Comma-separated list of length 3: z, y, x')


class NormalizeForm(FlaskForm):
    """Form used for creating a new set of normalization parameters."""
    normalize_params_name = StringField('Name', validators=[DataRequired(), Length(max=32)])
    normalize_channel_base = IntegerField('Base channel against which to normalize other channels',
                                          validators=[NumberRange(0)])


class RegisterForm(FlaskForm):
    """Form used for creating a new set of registration parameters."""
    register_params_name = StringField('Name', validators=[DataRequired(), Length(max=32)])
    register_round_base = IntegerField('Base round against which to register other rounds', validators=[NumberRange(0)])
    register_channel_base = IntegerField('Base channel against which to register other channels',
                                         validators=[NumberRange(0)])
    register_depth = IntegerField('Maximum number of pixels to allow movement',
                                  validators=[TupleSize(3)],
                                  description='Comma-separated list of length 3: z, y, x')
    register_smooth_factor = FloatField('Smoothing factor for registration shifts across image',
                                        validators=[NumberRange(0, 1)],
                                        description='0: straight-line, 1: natural cubic spline')
    register_upsample_factor = IntegerField('Upsampling during registration',
                                            validators=[NumberRange(1)],
                                            description='Images will be registered to within 1/N of a pixel')


class FeaturizeForm(FlaskForm):
    """Form used for creating a new set of featurizing parameters."""
    featurize_params_name = StringField('Name', validators=[DataRequired(), Length(max=32)])
    featurize_round_base = IntegerField('Round in which to perform detection', validators=[NumberRange(0)])
    featurize_depth = TupleField('Maximum number of pixels to use from neighboring chunks',
                                 validators=[TupleSize(3)],
                                 description='Comma-separated list of length 3: z, y, x')
    featurize_minmass = IntegerField('Trackpy minmass param denoting minimum cutoff of dot signal',
                                     validators=[NumberRange(0)])
    featurize_diameter = TupleField('Approximate diameter of dots',
                                    validators=[TupleSize(3)],
                                    description='Comma-separated list of length 3: z, y, x.  Must be odd integers.')
    featurize_separation = TupleField('Minimum separation of dots',
                                      validators=[TupleSize(3)],
                                      description='Comma-separated list of length 3: z, y, x')
    featurize_crop = TupleField('Size of signal region around dot-center',
                                validators=[TupleSize(3)],
                                description='Comma-separated list of length 3: z, y, x')

    def validate_featurize_depth(self, field):
        if field.data[0] != 0:
            raise ValidationError('Featurization depth does not support non-zero z yet.')

    def validate_featurize_diameter(self, field):
        print(field.data)
        for val in field.data:
            if val % 2 != 1:
                raise ValidationError('Approximate diameter sizes must be odd integers.')
