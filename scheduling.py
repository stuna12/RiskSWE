"""Helpers for scheduling delayed game actions."""

import arcade


def schedule(method, duration, *args, callback=None):
    """Call method(*args) after duration seconds and pass its result to callback."""
    def run(_dt):
        result = method(*args)
        if callback is not None:
            callback(result)

    arcade.schedule_once(run, duration)
