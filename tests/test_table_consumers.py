"""Offline contract tests for fetch_table_consumers (rule 37 a)."""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import httpx
import aigo_review as review

BASE = 'https://test.invalid'
APPS = [
    {'id': 'a1', 'name': 'Orders', 'slug': 's1', 'is_manager': True},
    {'id': 'a2', 'name': 'Dashboard', 'slug': 's2', 'is_manager': False},
    {'id': 'a3', 'name': 'Locked', 'slug': 's3', 'is_manager': False},
    {'id': 'a4', 'name': 'Unrelated', 'slug': 's4'},
    'not-a-dict',
]
REFS = {
    'a1': [{'table_name': 'orders'}],
    'a2': [{'table_name': 'orders'}, {'table_name': 'orders'}, {'table_name': 'customers'}, 'junk'],
    'a4': {'items': [{'table_name': 'invoices'}]},
}


def response(status, data, url):
    return httpx.Response(status, json=data, request=httpx.Request('GET', url))


def make_get(apps=APPS, refs=REFS, down=()):
    def fake_get(url, **_kwargs):
        if url == f'{BASE}/api/v1/builder/apps':
            return response(200, apps, url)
        app_id = url.rsplit('/', 1)[-1]
        if app_id in down:
            raise httpx.ConnectError('down')
        if app_id in refs:
            return response(200, refs[app_id], url)
        return response(404, {'detail': 'App 不存在'}, url)
    return fake_get


def consumers(tables, get=None, **kwargs):
    with patch.object(httpx, 'get', side_effect=get or make_get()):
        return review.fetch_table_consumers(BASE, 't', tables, **kwargs)


class TableConsumersTest(unittest.TestCase):
    def test_lists_other_apps_per_table_and_skips_the_current_app(self):
        out = consumers(['orders', 'customers', 'nobody'], exclude_app_id='a1')
        self.assertEqual([a['app_id'] for a in out['consumers']['orders']], ['a2'])
        self.assertEqual(out['consumers']['orders'][0]['is_manager'], False)
        self.assertEqual([a['app_id'] for a in out['consumers']['customers']], ['a2'])
        self.assertEqual(out['consumers']['nobody'], [])
        self.assertEqual(out['apps_checked'], 2)

    def test_current_app_can_be_excluded_by_slug(self):
        out = consumers(['orders'], exclude_app_id='s1')
        self.assertEqual([a['app_id'] for a in out['consumers']['orders']], ['a2'])

    def test_duplicate_reference_rows_count_the_app_once(self):
        out = consumers(['orders'])
        self.assertEqual([a['app_id'] for a in out['consumers']['orders']], ['a1', 'a2'])

    def test_missing_is_manager_stays_unknown(self):
        out = consumers(['invoices'])
        self.assertIsNone(out['consumers']['invoices'][0]['is_manager'])
        self.assertNotIn('不是管理者', review.format_table_consumers(out))

    def test_a_single_table_name_given_as_string_is_not_split_into_characters(self):
        out = consumers('orders')
        self.assertEqual(list(out['consumers']), ['orders'])
        self.assertEqual(consumers([])['consumers'], {})

    def test_unreadable_refs_are_reported_not_dropped(self):
        out = consumers(['orders'], get=make_get(down=('a4',)))
        self.assertEqual(out['unreadable'], [
            {'app_id': 'a3', 'name': 'Locked', 'status': 404},
            {'app_id': 'a4', 'name': 'Unrelated', 'status': None},
        ])
        text = review.format_table_consumers(out)
        self.assertIn('Locked [a3] 的引用讀不到（HTTP 404）', text)
        self.assertIn('Unrelated [a4] 的引用讀不到（連線失敗）', text)

    def test_app_list_failure_returns_none_not_empty(self):
        def forbidden(url, **_kwargs):
            return response(403, {'detail': 'forbidden'}, url)
        self.assertIsNone(consumers(['orders'], get=forbidden))
        with patch.object(httpx, 'get', side_effect=httpx.ConnectError('down')):
            self.assertIsNone(review.fetch_table_consumers(BASE, 't', ['orders']))
        self.assertIsNone(consumers(['orders'], get=make_get(apps={'total': 2})))
        self.assertIn('沒查到', review.format_table_consumers(None))

    def test_app_list_in_an_items_envelope_is_read(self):
        out = consumers(['orders'], get=make_get(apps={'items': APPS, 'total': 4}))
        self.assertEqual([a['app_id'] for a in out['consumers']['orders']], ['a1', 'a2'])

    def test_no_hit_is_never_reported_as_nobody_when_apps_were_unreadable(self):
        out = consumers(['nobody'], exclude_app_id='a1')
        text = review.format_table_consumers(out)
        self.assertIn('nobody：查到的 2 個 app 都沒有登記引用（另有 1 個 app 沒查到）', text)
        self.assertIn('零命中不是結論', text)

    def test_all_refs_unreadable_reads_as_not_checked(self):
        out = consumers(['orders'], get=make_get(refs={}))
        self.assertEqual(out['apps_checked'], 0)
        self.assertEqual(out['consumers'], {'orders': []})
        text = review.format_table_consumers(out)
        self.assertIn('沒有任何 app 的引用讀得到', text)
        self.assertNotIn('orders：', text)


if __name__ == '__main__':
    unittest.main()
