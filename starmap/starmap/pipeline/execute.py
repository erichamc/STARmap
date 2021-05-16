"""Methods for executing the pipeline."""
import dask


def local(models, table_info):
    """Run the pipeline locally."""
    for class_name, info in table_info.items():
        table = models.__dict__[class_name]
        if info.get("gpu"):  # Run GPU stages in single thread.
            with dask.config.set(scheduler="synchronous"):
                table().populate()
        else:
            table().populate()
