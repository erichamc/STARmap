"""Methods for executing the pipeline."""
import logging

import dask
import prometheus_client as prom

from starmap import pipeline

logger = logging.getLogger(__name__)

POPULATE_HIST = prom.Histogram(
    "populate_time",
    "Time spent populating a datajoint table",
    ["kind", "table"],
    buckets=(1, 3, 10, 30, 60, 180, 300, 900, 1800, 2700, 3600, float("inf")),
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

    no_work = True

    for table_name in sorted_tables:
        # Only work on tables assigned to this cluster_name in the join table.
        if table_name not in cluster_mgr.table_join:
            continue

        cluster_mgr.health_check()

        logger.info("populating %s", table_name)
        table = getattr(models, table_name)

        # Clear out SIGTERM errors that may have accumulated.
        # TODO: Catch these at the exact point of failure, rather than have every job
        # continuously querying for them.
        sigterm_key = {
            "table_name": table.table_name,
            "error_message": "SystemExit: SIGTERM received",
        }
        (schema.jobs & sigterm_key).delete_quick()

        stitch_algorithm, max_calls, memory_gb = cluster_mgr.table_join[table_name]

        restrict = []
        #if stitch_algorithm:
        #    restrict_query = models.StitchParams() & {"algorithm": stitch_algorithm}
        #    restrict.append(restrict_query.fetch("KEY"))
        #    logger.info("restriction:\n%s", restrict)

        reserved = (schema.jobs & {"table_name": table.table_name}).fetch("key")
        work = table()._jobs_to_do(restrict) - table() - reserved
        if len(work) == 0:
            continue

        no_work = False
        cluster_mgr.scale_or_adapt()

        annotations = {}
        if memory_gb:
            annotations = {"resources": {"MEMORY_GB": memory_gb}}

        # if table.heading.table_status.get("comment") == "gpu":
        #    if "resources" in annotations:
        #        annotations["resources"]["GPU"] = 1
        #    else:
        #        annotations = {"resources": {"GPU": 1}}

        with dask.annotate(**annotations):
            needs_gpu = table.heading.table_status.get("comment") == "gpu"
            if kind == "local" and needs_gpu:
                logger.info("Running with gpu in single-threaded mode")

                with dask.config.set(scheduler="synchronous"):
                    populate_table(
                        table,
                        restrict,
                        reserve,
                        max_calls,
                        kind,
                        table_name,
                        suppress_exc,
                    )
            else:
                populate_table(
                    table, restrict, reserve, max_calls, kind, table_name, suppress_exc
                )

    if no_work:
        cluster_mgr.scale(0)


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
