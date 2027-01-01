import logging
from datetime import datetime

from werkzeug.exceptions import NotFound

from odoo import _, http
from odoo.exceptions import AccessError, UserError
from odoo.http import request
from odoo.osv import expression

from ..tools.snippet_guard import (
    GROUPABLE_TYPES, MINMAX_TYPES, NUMERIC_TYPES, BLOCKED_TYPES,
    check_field, explain_domain, is_sensitive, is_text, parse_domain, to_float, to_int,
)
from ..tools.snippet_columns import available_field, column_label, computed_columns, state_text
from ..tools.snippet_labels import datetime_label, group_key, group_label, selection_label
from ..tools.snippet_status import empty_reason, stale_instances, stale_notice

_logger = logging.getLogger(__name__)

# Models that the snippet data endpoints may query.  The endpoints require
# a logged-in user (``auth='user'``, like the version well-101 runs: anonymous
# visitors get the regular session-expired JSON error and the front-end
# widgets show a sign-in notice) and never use sudo: the user's own access
# rights (ACL + record rules + field groups) always apply, this list is only
# an additional allow-list so that the endpoints cannot be pointed at
# arbitrary models.  Keep it to models
# that are meant to be shown on a website.  Extend it via
# ``_get_allowed_models`` on a custom controller if you really need more.
_DEFAULT_ALLOWED_MODELS = frozenset({
    'product.template',
    'product.product',
    'product.public.category',
    'event.event',
    'event.type',
    'website.page',
    'blog.post',
    'slide.channel',
    # Home Assistant models (odoo_ha_addon).  They have no public ACL: the
    # HA dashboard only shows data to logged-in users of the HA groups,
    # filtered by the HA record rules.
    'ha.instance',
    'ha.area',
    'ha.device',
    'ha.entity',
    'ha.entity.history',
    'ha.entity.group',
    'ha.label',
})

# Columns a Data Table starts with when its model is chosen in the editor.
_DEFAULT_TABLE_FIELDS = {
    'product.template': 'name,default_code,list_price,categ_id',
    'product.product': 'name,default_code,lst_price,categ_id',
    'product.public.category': 'name,parent_id',
    'event.event': 'name,date_begin,date_end,address_id',
    'event.type': 'name,seats_max',
    'website.page': 'name,url,is_published',
    'blog.post': 'name,blog_id,author_id,post_date',
    'slide.channel': 'name,total_slides',
    'ha.instance': 'name,entity_count,area_count,last_sync_date,websocket_status',
    'ha.area': 'name,entity_count,floor_id',
    'ha.device': 'name,manufacturer,model,area_id',
    'ha.entity': 'name,entity_state,woow_unit,woow_status,display_area_id,last_changed',
    'ha.entity.history': 'entity_name,entity_state,last_changed',
    'ha.entity.group': 'name,entity_count,description',
    'ha.label': 'name,device_count,entity_count,area_count',
}

# Fields of the mail and website mixins, left out of the column picker.
_NO_COLUMN_PREFIXES = ('message_', 'activity_', 'website_message_', 'website_meta_', 'my_activity_')

_VALID_SORT_ORDERS = {'asc', 'desc'}
_VALID_OPERATIONS = {'count', 'sum', 'avg', 'min', 'max', 'count_distinct'}
_VALID_SUB_TYPES = {'default', 'progress', 'trend', 'threshold'}
_VALID_CHART_TYPES = {
    'bar', 'line', 'pie', 'doughnut', 'radar', 'polarArea',
    'bar_horizontal', 'bar_stacked', 'gauge', 'funnel',
}
# Hard limits on what one request may return / ask for.
_MAX_GROUPS = 50
_MAX_SERIES_GROUPS = 500
_MAX_TABLE_FIELDS = 30
_MAX_TABLE_LIMIT = 100
_MAX_OFFSET = 1000000
_MAX_SEARCH_TERM = 200


class WoowSnippetController(http.Controller):

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _get_allowed_models(self):
        """Return the set of model technical names that may be queried by
        the snippet data endpoints.  Override to extend (the returned
        set may be modified by overrides)."""
        return set(_DEFAULT_ALLOWED_MODELS)

    def _validate_model(self, model_name):
        """Raise if the model is not in the allow-list or doesn't exist."""
        if not isinstance(model_name, str) \
                or model_name not in self._get_allowed_models():
            raise UserError(_('Model %(model)s is not allowed', model=repr(model_name)))
        if model_name not in request.env:
            raise UserError(_('Model %(model)s does not exist', model=repr(model_name)))

    def _is_app_missing(self, model_name):
        """Whether the model may be shown but its app is not installed."""
        return isinstance(model_name, str) and model_name not in request.env \
            and model_name in self._get_allowed_models()

    def _stale_instances(self, instances):
        """``stale_instances`` for a table that is shown in any case: when the
        age of the data is not known, none of it is called current."""
        try:
            with request.env.cr.savepoint(flush=False):
                return stale_instances(instances)
        except Exception:  # noqa: BLE001 the data itself can still be shown
            _logger.warning('The age of the Home Assistant data is not known', exc_info=True)
            return dict.fromkeys(instances.ids, False)

    def _get_model(self, model_name):
        """Validated model in the *current user's* environment (never sudo).

        Raises :class:`AccessError` when the visitor may not read it.
        """
        self._validate_model(model_name)
        Model = request.env[model_name]
        Model.check_access('read')
        return Model

    def _get_default_table_fields(self, model):
        """Comma separated columns offered for a new Data Table of ``model``.
        A model that is not in the list starts with the name of its records."""
        names = [
            name for name in (available_field(model, name) for name in
                              _DEFAULT_TABLE_FIELDS.get(model._name, '').split(','))
            if name in computed_columns(model)
            or name in model._fields and not model._fields[name].groups
            and not is_sensitive(model._fields[name], model.env)
        ]
        return ','.join(names) or 'display_name'

    def _check_designer(self):
        if not request.env.user.has_group(
                'website.group_website_restricted_editor'):
            raise NotFound()

    def _designer_env(self):
        """Environment in the designer's own language, like the rest of the
        editor panel.  On ``website=True`` routes ``request.env`` is in the
        language of the edited page, which may be another one."""
        lang = request.env['res.users'].context_get()['lang']
        return request.env(context=dict(request.env.context, lang=lang))

    # ------------------------------------------------------------------
    # Editor-only RPC (website designers / restricted editors)
    # ------------------------------------------------------------------

    @http.route('/woow_snippet/available_models', type='json', auth='user',
                website=True)
    def get_available_models(self):
        """Return a list of models available for snippet configuration.

        Each entry is ``{'model': 'product.template', 'name': 'Product',
        'default_fields': 'name,list_price'}``.
        """
        self._check_designer()
        env = self._designer_env()
        result = []
        for model_name in sorted(self._get_allowed_models()):
            if model_name in env:
                result.append({
                    'model': model_name,
                    'name': env['ir.model']._get(model_name).name
                            or model_name,
                    'default_fields': self._get_default_table_fields(env[model_name]),
                })
        return result

    @http.route('/woow_snippet/model_fields', type='json', auth='user',
                website=True)
    def get_model_fields(self, model_name, columns=False):
        """Return the fields of *model_name* the data endpoints accept.

        Each entry is ``{'name': 'field_name', 'string': 'Field Label',
        'type': 'char'}``.

        With ``columns`` the answer is for the column picker of the Data Table:
        also what can be shown but not searched, ordered by label.
        """
        self._check_designer()
        self._validate_model(model_name)
        env = self._designer_env()
        Model = env[model_name]
        result = []
        for fname, field in sorted(Model._fields.items()):
            if fname.startswith('_') or field.groups or not (field.store or columns):
                continue
            if columns and fname.startswith(_NO_COLUMN_PREFIXES):
                continue
            # Skip relational / binary blobs that are not useful for
            # stat / chart / table display.
            if field.type == 'one2many' or field.type in BLOCKED_TYPES:
                continue
            if is_sensitive(field, env):
                continue
            string = column_label(Model, fname) if columns \
                else field._description_string(env) or fname
            if model_name == 'ha.entity' and 'display_area_id' in Model._fields:
                # Two areas: most entities have none of their own.
                if fname == 'area_id':
                    string = env._('Area (only if set on the entity itself)')
                elif fname == 'display_area_id':
                    string = column_label(Model, fname)
            result.append({'name': fname, 'string': string, 'type': field.type})
        if columns:
            result += [{'name': name, 'string': column_label(Model, name), 'type': 'char'}
                       for name in computed_columns(Model)]
            result.sort(key=lambda column: column['string'].lower())
        return result

    @http.route('/woow_snippet/check_filter', type='json', auth='user',
                website=True)
    def check_filter(self, model_name, domain='[]'):
        """Return ``{'problem': False}`` when the data endpoints accept the
        filter, otherwise what is wrong with it in words for the designer."""
        self._check_designer()
        self._validate_model(model_name)
        return {'problem': explain_domain(domain, self._designer_env()[model_name])}

    # ------------------------------------------------------------------
    # Data endpoints (auth='user', logged-in user's own environment)
    # ------------------------------------------------------------------

    @http.route('/woow_snippet/stat', type='json', auth='user',
                website=True, readonly=True)
    def get_stat(self, model_name, operation='count', field_name='',
                 group_by='', domain='[]', sub_type='default',
                 target_value=100, threshold_warning=50,
                 threshold_danger=25, previous_value=0):
        """Return aggregated stat data for the Stat Card snippet."""
        if self._is_app_missing(model_name):
            return {'empty': 'no_module'}
        Model = self._get_model(model_name)
        if operation not in _VALID_OPERATIONS:
            raise UserError(_('Invalid operation: %(operation)s', operation=repr(operation)))
        if sub_type not in _VALID_SUB_TYPES:
            sub_type = 'default'
        parsed_domain = parse_domain(domain, Model)

        if operation == 'count' or not field_name:
            value = Model.search_count(parsed_domain)
        elif operation == 'count_distinct':
            check_field(Model, field_name, purpose=_('stat field'),
                        types=GROUPABLE_TYPES | NUMERIC_TYPES)
            [(value,)] = Model._read_group(
                parsed_domain, aggregates=[f'{field_name}:count_distinct'])
        else:
            types = MINMAX_TYPES if operation in ('min', 'max') \
                else NUMERIC_TYPES
            check_field(Model, field_name, purpose=_('stat field'), types=types)
            [(value,)] = Model._read_group(
                parsed_domain, aggregates=[f'{field_name}:{operation}'])
        empty = False
        if not value and (value is None or value is False
                          or not Model.search_count(parsed_domain, limit=1)):
            # Nothing to count or to compute: the card says so, a bare zero
            # would look like a measured value.
            empty = empty_reason(request.env, model_name)
        if value is None or value is False:
            value = 0
        elif isinstance(value, datetime):
            value = datetime_label(request.env, value)

        # Group-by breakdown (bounded number of groups)
        breakdown = []
        group_by = available_field(Model, group_by)
        if group_by:
            check_field(Model, group_by, purpose=_('group by'),
                        types=GROUPABLE_TYPES)
            # The lines show the same figure as the card.
            use_count = operation == 'count' or not field_name
            groups = Model.read_group(
                parsed_domain,
                [] if use_count else [f'woow_value:{operation}({field_name})'],
                [group_by], limit=_MAX_GROUPS)
            for g in groups:
                if use_count:
                    number = g.get(f'{group_by}_count', g.get('__count', 0))
                else:
                    number = g['woow_value']
                    if number is None or number is False:
                        number = '—'  # no record of the group has a value
                    elif isinstance(number, datetime):
                        number = datetime_label(request.env, number)
                breakdown.append({
                    'label': group_label(Model, group_by, g.get(group_by)),
                    'value': number,
                })

        target_value = to_float(target_value, 100) or 100
        previous_value = to_float(previous_value, 0)
        numeric_value = value if isinstance(value, (int, float)) else 0

        result = {
            'value': value,
            'model_label': request.env['ir.model']._get(model_name).name
                           or model_name,
            'sub_type': sub_type,
            'breakdown': breakdown,
            'empty': empty,
            'stale': stale_notice(request.env, model_name),
        }
        if sub_type == 'progress':
            result['target'] = target_value
            result['percent'] = round(numeric_value / target_value * 100, 1)
        elif sub_type == 'trend':
            delta = numeric_value - previous_value
            result['delta'] = delta
            result['delta_percent'] = (
                round(delta / previous_value * 100, 1) if previous_value else 0
            )
        elif sub_type == 'threshold':
            result['target'] = target_value
            threshold_warning = to_float(threshold_warning, 50) or 50
            threshold_danger = to_float(threshold_danger, 25) or 25
            pct = round(numeric_value / target_value * 100, 1)
            result['percent'] = pct
            if pct >= threshold_warning:
                result['status'] = 'success'
            elif pct >= threshold_danger:
                result['status'] = 'warning'
            else:
                result['status'] = 'danger'

        return result

    @http.route('/woow_snippet/chart', type='json', auth='user',
                website=True, readonly=True)
    def get_chart(self, model_name, chart_type='bar', label_field='',
                  value_field='', domain='[]', gauge_max=100,
                  series_field=''):
        """Return aggregated chart data for the Chart snippet."""
        if self._is_app_missing(model_name):
            return {'empty': 'no_module'}
        Model = self._get_model(model_name)
        parsed_domain = parse_domain(domain, Model)
        if chart_type not in _VALID_CHART_TYPES:
            chart_type = 'bar'
        gauge_max = to_float(gauge_max, 100) or 100

        if not label_field or not value_field:
            return {'labels': [], 'datasets': []}

        label_field = available_field(Model, label_field)
        series_field = available_field(Model, series_field)
        check_field(Model, label_field, purpose=_('label field'),
                    types=GROUPABLE_TYPES)
        # Use the record count when value_field is 'id' / '__count'.
        use_count = value_field in ('id', '__count')
        if not use_count:
            check_field(Model, value_field, purpose=_('value field'),
                        types=NUMERIC_TYPES)
        agg_fields = [] if use_count else [value_field]

        def _extract_value(group, groupby_field):
            """Get the numeric value from a read_group result dict."""
            if use_count:
                count_key = f'{groupby_field}_count'
                return group.get(count_key, group.get('__count', 0)) or 0
            return group.get(value_field, 0) or 0

        if series_field:
            check_field(Model, series_field, purpose=_('series field'),
                        types=GROUPABLE_TYPES)
            groups = Model.read_group(
                parsed_domain, agg_fields, [label_field, series_field],
                lazy=False, limit=_MAX_SERIES_GROUPS,
            )

            labels = {}  # group key -> text
            series_names = {}
            series_data = {}
            for g in groups:
                lbl_value, ser_value = g.get(label_field), g.get(series_field)
                lbl, ser = group_key(lbl_value), group_key(ser_value)
                if lbl not in labels:
                    if len(labels) >= _MAX_GROUPS:
                        continue
                    labels[lbl] = group_label(Model, label_field, lbl_value)
                if ser not in series_names:
                    if len(series_names) >= _MAX_GROUPS:
                        continue
                    series_names[ser] = group_label(Model, series_field, ser_value)
                series_data.setdefault(ser, {})[lbl] = _extract_value(
                    g, label_field)

            datasets = [{
                'label': series_names[ser],
                'data': [data_map.get(lbl, 0) for lbl in labels],
            } for ser, data_map in series_data.items()]

            return {
                'labels': list(labels.values()),
                'datasets': datasets,
                'chart_type': chart_type,
                'gauge_max': gauge_max,
                'empty': not labels and empty_reason(request.env, model_name),
                'stale': stale_notice(request.env, model_name),
            }

        # Single series
        groups = Model.read_group(parsed_domain, agg_fields, [label_field],
                                  limit=_MAX_GROUPS)
        labels = []
        data = []
        for g in groups:
            labels.append(group_label(Model, label_field, g.get(label_field)))
            data.append(_extract_value(g, label_field))

        value_label = _('Count') if use_count \
            else Model._fields[value_field]._description_string(request.env)
        return {
            'labels': labels,
            'datasets': [{'label': value_label or value_field, 'data': data}],
            'chart_type': chart_type,
            'gauge_max': gauge_max,
            'empty': not labels and empty_reason(request.env, model_name),
            'stale': stale_notice(request.env, model_name),
        }

    @http.route('/woow_snippet/data_table', type='json', auth='user',
                website=True, readonly=True)
    def get_data_table(self, model_name, field_names='', domain='[]',
                       offset=0, limit=25, sort_field='', sort_order='asc',
                       search_term=''):
        """Return paginated table data for the Data Table snippet."""
        if self._is_app_missing(model_name):
            return {'empty': 'no_module'}
        Model = self._get_model(model_name)
        parsed_domain = parse_domain(domain, Model)

        if not isinstance(field_names, str):
            raise UserError(_('Invalid field list'))
        fields = [available_field(Model, f.strip()) for f in field_names.split(',') if f.strip()]
        if not fields:
            return {'columns': [], 'rows': [], 'total': 0}
        if len(fields) > _MAX_TABLE_FIELDS:
            raise UserError(_('Too many fields'))

        # Build column metadata: every requested field must be readable by
        # the visitor (no ``groups``); display may use non-stored fields.
        # A technical field is left out, so that a table saved earlier keeps
        # showing its other columns.
        columns = []
        valid_fields = []
        hidden_columns = []
        computed = computed_columns(Model)
        for fname in dict.fromkeys(fields):
            if fname in computed:
                columns.append({'name': fname, 'string': column_label(Model, fname),
                                'type': 'char', 'sortable': False})
                valid_fields.append(fname)
                continue
            if fname in Model._fields and is_sensitive(Model._fields[fname], Model.env):
                hidden_columns.append(fname)
                continue
            field = check_field(Model, fname, stored=False,
                                purpose=_('column'))
            columns.append({
                'name': fname,
                'string': column_label(Model, fname),
                'type': field.type,
                # x2many fields are stored in another table: no ORDER BY
                'sortable': bool(field.store and field.column_type),
            })
            valid_fields.append(fname)
        if not columns:
            return {'columns': [], 'rows': [], 'total': 0,
                    'hidden_columns': hidden_columns}

        # Free-text search across stored char/text/html fields
        if search_term:
            if not is_text(search_term):
                raise UserError(_('Invalid search term'))
            search_term = search_term[:_MAX_SEARCH_TERM]
            search_domains = []
            for fname in valid_fields:
                if fname in computed:
                    continue
                field = Model._fields[fname]
                if field.store and field.type in ('char', 'text', 'html'):
                    search_domains.append([(fname, 'ilike', search_term)])
            if search_domains:
                parsed_domain = expression.AND([
                    parsed_domain, expression.OR(search_domains),
                ])

        # Sorting (displayed fields with a column only)
        order = None
        if any(c['name'] == sort_field and c['sortable'] for c in columns):
            so = sort_order if sort_order in _VALID_SORT_ORDERS else 'asc'
            order = f'{sort_field} {so}'

        offset = to_int(offset, 0, 0, _MAX_OFFSET)
        limit = to_int(limit, 25, 1, _MAX_TABLE_LIMIT)

        total = Model.search_count(parsed_domain)
        records = Model.search(parsed_domain, offset=offset, limit=limit,
                               order=order)

        stale_hosts = self._stale_instances(records.sudo().ha_instance_id) \
            if 'woow_status' in computed and 'woow_status' in valid_fields else {}
        rows = []
        for rec in records:
            row = {'id': rec.id}
            for fname in valid_fields:
                if fname in computed:
                    row[fname] = computed[fname](
                        rec, rec.sudo().ha_instance_id.id in stale_hosts)
                else:
                    row[fname] = self._display_value(rec, fname)
            rows.append(row)
        if model_name == 'ha.instance' and 'websocket_status' in valid_fields:
            # An open connection alone does not mean that data arrives.
            stale = self._stale_instances(records)
            for record, row in zip(records, rows):
                if record.id in stale and record.websocket_status == 'connected':
                    row['websocket_status'] = _(
                        '%(status)s (data may be outdated)', status=row['websocket_status'])

        return {
            'columns': columns,
            'rows': rows,
            'total': total,
            'offset': offset,
            'limit': limit,
            'hidden_columns': hidden_columns,
            'empty': not total and not search_term
                     and empty_reason(request.env, model_name),
            'stale': stale_notice(request.env, model_name),
        }

    def _display_value(self, record, fname):
        """Serialise one field value the way ``read`` would: many2one
        values show the display name (like core ``convert_to_read``),
        x2many values only when the visitor may read the comodel, selection
        and boolean values their text in the page language, date-times in
        the visitor's time zone and format."""
        field = record._fields[fname]
        val = record[fname]
        if field.type == 'many2one':
            return val.sudo().display_name if val else False
        if field.type in ('one2many', 'many2many'):
            try:
                return ', '.join(val.mapped('display_name'))
            except AccessError:
                return ''
        if field.type == 'selection' and val:
            return selection_label(record.env, field, val)
        if field.type == 'boolean':
            return _('Yes') if val else _('No')
        if field.type == 'datetime' and val:
            return datetime_label(record.env, val)
        if fname == 'entity_state' and record._name.startswith('ha.'):
            return state_text(record.env, val)
        if field.type == 'float':
            return round(val, 6)  # no remainder of a computation
        return val
