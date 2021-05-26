"""Methods for executing the pipeline."""
import logging

logger = logging.getLogger(__name__)


def populate_locally(models, sorted_table_info):
    """Run the pipeline locally."""
    # Setup "local" cluster to run all tables.
    local_cluster = {
        "cluster_name": "local",
        "worker_cores": 0,
        "reserved_cores": 0,
        "worker_memory": 0,
        "num_gpus": 0,
        "affinity_label": None,
        "min_workers": 0,
        "max_workers": 0,
    }
    models.DaskCluster.insert1(local_cluster)

    joins = [{"cluster_name": "local", "table_name": t} for t in sorted_table_info]
    models.DaskClusterTableJoin.insert(joins)
    populate(models, sorted_table_info, "local")


def populate(
    models,
    sorted_table_info,
    cluster_name,
    reserve_jobs=False,
    max_calls=None,
    shutdown_on_close=False,
    suppress_exceptions=False,
):
    """Populate pipeline tables assigned to one dask cluster, in the provided order."""
    query = models.DaskClusterTableJoin & {"cluster_name": cluster_name}
    table_join = query.fetch("table_name", "stitch_algorithm")
    table_join = dict(zip(*table_join))

    for table_name, info in sorted_table_info.items():
        # Only work on tables assigned to this cluster_name in the join table.
        if table_name not in table_join:
            continue

        # If cluster has been disabled, break out to main loop.
        if cluster_name != "local":
            from starmap.pipeline import dask_cluster_mgr

            mgr = dask_cluster_mgr.ClusterManager.create(
                models=models, shutdown_on_close=shutdown_on_close
            )
            state = mgr.get_desired_state(cluster_name)
            if state != dask_cluster_mgr.ClusterState.RUN:
                logger.info("Not populating %s in state %s", cluster_name, state)
                break
            logger.info("Setting dask client for %s", cluster_name)
            mgr.get_client(cluster_name, wait_time_sec=120)

        needs_gpu = info.get("gpu")
        stitch_algorithm = table_join[table_name]

        table = getattr(models, table_name)
        logger.info("populating %s", table_name)
        try:
            restrictions = []
            if stitch_algorithm:
                restrict_query = models.StitchParams() & {"algorithm": stitch_algorithm}
                restrictions.append(restrict_query.fetch("KEY"))
                logger.info("restriction:\n%s", restrictions)

            if cluster_name == "local" and needs_gpu:
                logger.info("Running local cluster with gpu in single-threaded mode")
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
