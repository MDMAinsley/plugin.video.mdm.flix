"""Public presentation fields for home cards; never changes saved progress."""
import math


def presentation(item, row):
    def seconds(value):
        if type(value) not in (int, float) or not math.isfinite(value):
            return 0.0
        return max(0.0, float(value))

    duration = seconds(row.get('duration'))
    position = min(seconds(row.get('position')), duration) if duration else 0.0
    title = item.get('tvshowtitle') if item.get('media_type') == 'episode' else item.get('title')
    result = {'mdm_home_title_text': title or item.get('title') or 'Untitled'}
    if item.get('media_type') == 'episode':
        result['mdm_home_subtitle'] = 'S{} E{} · {}'.format(item['season'], item['episode'], item.get('title') or '')
    else:
        result['mdm_home_subtitle'] = str(item.get('year') or 'Film')
    if duration:
        result['mdm_home_progress'] = str(min(100, max(0, round(position / duration * 100))))
        result['mdm_home_remaining'] = '{}m left'.format(math.ceil((duration - position) / 60))
    else:
        result['mdm_home_remaining'] = ''
    return result
