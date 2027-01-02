from datetime import datetime, timedelta
from unittest.mock import patch

from odoo.tests import new_test_user, tagged
from odoo.tools import mute_logger

from odoo.addons.woow_snippet_builder.controllers import main
from odoo.addons.woow_snippet_builder.tools import snippet_status
from odoo.addons.woow_snippet_builder.tools.snippet_labels import datetime_label
from odoo.addons.woow_snippet_builder.tools.snippet_status import stale_notice

from .common import WoowSnippetHttpCase


@tagged('post_install', '-at_install', 'woow_snippet_builder')
class TestStaleData(WoowSnippetHttpCase):
    """The page says when the copies of the Home Assistant data are old.

    Without ``_report`` the tests behave as with an odoo_ha_addon that does not
    tell how recent its data is, whatever version is installed.
    """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        if 'ha.instance' not in cls.env:
            return
        new_test_user(cls.env, login='woowsec_stale', lang='en_US', tz='Asia/Taipei',
                      groups='base.group_user,odoo_ha_addon.group_ha_manager')
        cls.instance = cls.env['ha.instance'].create({
            'name': 'WoowSec HA', 'api_url': 'http://127.0.0.1:9', 'api_token': 'x'})
        cls.entity = cls.env['ha.entity'].create({
            'name': 'WoowSec lamp', 'entity_id': 'light.woowsec', 'domain': 'light',
            'ha_instance_id': cls.instance.id})

    def setUp(self):
        super().setUp()
        if 'ha.instance' not in self.env:
            self.skipTest('odoo_ha_addon is not installed')
        self.status = 'connected'
        self.patch(type(self.env['ha.instance']), '_get_websocket_status',
                   lambda instance: (self.status, False))
        self.reported = None
        original = snippet_status._reported_freshness
        self.patch(snippet_status, '_reported_freshness',
                   lambda instances: self.reported and original(instances))
        # Other connections of the database do not change the answers.
        stale_instances = snippet_status.stale_instances
        self.patch(snippet_status, 'stale_instances',
                   lambda instances: stale_instances(instances & self.instance))
        self.authenticate('woowsec_stale', 'woowsec_stale')

    def _report(self, status, updated_at):
        """Answer of ``get_data_freshness`` of odoo_ha_addon 18.0.7.14."""
        self.reported = True
        # create: older versions do not have the method
        self.startPatcher(patch.object(
            type(self.env['ha.instance']), 'get_data_freshness', create=True,
            new=lambda instance: {
                'instance_id': instance.id, 'status': status, 'updated_at': updated_at,
                'stale_after_minutes': 5}))

    def _set_age(self, synced, written):
        """Hours since the last full synchronisation / the last change."""
        now = datetime.utcnow().replace(microsecond=0)
        times = [hours is not None and now - timedelta(hours=hours) or None
                 for hours in (synced, written)]
        self.env.flush_all()
        self.env.cr.execute('UPDATE ha_instance SET last_sync_date = %s WHERE id = %s',
                            [times[0], self.instance.id])
        self.env.cr.execute('UPDATE ha_entity SET write_date = %s WHERE ha_instance_id = %s',
                            [times[1], self.instance.id])
        self.env.invalidate_all()
        return times

    def _stale(self):
        answers = [self.assertResult(self._rpc(f'/woow_snippet/{route}', model_name='ha.entity', **params))
                   for route, params in (
                       ('stat', {}), ('chart', {'label_field': 'domain', 'value_field': 'id'}),
                       ('chart', {'label_field': 'domain', 'value_field': 'id', 'series_field': 'domain'}),
                       ('data_table', {'field_names': 'name'}))]
        self.assertEqual(len({str(answer['stale']) for answer in answers}), 1)
        return answers[0]['stale']

    def _status_column(self):
        [row] = self.assertResult(self._rpc(
            '/woow_snippet/data_table', model_name='ha.instance',
            field_names='name,websocket_status',
            domain=f"[('id', '=', {self.instance.id})]"))['rows']
        return row['websocket_status']

    def test_synchronisation_stopped(self):
        """Eight hours without any data, although the connection is open."""
        [synced, _written] = self._set_age(8, 9)
        env = self.env(context={'lang': 'en_US', 'tz': 'Asia/Taipei'})
        self.assertEqual(self._stale(), {'updated': datetime_label(env, synced)})
        self.assertEqual(self._status_column(), 'Connected (data may be outdated)')

    def test_current_data(self):
        for ages in ((8, 0), (0, 9), (0, 0)):
            with self.subTest(ages=ages):
                self._set_age(*ages)
                self.assertIs(self._stale(), False)
                self.assertEqual(self._status_column(), 'Connected')

    def test_not_connected(self):
        self._set_age(0, 0)
        for self.status in ('disconnected', 'error', 'connecting'):
            with self.subTest(status=self.status):
                self.assertTrue(self._stale()['updated'])
        self.assertEqual(self._status_column(), 'Connecting')

    def test_unknown_time_is_not_current(self):
        self._set_age(None, None)
        self.assertEqual(self._stale(), {'updated': False})
        with patch.object(snippet_status, 'stale_instances', side_effect=KeyError), \
                self.assertLogs(snippet_status.__name__, 'WARNING'):
            self.assertEqual(stale_notice(self.env, 'ha.entity'), {'updated': False})

    def test_reported_by_home_assistant_module(self):
        """What odoo_ha_addon tells wins over the estimate."""
        env = self.env(context={'lang': 'en_US', 'tz': 'Asia/Taipei'})
        self._set_age(0, 0)
        self._report('stale', '2027-01-01T16:20:00+00:00')
        self.assertEqual(self._stale(), {
            'updated': datetime_label(env, datetime(2027, 1, 1, 16, 20))})
        self.assertEqual(self._status_column(), 'Connected (data may be outdated)')
        self._report('never', False)
        self.assertEqual(self._stale(), {'updated': False})
        self._set_age(8, 9)
        self._report('fresh', '2027-01-01T16:20:00+00:00')
        self.assertIs(self._stale(), False)
        self.assertEqual(self._status_column(), 'Connected')

    def test_installed_home_assistant_module(self):
        """The real method, without a stub."""
        if not hasattr(self.env['ha.instance'], 'get_data_freshness'):
            self.skipTest('odoo_ha_addon does not tell how recent its data is')
        self.reported = True
        self._set_age(8, 9)
        self.assertTrue(self._stale()['updated'])
        self._set_age(0, 9)
        self.assertIs(self._stale(), False)

    def test_another_connection_does_not_matter(self):
        """Of this class: the instance below is old in every test."""
        other = self.env['ha.instance'].create({
            'name': 'WoowSec other HA', 'api_url': 'http://127.0.0.1:9', 'api_token': 'x'})
        self._set_age(0, 0)
        self.assertIs(self._stale(), False)
        self.assertEqual(self._status_column(), 'Connected')
        self.assertIn(other.id, snippet_status._estimated_stale_instances(other))

    def test_age_cannot_be_determined(self):
        """The tables are shown; nothing is called current, the log says why."""
        self._set_age(0, 0)

        def fail(instances):
            instances.env.cr.execute('SELECT woowsec_no_column FROM ha_instance')

        self.patch(main, 'stale_instances', fail)
        for model, fields in (('ha.instance', 'name,websocket_status'), ('ha.entity', 'name,woow_status')):
            with self.subTest(model=model), mute_logger('odoo.sql_db'), \
                    self.assertLogs(main.__name__, 'WARNING') as logs:
                name = 'id' if model == 'ha.instance' else 'ha_instance_id'
                table = self.assertResult(self._rpc(
                    '/woow_snippet/data_table', model_name=model, field_names=fields,
                    domain=f"[('{name}', '=', {self.instance.id})]"))
                self.assertEqual(table['total'], 1)
                self.assertIn('outdated', table['rows'][0][fields.split(',')[1]])
            self.assertIn('woowsec_no_column', ''.join(logs.output))

    def test_other_models(self):
        self._set_age(None, None)
        self.assertIs(stale_notice(self.env, 'website.page'), False)
