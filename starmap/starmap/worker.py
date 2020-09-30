"""Processing of DataJoint tables using a process pool."""
import logging
import multiprocessing
import time

from starmap import dask_clusters

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)


def populate_tables(table_list, max_procs, cluster_name=None, min_wait_sec=60):
    pool = multiprocessing.Pool(max_procs)

    while True:
        start_time = time.time()
        populate_tables_loop(pool, table_list, cluster_name)
        elapsed_sec = time.time() - start_time
        wait_sec = min_wait_sec - elapsed_sec
        if wait_sec > 0:
            time.sleep(wait_sec)

    pool.close()
    pool.join()


def populate_tables_loop(pool, table_list, cluster_name=None):
    for table in table_list:
        nkeys = len(table()._jobs_to_do([]) - table().target)
        logger.info('Found %d keys for table %s', nkeys, table.table_name)
        for _ in range(nkeys):
            logger.info('Adding populate to pool for table %s', table.table_name)
            pool.apply_async(populate_table, (table, cluster_name), callback=success, error_callback=error)
            time.sleep(0.5)


def populate_table(table, cluster_name):
    logger.info('populate_table %s', table.table_name)
    if cluster_name:
        mgr = dask_clusters.ClusterManager()
        cluster = mgr.get_cluster(cluster_name)
        cluster.get_client()  # Makes client the default in the environment.

    error_list = table.populate(max_calls=1)
    return table.table_name, error_list


def success(result):
    table_name, error_list = result
    if error_list:
        logger.error('Errors during populate call for table %s: %s', table_name, error_list)
    else:
        logger.info('Successful populate call for table %s', table_name)


def error(exc):
    logging.error('Error during worker processing occurred\n%s', str(exc))
