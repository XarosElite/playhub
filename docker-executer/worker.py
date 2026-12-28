import logging
import os
import sys

import redis
from dotenv import load_dotenv
from rq import Queue, Worker

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

# read in env file
load_dotenv(os.path.join(os.getcwd(), '.env'))

from tasks.runtime import create_backend, game_runtime  # noqa: E402  (after the env file is read)


def main():
    try:
        # Also checks the runtime's settings, so mistakes show up here rather
        # than when the first server is created.
        create_backend()
    except ValueError as e:
        sys.exit(f"The worker can't start: {e}")

    connection = redis.Redis.from_url(os.environ.get("REDIS_URL") or "redis://redis:6379/0")
    logger.info(f"PlayHub worker {os.environ.get('PLAYHUB_VERSION') or 'dev'}, running game servers with {game_runtime()}")
    # Job descriptions contain the arguments, and with them the games' passwords.
    worker = Worker([Queue("default", connection=connection)], connection=connection, log_job_description=False)
    worker.work()


if __name__ == '__main__':
    main()
