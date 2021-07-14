"""Methods for executing the pipeline."""
import logging

import prometheus_client as prom
import stringcase

from starmap import pipeline

logger = logging.getLogger(__name__)

POPULATE_HIST = prom.Histogram(
    "populate_time",
    "Time spent populating a datajoint table",
    ["kind", "table"],
    buckets=(1, 3, 10, 30, 60, 180, 300, 900, 1800, 2700, 3600, float("inf")),
)
SCALING_FAILURE_COUNTER = prom.Counter(
    "scaling_failures",
    "Number of times cluster could not be scaled for work",
    ["kind", "table"],
)


def populate(
    schema,
    models,
    cluster_mgr,
    reserve=False,
    suppress_exc=False,
):
    """Populate pipeline tables assigned to one dask cluster manager."""
    kind = cluster_mgr.kind
    logger.info("Beginning pipeline.populate for %s", kind)

    sorted_tables = pipeline.get_sorted_computed_tables(schema, models)
    logger.info("Full table ordering: %s", sorted_tables)

    for table_name in sorted_tables:
        # Only work on tables assigned to this cluster_name in the join table.
        if table_name not in cluster_mgr.table_join:
            continue

        cluster_mgr.health_check()

        # Clear out SIGTERM errors that may have accumulated.
        # TODO: Catch these at the exact point of failure, rather than have every job
        # continuously querying for them.
        raw_table_name = "__" + stringcase.snakecase(table_name)
        sigterm_key = {
            "table_name": raw_table_name,
            "error_message": "SystemExit: SIGTERM received",
        }
        (schema.jobs & sigterm_key).delete_quick()

        logger.info("populating %s", table_name)

        stitch_algorithm, max_calls = cluster_mgr.table_join[table_name]
        if max_calls == 0:
            max_calls = None
        # Remove per-table scaling for now.  May overwhelm dask gateway when
        # lots of tables have no work.
        # try:
        #     cluster_mgr.scale_by_table(table_name)
        # except pipeline.DaskClusterError:
        #     SCALING_FAILURE_COUNTER.label(kind=kind, table=table_name).inc()
        #     logging.error("Could not scale cluster for %s", table_name)
        #     break

        table = getattr(models, table_name)
        needs_gpu = table.heading.table_status.get("comment") == "gpu"

        restrict = []
        if stitch_algorithm:
            restrict_query = models.StitchParams() & {"algorithm": stitch_algorithm}
            restrict.append(restrict_query.fetch("KEY"))
            logger.info("restriction:\n%s", restrict)

        if kind == "local" and needs_gpu:
            logger.info("Running with gpu in single-threaded mode")
            import dask

            with dask.config.set(scheduler="synchronous"):
                populate_table(
                    table, restrict, reserve, max_calls, kind, table_name, suppress_exc
                )
        else:
            populate_table(
                table, restrict, reserve, max_calls, kind, table_name, suppress_exc
            )


def populate_table(table, restrict, reserve, max_calls, kind, table_name, suppress_exc):
    try:
        with POPULATE_HIST.labels(kind=kind, table=table_name).time():
            errors = table.populate(
                *restrict, reserve_jobs=reserve, max_calls=max_calls
            )
    except Exception as exc:
        logger.error("Exception in populate for %s:\n%s", table_name, exc)
        if not suppress_exc:
            raise
    else:  # No exception thrown
        if errors:
            logger.error("Errors in populate for %s:\n%s", table_name, errors)
        else:
            logger.info("Successful populate for %s", table_name)
