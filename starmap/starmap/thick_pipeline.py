"""Processing library for thick section pipeline."""

# TODO: Delete this module

import os

from starmap import io
from starmap import thick_models
from starmap import viewer


class ThickPipelineError(Exception):
    pass


class ThickPipeline:
    def __init__(self, models=None):
        if models is None:
            _, models = thick_models.get_schema_from_env()
        self.models = models

    def stitch_viz_link(self, key, viewer_url=None, path_sub=None, nb_display=False):
        if viewer_url is None:
            viewer_url = os.environ['STARMAP_VIEWER']

        paths = []
        for key_rnd in (self.models.StitchRound & key).fetch(as_dict=True, order_by='acquisition_round'):
            name = '%(acquisition_name)s-R%(acquisition_round)s-%(stitch_params_name)s' % key_rnd
            path = io.join(key_rnd['stitch_round_viz_path'], str(key_rnd['acquisition_round']))
            if path_sub:
                for patt, repl in path_sub.items():
                    path = path.replace(patt, repl)
            paths.append((name, path))
        if nb_display:
            text = '%(acquisition_name)s-%(stitch_params_name)s' % key
            return viewer.nb_display_link(viewer_url, paths, text=text)
        else:
            viewer.get_url(viewer_url, paths)
