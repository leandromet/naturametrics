"""Links to UmaTerra stories near the place on screen (``services/stories.py``)."""

import asyncio

import reflex as rx

from ..services import stories


class StoriesMixin(rx.State, mixin=True):
    _stories_ready: bool = False

    @rx.event(background=True)
    async def load_stories(self):
        """Both languages at once: the reader may change it with the block already on screen."""
        loop = asyncio.get_running_loop()
        await asyncio.gather(*(loop.run_in_executor(None, stories.load, lang) for lang in stories.LISTS))
        async with self:
            self._stories_ready = True

    @rx.var(cache=True)
    def near_stories(self) -> list[dict[str, str]]:
        if not self.has_point or not self._stories_ready:
            return []
        return stories.near(self.study_lat, self.study_lon, self.language)
