"""Methods for executing the pipeline."""
import logging

from starmap.pipeline import table_metadata

logger = logging.getLogger(__name__)


def populate(
    schema,
    models,
    cluster_mgr=None,
    reserve_jobs=False,
    max_calls=None,
    suppress_exceptions=False,
):
    """Populate pipeline tables assigned to one dask cluster manager."""
    kind = cluster_mgr.kind if cluster_mgr is not None else "local"
    query = models.DaskClusterTableJoin & {"cluster_kind": kind}
    table_join = query.fetch("table_name", "stitch_algorithm")
    table_join = dict(zip(*table_join))

    sorted_tables = table_metadata.get_sorted_computed_tables(schema, models)
    logger.info("Sorted table ordering: %s", sorted_tables)

    for table_name in sorted_tables:
        # Only work on tables assigned to this cluster_name in the join table.
        if table_name not in table_join:
            continue

        logger.info("populating %s", table_name)

        stitch_algorithm = table_join[table_name]
        if cluster_mgr is not None:
            cluster_mgr.scale_by_table(table_name)

        table = getattr(models, table_name)
        needs_gpu = table.heading.table_status.get("comment") == "gpu"

        try:
            restrictions = []
            if stitch_algorithm:
                restrict_query = models.StitchParams() & {"algorithm": stitch_algorithm}
                restrictions.append(restrict_query.fetch("KEY"))
                logger.info("restriction:\n%s", restrictions)

            if cluster_mgr is None and needs_gpu:
                logger.info("Running with gpu in single-threaded mode")
                import dask

                with dask.config.set(scheduler="synchronous"):
                    errors = table.populate(
                        *restrictions, reserve_jobs=reserve_jobs, max_calls=max_calls
                    )
            else:
                errors = table.populate(
                    *restrictions, reserve_jobs=reserve_jobs, max_calls=max_calls
                )
        except Exception as exc:
            logger.error("Exception in populate for %s:\n%s", table_name, exc)
            if not suppress_exceptions:
                raise
        else:  # No exception thrown
            if errors:
                logger.error("Errors in populate for %s:\n%s", table_name, errors)
            else:
                logger.info("Successful populate for %s", table_name)
