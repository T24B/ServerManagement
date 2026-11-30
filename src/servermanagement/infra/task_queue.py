"""后台任务队列：SSH 任务在后台线程执行，结果通过 queue 回传主线程。"""
import threading
import queue


class TaskQueue:
    def __init__(self):
        self._queue = queue.Queue()
        self._thread = None

    def submit(self, func, *args, callback=None, **kwargs):
        def worker():
            try:
                result = func(*args, **kwargs)
            except Exception as e:
                result = e
            self._queue.put((callback, result))
        t = threading.Thread(target=worker, daemon=True)
        t.start()

    def poll(self, root):
        try:
            while True:
                callback, result = self._queue.get_nowait()
                if callback:
                    callback(result)
        except queue.Empty:
            pass
        root.after(100, lambda: self.poll(root))