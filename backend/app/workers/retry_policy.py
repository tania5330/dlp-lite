from celery import Task


class BaseRetryTask(Task):
    autoretry_for = (Exception,)
    retry_backoff = True
    retry_backoff_max = 600
    retry_jitter = True
    max_retries = 5


class OCRTask(BaseRetryTask):
    max_retries = 3
    retry_backoff_max = 300


class ScanTask(BaseRetryTask):
    max_retries = 5
    retry_backoff_max = 900
