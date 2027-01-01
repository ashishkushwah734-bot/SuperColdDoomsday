import asyncio
import logging
import signal

from arq.worker import create_worker
from backend.app.workers.arq_app import AIWorkerSettings, CVWorkerSettings

logging.basicConfig(level=logging.INFO, format="%(message)s")


async def main() -> None:
    cv_worker = create_worker(CVWorkerSettings)
    ai_worker = create_worker(AIWorkerSettings)

    loop = asyncio.get_running_loop()
    stop_event = asyncio.Event()

    def _signal_handler() -> None:
        stop_event.set()

    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, _signal_handler)
        except NotImplementedError:
            pass

    tasks = [
        asyncio.create_task(cv_worker.main()),
        asyncio.create_task(ai_worker.main()),
    ]
    stopper = asyncio.create_task(stop_event.wait())
    _, pending = await asyncio.wait([*tasks, stopper], return_when=asyncio.FIRST_COMPLETED)
    for task in pending:
        task.cancel()
    await asyncio.gather(cv_worker.close(), ai_worker.close(), return_exceptions=True)


if __name__ == "__main__":
    asyncio.run(main())
