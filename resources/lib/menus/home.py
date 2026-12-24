from resources.lib.constants import (
    ACTION_MOVIES,
    ACTION_TVSHOWS,
    ACTION_SEARCH,
    ACTION_TOOLS,
)


def show(nav):
    nav.add_folder("Christmas films", "movies_christmas")
    nav.add_folder("Movies", ACTION_MOVIES)
    nav.add_folder("TV Shows", ACTION_TVSHOWS)
    nav.add_folder("Search", ACTION_SEARCH, params={"input": 1})
    nav.add_folder("Continue Watching", "continue_watching")
    nav.add_folder("My List", "library_view", params={"list_id": 1})
    nav.add_folder("My Library / Lists", "library_home")
    nav.add_folder("MDBList", "mdblist_home")
    nav.add_folder("Tools / Settings", ACTION_TOOLS)
    nav.add_action("Kodi favourites", "kodi_favourites")
    nav.end()
