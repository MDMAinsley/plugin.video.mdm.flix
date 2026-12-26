import importlib.util,sys,types,unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]

class Item:
    def __init__(self,label):self.label=label;self.properties={};self.info={}
    def setInfo(self,kind,values):self.info.update(values)
    def setProperty(self,key,value):self.properties[key]=value
    def addContextMenuItems(self,*args):pass

class HomeOrder(unittest.TestCase):
    def setUp(self):
        self.items=[]
        def add(**kwargs):self.items.append(kwargs['listitem'])
        mods={'xbmcplugin':types.SimpleNamespace(addDirectoryItem=add),
              'resources.lib.metadata.listitem':types.SimpleNamespace(create_folder_item=lambda label,**kw:Item(label),create_playable_item=lambda label,**kw:Item(label))}
        with patch.dict(sys.modules,mods):
            spec=importlib.util.spec_from_file_location('home_navigation',ROOT/'resources/lib/navigation.py')
            module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        self.nav=module.Navigator(1,'plugin://fixture')

    def test_home_provider_order_is_preserved_for_playable_and_action_cards(self):
        names=['Zulu','Alpha','Echo','Bravo','Foxtrot','Charlie','Delta','Hotel','Golf','Lima','India','Juliet']
        for i,name in enumerate(names):
            add=self.nav.add_playable if i%2 else self.nav.add_action
            add(name,'home_title',properties={'mdm_home_title':'plugin://fixture/?id='+str(i)})
        self.assertEqual([item.label for item in self.items],names)
        self.assertEqual([int(item.info['count']) for item in self.items],list(range(1,13)))

    def test_non_home_catalogue_items_keep_their_existing_sort_fields(self):
        self.nav.add_folder('Ordinary folder','movies',properties={'anything':'value'})
        self.nav.add_playable('Ordinary video','autoplay')
        self.assertTrue(all('count' not in item.info for item in self.items))

    def test_each_home_directory_starts_a_new_provider_order(self):
        self.nav.add_action('One','home_title',properties={'mdm_home_title':'first'})
        other=type(self.nav)(2,'plugin://fixture')
        other.add_action('Other row','home_title',properties={'mdm_home_title':'second'})
        self.assertEqual([item.info['count'] for item in self.items],['1','1'])

if __name__=='__main__':unittest.main()
