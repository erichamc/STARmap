"""Pipeline worker that populates keys in multiple processes."""
# pylint: disable=import-outside-toplevel

import logging
import multiprocessing
import time

from starmap import dask_clusters

logger = logging.getLogger(__name__)


def populate_tables(table_list, max_procs, cluster_name, min_wait_sec=60):
    while True:
        start_time = time.time()
        pool = multiprocessing.Pool(max_procs)
        populate_tables_loop(pool, table_list, cluster_name)
        pool.close()
        pool.join()
        elapsed_sec = time.time() - start_time
        wait_sec = min_wait_sec - elapsed_sec
        if wait_sec > 0:
            logger.info('Waiting %d seconds', wait_sec)
            time.sleep(wait_sec)


def lookup_table(table_name):
    # For testing single-loops, the table_name is an actual table.
    if not isinstance(table_name, str):
        return table_name

    # TODO: handle thin_models
    from starmap import thick_models
    models = thick_models.get_models()
    return models.__dict__[table_name]


def populate_tables_loop(pool, table_list, cluster_name=None):
    for table_name in table_list:
        table = lookup_table(table_name)
        nkeys = len(table()._jobs_to_do([]) - table().target)  # pylint: disable=protected-access
        logger.info('Found %d keys for table %s', nkeys, table_name)
        for _ in range(nkeys):
            logger.info('Adding populate to pool for table %s', table_name)
            pool.apply_async(populate_table, (table_name, cluster_name), callback=success, error_callback=error)


def populate_table(table_name, cluster_name=None):
    if cluster_name:
        mgr = dask_clusters.ClusterManager()
        mgr.get_client(cluster_name)
    table = lookup_table(table_name)
    logger.info('populate_table %s', table_name)
    error_list = table.populate(max_calls=1, reserve_jobs=True)
    return table_name, error_list


def success(result):
    table_name, error_list = result
    if error_list:
        logger.info('Errors during populate call for table %s: %s', table_name, error_list)
    else:
        logger.info('Successful populate call for table %s', table_name)


def error(exc):
    logger.info('Error during worker processing occurred\n%s', str(exc))
