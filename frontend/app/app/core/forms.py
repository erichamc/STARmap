"""Forms for entering metadata for StarMap pipeline."""

from flask_wtf import FlaskForm
from wtforms import BooleanField, FloatField, IntegerField, SelectField, StringField
from wtforms.validators import DataRequired, Length, NumberRange, Optional, ValidationError

from app.core.form_utils import IntTupleField, StringTupleField, TupleSize

NAME_MAX_LEN = 30
PATH_MAX_LEN = 2000
STRING_MAX_LEN = 200


class TiffStackForm(FlaskForm):
    """Form used to specify how to create initial tiff stacks."""
    tiff_stack_params_name = StringField('Name', validators=[DataRequired(), Length(max=NAME_MAX_LEN)])
    color_correction_version = IntegerField('Color Correction Version',
                                            validators=[DataRequired()],
                                            default=0,
                                            description='Version 0 is only current option')
    tiff_stack_pixel_rescale_xy = FloatField('Pixel x-y resize factor',
                                             validators=[Optional(), NumberRange(1)],
                                             description='Optional.  Must be > 1')
    tiff_stack_pixel_step_z = IntegerField('Pixel z-step',
                                           validators=[Optional(), NumberRange(1)],
                                           description='Optional.  Must be > 1')
    tiff_stack_fovs = IntTupleField('Optionally stack only a subet of FOVs',
                                    description='Leave empty to stack all FOVs')


class PreprocessForm(FlaskForm):
    """Form used to specify initial preprocessing via background subtraction and deconvolution."""
    preprocess_params_name = StringField('Params Name', validators=[DataRequired(), Length(max=NAME_MAX_LEN)])
    preprocess_psf_dirname = StringField('Directory of PSF in xarray-zarr format',
                                         validators=[DataRequired(), Length(max=PATH_MAX_LEN)])
    preprocess_depth_psf_multiplier = FloatField(
        'Multiplier (# of PSF diameters) to extend chunk edges during deconvolution', validators=[DataRequired()])
    preprocess_deconv_iters = IntegerField('Number of Richardson-Lucy deconvolution iterations to perform',
                                           validators=[DataRequired()])
    preprocess_bg_subtract = FloatField('Value to subtract from all pixels prior to deconvolution',
                                        validators=[DataRequired()])
    preprocess_skip_deconv_encodings = StringTupleField(
        'Encodings for which to skip deconv',
        description='Comma-separated.  Can use quoting if comma in encoding name.')


class RegisterStainForm(FlaskForm):
    """Form used for stain rounds alignment."""
    register_stain_params_name = StringField('Params Name', validators=[DataRequired(), Length(max=NAME_MAX_LEN)])
    register_stain_round_base = IntegerField('Base round for registration', validators=[NumberRange(0)])
    register_stain_base = StringField('Stain to use for registration', validators=[DataRequired()])
    register_stain_upsample_factor = IntegerField('Factor to upsample',
                                                  description='Images will be registered to 1/N pixels',
                                                  validators=[DataRequired()],
                                                  default=1)


class RegisterCombForm(FlaskForm):
    """Form used for combinatorial rounds alignment."""
    register_comb_params_name = StringField('Params Name', validators=[DataRequired(), Length(max=NAME_MAX_LEN)])
    register_comb_channel_base = IntegerField('Base channel for registration', validators=[NumberRange(0)])
    register_comb_upsample_factor = IntegerField('Factor to upsample',
                                                 description='Images will be registered to 1/N pixels',
                                                 validators=[DataRequired()],
                                                 default=1)


class RegisterFullForm(FlaskForm):
    """Form used final registration of all rounds."""
    register_full_params_name = StringField('Params Name', validators=[DataRequired(), Length(max=NAME_MAX_LEN)])
    register_full_smoothing_factor = FloatField(
        'Smoothing for registration shifts across image (optional)',
        description='Between 0 and 1: 0 is linear fit, 1 is spline (None is no smoothing)',
        validators=[Optional()])


class RegisterShiftForm(FlaskForm):
    """Form used for applying registration shifts to data."""
    register_shift_params_name = StringField('Params Name', validators=[DataRequired(), Length(max=NAME_MAX_LEN)])
    register_shift_depth = IntTupleField('# Neighboring Pixels to include in parallel chunking',
                                         validators=[TupleSize(3)],
                                         description='Comma-separated list of length 3: z, y, x')
    register_shift_interpolation_order = IntegerField('Interpolation order when shifting images',
                                                      validators=[NumberRange(0, 5)],
                                                      default=3)

    def validate_depth(self, field):
        if field.data[0] != 0:
            raise ValidationError('Registration depth does not support non-zero z yet')


class FeaturizeSparseForm(FlaskForm):
    """Form for detecting sparse features."""
    featurize_sparse_params_name = StringField('Params Name', validators=[DataRequired(), Length(max=NAME_MAX_LEN)])
    featurize_sparse_minmass = IntegerField('Trackpy minmass param denoting minimum cutoff of dot signal',
                                            validators=[NumberRange(0)])
    featurize_sparse_diameter_nm = IntegerField('Approximate diameter of dots (nm)', validators=[NumberRange(0)])
    featurize_sparse_separation_nm = IntegerField('Minimum separation of dots (nm)', validators=[NumberRange(0)])
    featurize_sparse_crop_nm = IntegerField('Width of signal region around dot-center (nm)',
                                            validators=[NumberRange(0)])


class NormalizeForm(FlaskForm):
    """Form used for creating a new set of normalization parameters."""
    normalize_params_name = StringField('Name', validators=[DataRequired(), Length(max=32)])
    normalize_channel_base = IntegerField('Base channel against which to normalize other channels',
                                          validators=[NumberRange(0)])


class FeaturizeForm(FlaskForm):
    """Form used for creating a new set of featurizing parameters."""
    featurize_params_name = StringField('Name', validators=[DataRequired(), Length(max=32)])
    featurize_minmass = IntegerField('Trackpy minmass param denoting minimum cutoff of dot signal',
                                     validators=[NumberRange(0)])
    featurize_diameter_nm = IntegerField('Approximate diameter of dots (nm)', validators=[NumberRange(0)])
    featurize_separation_nm = IntegerField('Minimum separation of dots (nm)', validators=[NumberRange(0)])
    featurize_crop_nm = IntegerField('Width of signal region around dot-center (nm)', validators=[NumberRange(0)])
    featurize_confidence_threshold = FloatField('Dot calling confidence threshold',
                                                validators=[DataRequired(), NumberRange(0)],
                                                default=5)


class NucleusSegmentForm(FlaskForm):
    """Form for specifying how to run cellpose to segment nuclei."""
    nucleus_segment_params_name = StringField('Params Name', validators=[DataRequired(), Length(max=NAME_MAX_LEN)])
    nucleus_round_base = IntegerField('Round to use for nucleus detection', validators=[NumberRange(0)])
    nucleus_stain_base = StringField('Stain to use for nucleus detection',
                                     validators=[DataRequired(), Length(max=STRING_MAX_LEN)])
    model_type = SelectField('Cellpose model type',
                             choices=[('cyto', 'Cytoplasm'), ('nuclei', 'Nuclear')],
                             description='Cytoplasm is often good for nuclei',
                             default='cyto')
    diameter_um = FloatField('Approximate diameter of nuclei (microns)', validators=[NumberRange(0)], default=10)
    gpu = BooleanField('Use GPU', validators=[Optional()], default=True)
    net_avg = BooleanField('Average 4 independent models for final result', validators=[Optional()], default=True)
    augment = BooleanField('Augment training by rotating images', validators=[Optional()], default=True)
    cellprob_threshold = FloatField('Threshold for keeping a cell',
                                    description='Distibution is roughly -6 to 6, centered at zero',
                                    validators=[Optional(), NumberRange(-6, 6)],
                                    default=0)
    filter_sigma_nm = IntegerField('Gaussian filter size for pre-segmentation smoothing (nm)',
                                   validators=[Optional(), NumberRange(0)],
                                   description='Leave empty for no pre-filtering')


class CellSegmentForm(FlaskForm):
    """Form for specifying how to run cellpose to segment nuclei."""
    cell_segment_params_name = StringField('Params Name', validators=[DataRequired(), Length(max=NAME_MAX_LEN)])
    cell_round_base = IntegerField('Round to use for cell detection', validators=[NumberRange(0)])
    cell_stain_base = StringField('Stain to use for cell detection',
                                  validators=[DataRequired(), Length(max=STRING_MAX_LEN)])
    nucleus_round_base = IntegerField('Round to use for nucleus stain', validators=[NumberRange(0)])
    nucleus_stain_base = StringField('Stain to use for nucleus stain',
                                     validators=[DataRequired(), Length(max=STRING_MAX_LEN)])
    diameter_um = FloatField('Approximate diameter of nuclei (microns)', validators=[NumberRange(0)], default=10)
    gpu = BooleanField('Use GPU', validators=[Optional()], default=True)
    net_avg = BooleanField('Average 4 independent models for final result', validators=[Optional()], default=True)
    augment = BooleanField('Augment training by rotating images', validators=[Optional()], default=True)
    cellprob_threshold = FloatField('Threshold for keeping a cell',
                                    description='Distibution is roughly -6 to 6, centered at zero',
                                    validators=[Optional(), NumberRange(-6, 6)],
                                    default=0)
    filter_sigma_nm = IntegerField('Gaussian filter size for pre-segmentation smoothing (nm)',
                                   validators=[Optional(), NumberRange(0)],
                                   description='Leave empty for no pre-filtering')


class CellExpandForm(FlaskForm):
    """Form for specifying parameters for cell body segmentation."""
    cell_expand_params_name = StringField('Params Name', validators=[DataRequired(), Length(max=NAME_MAX_LEN)])
    footprint_nm = IntegerField('Footprint for iterative expansion (nm)', validators=[NumberRange(0)])
    iterations = IntegerField('Number of iterations', validators=[NumberRange(1)])


class AnalyzeCarryOverForm(FlaskForm):
    """Form used for specifying parameters for round-to-round carry over analysis."""
    analyze_carry_over_params_name = StringField('Params Name', validators=[DataRequired(), Length(max=NAME_MAX_LEN)])
    analyze_carry_over_intensity_nlargest = IntegerField('# largest dots to use for QC plots',
                                                         validators=[NumberRange(1)])
    analyze_carry_over_intensity_nquantiles = IntegerField('# quantiles to use',
                                                           validators=[NumberRange(1)],
                                                           default=10)
    analyze_carry_over_intensity_min_quantile = IntegerField('Min quantile for analysis',
                                                             validators=[NumberRange(0)],
                                                             default=5)
    analyze_carry_over_intensity_max_quantile = IntegerField('Max quantile for analysis',
                                                             validators=[NumberRange(1)],
                                                             default=9)
    analyze_carry_over_skip_encodings = StringTupleField(
        'Encodings for which to skip analysis',
        description='Comma-separated.  Can use quoting if comma in encoding name.')
    analyze_carry_over_analyize_round_start = IntegerField('First round to use for carry over analysis',
                                                           validators=[Optional(), NumberRange(0)])
    analyze_carry_over_analyize_round_stop = IntegerField('Last round to use for carry over analysis (+1)',
                                                          validators=[Optional(), NumberRange(0)])

    def validate(self, extra_validators=None):
        """Custom validation of quantile fields."""
        if not super().validate(extra_validators=extra_validators):
            return False

        result = True

        if self.analyze_carry_over_intensity_max_quantile.data <= self.analyze_carry_over_intensity_min_quantile.data:
            self.analyze_carry_over_intensity_max_quantile.errors.append('must be > min quantile')
            result = False

        if self.analyze_carry_over_intensity_min_quantile.data >= self.analyze_carry_over_intensity_nquantiles.data:
            self.analyze_carry_over_intensity_min_quantile.errors.append('must be < # quantiles')
            result = False

        if self.analyze_carry_over_intensity_max_quantile.data > self.analyze_carry_over_intensity_nquantiles.data:
            self.analyze_carry_over_intensity_max_quantile.errors.append('must be <= # quantiles')
            result = False

        return result


class AnalyzeForm(FlaskForm):
    """Form for specifying parameters for analysis."""
    analyze_params_name = StringField('Params Name', validators=[DataRequired(), Length(max=NAME_MAX_LEN)])
    analyze_levels = IntTupleField('Comma-separated list of signal levels to do sum and count analysis',
                                   validators=[Optional()])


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
    algorithm = SelectField('Stitching algorithm', choices=[('terastitch', 'Terastitcher'), ('adjacent', 'Adjacent')])
    chunks = IntTupleField('[All] Chunk-size of final output data',
                           validators=[TupleSize(3)],
                           description='Comma-separated list of length 3: z, y, x',
                           default=(512, 512, 512))
    # TODO: Make this the stain?  Allow it to be different per round?
    stitch_channel = IntegerField('[Terastitch] Channel to use for stitching', validators=[Optional(), NumberRange(0)])
    num_threads = IntegerField('[Terastitcher] Number of threads', validators=[Optional()])
    use_gpu = BooleanField('[Terastitcher] Use GPU', validators=[Optional()])
    # TODO: Allow trim to be a tuple of tuples to specify min/max on each tile.
    trim = IntTupleField('[Adjacent] Size pixels to make each field of view ',
                         validators=[Optional(), TupleSize(3)],
                         description='Comma-separated list of length 3: z, y, x')
    #    layout = TextField('[Adjacent] Layout of Fields of View ',
    #                       description='3-d array, e.g., [[[1,2],[3,4]]]',
    #                       validators=[Optional()])  # TODO: validate


class SpecificationForm(FlaskForm):
    specification_params_name = StringField('Specification Name', validators=[DataRequired(), Length(max=NAME_MAX_LEN)])


class ProcessingForm(FlaskForm):
    acquisition_name = SelectField('Acquisition Name', validators=[DataRequired()])
    specification_params_name = SelectField('Specification Name', validators=[DataRequired()])
