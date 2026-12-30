from urllib.parse import parse_qsl

import xbmc
import xbmcgui

from resources.lib.constants import (
    ACTION_HOME,
    ACTION_MOVIES,
    ACTION_TVSHOWS,
    ACTION_SEARCH,
    ACTION_TOOLS,
    ACTION_SOURCES,
    ACTION_PLAY,
    ACTION_AUTOPLAY,
    ACTION_TEST_PLAYBACK,
    ACTION_OPEN_SETTINGS,
    ACTION_PROVIDER_SETTINGS,
    ACTION_DIAGNOSTICS,
    ACTION_MOVIES_TRENDING,
    ACTION_MOVIES_POPULAR,
    ACTION_SEARCH_MOVIES,
    ACTION_TV_TRENDING,
    ACTION_TV_POPULAR,
    ACTION_SEARCH_TV,
)


class Router:
    def __init__(self, addon, core, log, argv):
        self.addon = addon
        self.core = core
        self.log = log
        self.argv = argv

        self.base_url = argv[0]
        self.handle = int(argv[1])
        self.params = dict(parse_qsl(argv[2][1:])) if len(argv) > 2 else {}

    def dispatch(self):
        action = self.params.get("action", ACTION_HOME)
        if (action == ACTION_AUTOPLAY and self.params.get("kodi_resume") == "1"
                and "resume_mode" not in self.params and len(self.argv) > 3):
            mode = {"resume:true":"resume", "resume:false":"restart"}.get(self.argv[3])
            if mode:
                self.params["resume_mode"] = mode

        if self.log:
            self.log.info(f"Routing action: {action}")

        from resources.lib.navigation import Navigator
        nav = Navigator(self.handle, self.base_url)

        if action == ACTION_HOME:
            from resources.lib.menus.home import show
            show(nav)

        elif action == 'episode_settings':
            from resources.lib.playback.episode_ui import settings
            settings(nav,self.addon)

        elif action in ('player_audio', 'player_episodes', 'player_next'):
            from resources.lib.playback.player_menu import show
            show(self.addon,self.core,action)
            return

        elif action == 'player_timings':
            from resources.lib.playback.player_timings import show
            show(self.addon,self.core)
            return

        elif action == 'timing_catalogue':
            from resources.lib.playback.native_identity import manage
            manage(self.addon)
            return

        elif action == 'timing_sharing':
            from resources.lib.playback.contributions import manage
            manage(self.addon)
            return

        elif action == 'timing_feedback':
            from resources.lib.playback.timing_feedback import panel,manage
            from resources.lib.playback.timing_ui import playing
            context=playing()
            if self.params.get('manage')=='1':
                manage(self.addon)
            elif context:
                panel(self.addon,context['token'],self.params.get('kind','intro'))
            else:
                xbmcgui.Dialog().ok('Timing feedback','Start the episode before rating its timing.')
            return

        elif action == 'timing_mark':
            from resources.lib.playback.marking import panel
            from resources.lib.playback.timing_ui import playing
            context=playing()
            if context:
                panel(self.addon,context['token'],self.params.get('kind','intro'))
            else:
                xbmcgui.Dialog().ok('Mark timing','Start the episode before marking its intro or outro.')
            return

        elif action == 'timing_status':
            from resources.lib.playback.timing_ui import action as timing_action
            timing_action(self.addon,self.core,self.params)
            return

        elif action in ('episode_show','episode_help'):
            from resources.lib.playback.episode_ui import setup
            setup(self.addon,self.core,self.params)
            return

        elif action == 'episode_next':
            from resources.lib.playback.episode_ui import play_next
            play_next(self.addon,self.core,self.params)
            return

        elif action == 'trailer_setup':
            from resources.lib.catalogue.youtube_setup import offer
            offer(self.addon, automatic=self.params.get('automatic') == '1')
            return

        elif action == 'trailer_play':
            from resources.lib.catalogue.trailers import show
            show(nav, self.addon, self.core, self.params)
            return

        elif action == 'trailer_fullscreen':
            from resources.lib.catalogue.trailer_preview import request_fullscreen
            request_fullscreen()
            return

        elif action == 'title_related':
            from resources.lib.title_panel import related
            related(nav,self.addon,self.core,self.params)

        elif action == "home_title":
            from resources.lib.home_title import show
            show(nav, self.addon, self.core, self.params)
            return

        elif action in ("continue_watching", "next_episodes", "viewing_history", "progress_details"):
            from resources.lib.playback.progress_ui import show
            show(nav, self.addon, self.core, self.params)

        elif action in ("progress_mark", "progress_clear", "progress_save", "progress_unsave", "progress_lists", "progress_help"):
            from resources.lib.playback.progress_ui import action as progress_action
            progress_action(self.addon, self.core, self.params)
            return

        elif action == "kodi_favourites":
            xbmc.executebuiltin("ActivateWindow(favouritesbrowser)")
            return

        elif action in ("library_home_list_choose", "library_home_list_label"):
            from resources.lib.library_ui import home_list_action
            home_list_action(self.addon, choose=action == "library_home_list_choose")
            return

        elif action in ("library_home", "library_view", "library_home_list"):
            from resources.lib.library_ui import show
            show(nav, self.addon, self.core, self.params)

        elif action in ('mdblist_home', 'mdblist_watchlist'):
            from resources.lib.mdblist_browse import show
            show(nav, self.addon, self.params)

        elif action in ('mdblist_connect', 'mdblist_disconnect', 'mdblist_import_watchlist', 'mdblist_import_progress',
                        'mdblist_enable_sync', 'mdblist_disable_sync', 'mdblist_sync_status', 'mdblist_progress_source',
                        'mdblist_enable_history', 'mdblist_refresh_progress', 'mdblist_home_refresh'):
            from resources.lib.mdblist_browse import action as manage_mdblist
            manage_mdblist(self.addon, action)
            return

        elif action in ("library_manage", "library_create", "library_rename", "library_delete", "library_remove", "library_up", "library_down", "library_help"):
            from resources.lib.library_ui import action as library_action
            library_action(self.addon, self.core, self.params)
            return

        elif action == "skin_widget":
            from resources.lib.catalogue.widgets import show
            show(nav, self.addon, self.core, self.params)

        elif action == ACTION_MOVIES:
            from resources.lib.menus.movies import show
            show(nav)

        elif action == ACTION_TVSHOWS:
            from resources.lib.menus.tvshows import show
            show(nav)

        elif action == "voice_search_setup":
            from resources.lib.catalogue.voice_setup import offer
            offer(self.addon, automatic=self.params.get("automatic") == "1")

        elif action in ("recent_searches", "clear_search_history"):
            from resources.lib.catalogue.search_history import show
            show(nav, self.addon, clear_only=action == "clear_search_history")
            return

        elif action == ACTION_SEARCH:
            if nav.handle >= 0:nav.end(cache=False)
            from resources.lib.catalogue.search_screen import show
            show(nav, self.addon, self.core, self.params)
            return

        elif action == ACTION_TOOLS:
            from resources.lib.menus.tools import show
            show(nav, self.addon)

        elif action == ACTION_SOURCES:
            from resources.lib.playback.resolver import show_sources
            show_sources(nav, self.addon, self.core, self.log, self.params)

        elif action == ACTION_PLAY:
            from resources.lib.playback.resolver import play_source
            play_source(self.params.get("source_id", ""), self.addon, self.core, self.log)

        elif action == 'matching_report':
            import xbmcgui
            from resources.lib.playback.stream_match import text
            xbmcgui.Dialog().textviewer('Automatic timing match',text(self.addon))

        elif action == 'source_group':
            from resources.lib.playback.resolver import show_group
            show_group(nav,self.params)

        elif action == ACTION_AUTOPLAY:
            from resources.lib.playback.resolver import autoplay
            autoplay(nav, self.addon, self.core, self.log, self.params)

        elif action == ACTION_TEST_PLAYBACK:
            from resources.lib.playback.player import play_test_stream
            play_test_stream()

        elif action == ACTION_OPEN_SETTINGS:
            self.addon.openSettings()
            xbmc.executebuiltin("Container.Refresh")
            return

        elif action == ACTION_PROVIDER_SETTINGS:
            from resources.lib.kodi_addons import get_addon
            from resources.lib.providers.manager import auto
            link = self.addon.getSetting('scraper_provider') == 'MDM Link'
            if auto(self.addon):
                link = bool(get_addon('script.mdm.link'))
            provider = get_addon('script.mdm.link' if link else 'script.module.cocoscrapers')
            if provider:
                if link:
                    from mdmlink.api import migrate
                    migrate(provider,self.addon)
                provider.openSettings()
            else:
                xbmcgui.Dialog().ok('MDM Flix','Install and enable the selected provider to open its settings.')
            return

        elif action in ("alldebrid_authorise", "alldebrid_check", "alldebrid_disconnect"):
            from resources.lib.kodi_addons import get_addon
            from resources.lib.providers.manager import auto
            if self.addon.getSetting('scraper_provider') == 'MDM Link' or (
                    auto(self.addon) and get_addon('script.mdm.link')):
                from mdmlink.api import migrate
                from mdmlink.ui import authorise, check_account, disconnect
                target=get_addon('script.mdm.link')
                if not target:
                    xbmcgui.Dialog().ok('MDM Flix','Enable MDM Link before authorising its account.')
                    return
                migrate(target,self.addon)
                handlers={'alldebrid_authorise':authorise,'alldebrid_check':check_account,'alldebrid_disconnect':disconnect}
                handlers[action](target)
                return
            from resources.lib.playback.account import authorise, check_account, disconnect
            handlers = {"alldebrid_authorise": authorise, "alldebrid_check": check_account, "alldebrid_disconnect": disconnect}
            handlers[action](self.addon)
            return

        elif action == "scrape_options":
            from resources.lib.catalogue.cards import show_scrape_options
            show_scrape_options(self.params)
            return

        elif action == 'home_shelf':
            from resources.lib.catalogue.shelf_screen import show
            show(nav, self.addon, self.core, self.params)
            return

        elif action == "title_info":
            from resources.lib.catalogue.cards import show_info
            show_info(self.addon, self.core, self.params)
            return

        elif action == ACTION_DIAGNOSTICS:
            from resources.lib.catalogue.tools import diagnostics
            diagnostics(nav, self.addon, self.core)

        elif action in ("about_tmdb", "tmdb_credit_notice"):
            from resources.lib.catalogue.tools import about
            about(nav)

        elif action in (ACTION_MOVIES_TRENDING, ACTION_MOVIES_POPULAR,
                        ACTION_SEARCH_MOVIES, ACTION_TV_TRENDING,
                        ACTION_TV_POPULAR, ACTION_SEARCH_TV,
                        "movies_christmas", "search_all", "tv_seasons", "tv_episodes", "catalogue_details", "catalogue_info"):
            from resources.lib.catalogue.browse import show
            params = dict(self.params)
            if action == "catalogue_info":
                params["action"] = "catalogue_details"
            show(nav, self.addon, self.core, params)

        else:
            if self.log:
                self.log.warning(f"Unknown route: {action}")
            else:
                xbmc.log(f"[MDM Flix] Unknown route: {action}", xbmc.LOGWARNING)

            xbmcgui.Dialog().notification(
                "MDM Flix",
                f"Unknown route: {action}",
                xbmcgui.NOTIFICATION_WARNING,
                3000,
            )
            nav.end()
