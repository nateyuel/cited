"""One local model runs at a time.

Each run allocates memory for its whole batch. A dozen questions reranking at once took
the server past its memory limit and the kernel killed it. A single run already uses
every core, so taking turns costs little.
"""

from threading import Lock

MODEL_LOCK = Lock()
