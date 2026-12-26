# -*- coding: utf-8 -*-

from urllib.parse import urlencode

import xbmcplugin

from resources.lib.metadata.listitem import create_folder_item, create_playable_item


class Navigator:
    def __init__(self, handle, base_url):
        self.handle = handle
        self.base_url = base_url
        self.home_rank = 0

    def home_order(self, item, properties):
        if properties and properties.get('mdm_home_title'):
            # Kodi's programcount sort keeps our provider order without its
            # automatic all-widget invalidation on every Play/Resume/Stop.
            # Actual progress/list changes already revise the widget URLs.
            self.home_rank += 1
            item.setInfo('video', {'count': str(self.home_rank)})

    def build_url(self, **params):
        return f"{self.base_url}?{urlencode(params)}"

    def add_folder(self, label, action, params=None, artwork=None, info=None, context_menu=None, properties=None):
        params = dict(params or {})
        params["action"] = action

        url = self.build_url(**params)
        item = create_folder_item(label, artwork=artwork, info=info)
        self.home_order(item, properties)
        for key, value in (properties or {}).items():
            item.setProperty(key, value)
        if context_menu:
            item.addContextMenuItems(context_menu)

        xbmcplugin.addDirectoryItem(
            handle=self.handle,
            url=url,
            listitem=item,
            isFolder=True,
        )

    def add_playable(self, label, action, params=None, artwork=None, info=None, context_menu=None, properties=None):
        params = dict(params or {})
        params["action"] = action

        url = self.build_url(**params)
        item = create_playable_item(label, artwork=artwork, info=info)
        self.home_order(item, properties)
        for key, value in (properties or {}).items():
            item.setProperty(key, value)
        if context_menu:
            item.addContextMenuItems(context_menu)

        xbmcplugin.addDirectoryItem(
            handle=self.handle,
            url=url,
            listitem=item,
            isFolder=False,
        )

    def add_action(self, label, action, params=None, artwork=None, info=None, context_menu=None, properties=None):
        params = dict(params or {})
        params["action"] = action
        url = self.build_url(**params)
        item = create_folder_item(label, artwork=artwork, info=info)
        self.home_order(item, properties)
        for key, value in (properties or {}).items():
            item.setProperty(key, value)
        if context_menu:
            item.addContextMenuItems(context_menu)
        xbmcplugin.addDirectoryItem(handle=self.handle, url=url, listitem=item, isFolder=False)

    def category(self, label):
        xbmcplugin.setPluginCategory(self.handle, label)

    def end(self, content_type=None, *, cache=True):
        if content_type:
            xbmcplugin.setContent(self.handle, content_type)

        if not cache or content_type == 'episodes':
            xbmcplugin.endOfDirectory(self.handle,cacheToDisc=False)
        else:
            xbmcplugin.endOfDirectory(self.handle)
