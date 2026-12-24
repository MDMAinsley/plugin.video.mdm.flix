import importlib.util,math,unittest
from copy import deepcopy
from pathlib import Path
path=Path(__file__).resolve().parents[1]/'resources/lib/catalogue/home_presentation.py'
spec=importlib.util.spec_from_file_location('home_presentation',path);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
class Presentation(unittest.TestCase):
    def test_episode_copy_is_separate_from_show_name_and_remaining_is_actual_runtime(self):
        item=dict(media_type='episode',tvshowtitle='Example Show',title='Old Friends',season=3,episode=4)
        row=dict(position=300.125,duration=1500)
        before=deepcopy(row)
        result=module.presentation(item,row)
        self.assertEqual(result,dict(mdm_home_title_text='Example Show',mdm_home_subtitle='S3 E4 · Old Friends',mdm_home_progress='20',mdm_home_remaining='20m left'))
        self.assertEqual(row,before)
    def test_movie_subtext_uses_year_and_remaining_rounds_up(self):
        result=module.presentation(dict(media_type='movie',title='Film',year=2020),dict(position=3600,duration=7321))
        self.assertEqual(result['mdm_home_subtitle'],'2020')
        self.assertEqual(result['mdm_home_remaining'],'63m left')
    def test_unknown_invalid_or_nonfinite_duration_never_invents_progress(self):
        for duration in (None,0,-10,'1500',float('nan'),float('inf'),True):
            result=module.presentation(dict(media_type='movie',title='Film'),dict(position=300,duration=duration))
            self.assertNotIn('mdm_home_progress',result)
            self.assertEqual(result['mdm_home_remaining'],'')
    def test_new_episode_starts_empty_and_completed_time_is_clamped(self):
        self.assertEqual(module.presentation(dict(title='Film'),dict(position=0,duration=600))['mdm_home_progress'],'0')
        result=module.presentation(dict(title='Film'),dict(position=800,duration=600))
        self.assertEqual((result['mdm_home_progress'],result['mdm_home_remaining']),('100','0m left'))
    def test_special_episode_and_missing_show_name_are_supported(self):
        result=module.presentation(dict(media_type='episode',title='Special',season=0,episode=1),{})
        self.assertEqual(result['mdm_home_subtitle'],'S0 E1 · Special')
        self.assertEqual(result['mdm_home_title_text'],'Special')
if __name__=='__main__':unittest.main()
