"""What the workers are busy with, as far as Redis knows."""
import time

from rq.job import Job
from rq.registry import StartedJobRegistry

import app.depenencies as deps


def servers_with_jobs() -> set[int]:
    """
    Ids of the servers that have a job waiting or being worked on. A worker
    renews its claim on a job while it runs, so a job whose claim has expired
    belongs to a worker that died. Raises if Redis can't be reached.
    """
    queue = deps.redis_queue
    # In this order, so a job that is picked up in between isn't missed.
    waiting = queue.get_job_ids()
    registry = StartedJobRegistry(queue=queue)
    started = [registry.parse_job_id(entry)
               for entry in queue.connection.zrangebyscore(registry.key, time.time(), "+inf")]
    jobs = Job.fetch_many([*waiting, *started], connection=queue.connection)
    return {job.args[0] for job in jobs if job is not None and job.args}
