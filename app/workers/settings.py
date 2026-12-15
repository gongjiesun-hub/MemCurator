from arq import cron
from arq.connections import RedisSettings

from app.core.config import settings
from app.core.logging import configure_logging
from app.workers.tasks import process_window_job, reconcile_jobs

configure_logging()


class WorkerSettings:
    functions = [process_window_job]
    cron_jobs = [cron(reconcile_jobs, second=10)]
    redis_settings = RedisSettings.from_dsn(settings.redis_url)
    max_jobs = 4
    job_timeout = 180
