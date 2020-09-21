"""Wrapper for running shell commands."""
import logging
import subprocess

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)


def execute(cmd, env=None):
    """Runs a command and simultaneously captures and provides the command's output."""
    logger.info('INFO LOGS WORK')
    logger.error('Executing command %s', cmd)

    # Not sure if the following is safe in the presence of threads.

    # import signal
    # import ctypes
    # libc = ctypes.CDLL('libc.so.6')

    # def set_pdeathsig(sig=signal.SIGKILL):
    #     def deathsig_callable():
    #         return libc.prctl(1, sig)

    #     return deathsig_callable

    # popen = subprocess.Popen(cmd,
    #                          stdout=subprocess.PIPE,
    #                          stderr=subprocess.STDOUT,
    #                          universal_newlines=True,
    #                          preexec_fn=set_pdeathsig(signal.SIGTERM))

    popen = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True, env=env)
    for stdout_line in iter(popen.stdout.readline, ''):
        logger.error(stdout_line.rstrip('\n'))
    popen.stdout.close()
    return_code = popen.wait()
    logger.error('Return code is %d', return_code)
    if return_code:
        raise subprocess.CalledProcessError(return_code, cmd)
