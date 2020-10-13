"""Pipeline worker that populates keys in multiple processes."""
# pylint: disable=import-outside-toplevel
import importlib
import logging
import multiprocessing
import time

from starmap import dask_clusters

logger = logging.getLogger(__name__)


def populate_tables(table_list, max_procs, module_name=None, cluster_name=None, min_wait_sec=60):
    while True:
        start_time = time.time()
        pool = multiprocessing.Pool(max_procs)
        populate_tables_loop(pool, table_list, module_name, cluster_name)
        pool.close()
        pool.join()
        elapsed_sec = time.time() - start_time
        wait_sec = min_wait_sec - elapsed_sec
        if wait_sec > 0:
            logger.info('Waiting %d seconds', wait_sec)
            time.sleep(wait_sec)


def lookup_table(table_item, module_name=None):
    if module_name:
        module = importlib.import_module('starmap.' + module_name)
        models = module.get_models()
        return models.__dict__[table_item]
    return table_item


def populate_tables_loop(pool, table_list, module_name=None, cluster_name=None):
    for table_item in table_list:
        table = lookup_table(table_item, module_name)
        nkeys = len(table()._jobs_to_do([]) - table().target)  # pylint: disable=protected-access
        logger.info('Found %d keys for table %s', nkeys, table.table_name)
        for _ in range(nkeys):
            logger.info('Adding populate to pool for table %s', table.table_name)
            pool.apply_async(populate_table, (table_item, module_name, cluster_name),
                             callback=success,
                             error_callback=error)


def populate_table(table_item, module_name=None, cluster_name=None):
    if cluster_name:
        mgr = dask_clusters.ClusterManager()
        mgr.get_client(cluster_name)
    table = lookup_table(table_item, module_name)
    logger.info('populate_table %s', table.table_name)
    error_list = table.populate(max_calls=1, reserve_jobs=True)
    return table.table_name, error_list


def success(result):
    table_name, error_list = result
    if error_list:
        logger.info('Errors during populate call for table %s: %s', table_name, error_list)
    else:
        logger.info('Successful populate call for table %s', table_name)


def error(exc):
    logger.info('Error during worker processing occurred\n%s', str(exc))
