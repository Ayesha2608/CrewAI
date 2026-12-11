"""Keep UI callbacks on the caller's thread while CrewAI works in the background."""
from concurrent.futures import ThreadPoolExecutor
from queue import Empty, Queue


def run_with_progress(operation, on_progress):
    messages = Queue()
    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(operation, messages.put)
        while not future.done():
            try:
                on_progress(messages.get(timeout=0.2))
            except Empty:
                pass
        while not messages.empty():
            on_progress(messages.get_nowait())
        return future.result()
