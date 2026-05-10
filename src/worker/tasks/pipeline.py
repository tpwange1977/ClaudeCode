"""Main DQ pipeline task — called by Celery beat."""
import logging
from celery_app import app
from db import get_session
from tasks.completeness import compute_completeness
from tasks.freshness import compute_freshness
from tasks.accuracy import compute_accuracy
from tasks.consistency import compute_consistency

logger = logging.getLogger(__name__)


@app.task(name="worker.tasks.pipeline.run_dq_pipeline")
def run_dq_pipeline(window_hours: int = 1):
    session = get_session()
    try:
        all_results = []
        for compute_fn in [compute_completeness, compute_freshness, compute_accuracy, compute_consistency]:
            results = compute_fn(session, window_hours)
            all_results.extend(results)
            logger.info("Computed %s: %d results", compute_fn.__name__, len(results))

        session.bulk_save_objects(all_results)
        session.commit()
        logger.info("DQ pipeline complete: %d total results saved", len(all_results))
    except Exception:
        session.rollback()
        logger.exception("DQ pipeline failed")
        raise
    finally:
        session.close()
