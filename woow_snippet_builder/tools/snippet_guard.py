"""Input validation shared by the public WoOW snippet endpoints and the
Dynamic Content filter rendering.

Everything in here works on values that come straight from an anonymous
website visitor, so the rules are deliberately strict:

* fields must exist on the model, must not start with ``_``, must not be
  restricted by ``groups``, must not be a technical field of
  ``SENSITIVE_FIELDS`` and (when used in a domain, a group-by, an
  aggregate or an ORDER BY) must be stored;
* domains are parsed with :func:`ast.literal_eval` (never ``safe_eval``),
  may only contain ``'&'``, ``'|'``, ``'!'`` and ``(field, operator, value)``
  leaves, never dotted paths, and only whitelisted operators;
* numbers coming from the request are converted without raising (and
  without accepting ``nan`` / ``inf``).

All rejections raise :class:`odoo.exceptions.UserError`, which the JSON-RPC
layer turns into a regular error response (logged as a warning, not as a
server error).
"""
import ast
import math
import re

from odoo import fields as odoo_fields
from odoo.exceptions import UserError
from odoo.osv import expression

# Operators accepted in visitor supplied domains.
DOMAIN_OPERATORS = frozenset({
    '=', '!=', '>', '>=', '<', '<=', 'in', 'not in', 'ilike', 'like',
})
LOGIC_OPERATORS = frozenset({'&', '|', '!'})
_RELATIONAL_OPERATORS = frozenset({'=', '!=', 'in', 'not in'})
_LIKE_OPERATORS = frozenset({'like', 'ilike'})
_LIST_OPERATORS = frozenset({'in', 'not in'})

MAX_DOMAIN_CHARS = 4000
MAX_DOMAIN_ITEMS = 64
MAX_IN_VALUES = 500

NUMERIC_TYPES = frozenset({'integer', 'float', 'monetary'})
MINMAX_TYPES = NUMERIC_TYPES | {'date', 'datetime'}
GROUPABLE_TYPES = frozenset({
    'char', 'selection', 'boolean', 'integer', 'many2one', 'many2many',
    'date', 'datetime',
})
RELATIONAL_TYPES = frozenset({'many2one', 'one2many', 'many2many'})
TEXT_TYPES = frozenset({'char', 'text', 'html', 'selection'})
# Types that can never be searched / displayed through the snippets.
BLOCKED_TYPES = frozenset({
    'binary', 'image', 'serialized', 'properties', 'properties_definition',
    'json', 'reference', 'many2one_reference',
})


# Technical fields that are never content of a website, whatever the model and
# the rights of the reader: keys, addresses of internal systems, identifiers.
SENSITIVE_FIELDS = frozenset({
    'access_token', 'api_url', 'ws_url', 'last_api_url', 'ha_instance_uuid',
    'serial_number', 'configuration_url', 'attributes_str',
})
_SENSITIVE_NAME = re.compile(
    r'token|passw|secret|credential|api_?key|private_?key', re.IGNORECASE)
# Words that are only telling in the name of a custom field: modules of Odoo
# also use them for other things (the ``key`` of a page).
_SENSITIVE_CUSTOM_NAME = re.compile(
    r'^x_(?:.*_)?(?:keys?|pin|otp|totp|hmac|salt|hash|signature|webhook|bearer|cookies?|session)(?:_|$)',
    re.IGNORECASE)

# Range of the integer columns and record ids in PostgreSQL.
_INT_MIN, _INT_MAX = -2 ** 31, 2 ** 31 - 1


def _reject(message):
    raise UserError(message)


def _is_sensitive_name(name):
    return bool(name in SENSITIVE_FIELDS or _SENSITIVE_NAME.search(name)
                or _SENSITIVE_CUSTOM_NAME.search(name))


def _field_at(registry, model_name, path):
    """The field at the end of a dotted ``path``, ``None`` when there is none."""
    field = None
    for name in path.split('.'):
        model = registry.get(model_name)
        field = model._fields.get(name) if model is not None else None
        if field is None:
            return None
        model_name = field.comodel_name
    return field


def is_sensitive(field, env):
    """Whether ``field`` is a technical field by its name, or takes its value
    from one, directly or over other fields: as its copy or by its declared
    dependencies.  Each field is looked at once, so a circle ends."""
    registry = env.registry
    seen, to_check = set(), [field]
    while to_check:
        field = to_check.pop()
        if not field or field in seen:
            continue
        seen.add(field)
        if _is_sensitive_name(field.name):
            return True
        paths = list(registry.field_depends.get(field, ()))
        if isinstance(field.related, str):
            paths.append(field.related)
        if any(_is_sensitive_name(name) for path in paths for name in path.split('.')):
            return True
        to_check.append(field.related_field)
        to_check.extend(_field_at(registry, field.model_name, path) for path in paths)
    return False


def check_field(model, fname, *, stored=True, types=None, purpose=None):
    """Return the field object of ``model`` named ``fname`` or raise.

    :param stored: require a stored (database) column
    :param types: optional set of accepted field types
    :param purpose: (translated) name of the parameter, used in the messages
    """
    _ = model.env._
    purpose = purpose or _('field')
    if not isinstance(fname, str) or not fname or fname.startswith('_') \
            or '.' in fname:
        _reject(_('Invalid %(purpose)s: %(field)s', purpose=purpose, field=repr(fname)))
    field = model._fields.get(fname)
    if field is None:
        _reject(_('Unknown %(purpose)s %(field)s on %(model)s',
                  purpose=purpose, field=repr(fname), model=model._name))
    if field.groups:
        _reject(_('Field %(field)s is restricted and cannot be used',
                  field=repr(fname)))
    if field.type in BLOCKED_TYPES or is_sensitive(field, model.env):
        _reject(_('Field %(field)s cannot be used', field=repr(fname)))
    if stored and not field.store:
        _reject(_('Field %(field)s is not stored and cannot be used as %(purpose)s',
                  field=repr(fname), purpose=purpose))
    if types is not None and field.type not in types:
        _reject(_('Field %(field)s (%(type)s) cannot be used as %(purpose)s',
                  field=repr(fname), type=field.type, purpose=purpose))
    return field


def is_text(value):
    """Whether ``value`` is a text that PostgreSQL can store."""
    try:
        return isinstance(value, str) and b'\0' not in value.encode()
    except UnicodeEncodeError:
        return False


def _is_scalar(value):
    if isinstance(value, str):
        return is_text(value)
    if value is None or isinstance(value, (bool, int)):
        return True
    return isinstance(value, float) and math.isfinite(value)


def _check_value(env, field, operator, value):
    """Check that ``value`` is a plain literal that fits the field type."""
    _ = env._
    if operator in _LIST_OPERATORS:
        if not isinstance(value, (list, tuple)):
            value = [value]
        if len(value) > MAX_IN_VALUES:
            _reject(_('Too many values in domain'))
        values = list(value)
    else:
        if isinstance(value, (list, tuple)):
            _reject(_('Operator %(operator)s does not accept a list',
                      operator=repr(operator)))
        values = [value]

    for val in values:
        if not _is_scalar(val):
            _reject(_('Unsupported value in domain'))
        if field.type in RELATIONAL_TYPES:
            # Only compare record ids: string values would trigger a
            # name_search on the comodel (possibly through auto_join).
            if operator not in _RELATIONAL_OPERATORS:
                _reject(_('Operator %(operator)s not allowed on relational field',
                          operator=repr(operator)))
            if isinstance(val, str) or isinstance(val, float):
                _reject(_('Relational fields can only be compared to ids'))
            if val is not None and not _INT_MIN <= val <= _INT_MAX:
                _reject(_('Unsupported value in domain'))
        elif operator in _LIKE_OPERATORS:
            if field.type not in TEXT_TYPES or not isinstance(val, str):
                _reject(_('Operator %(operator)s needs a text field and value',
                          operator=repr(operator)))
        elif field.type in ('date', 'datetime'):
            if val is None or val is False:
                continue
            if not isinstance(val, str):
                _reject(_('Date values must be strings'))
            try:
                if field.type == 'date':
                    odoo_fields.Date.to_date(val)
                else:
                    odoo_fields.Datetime.to_datetime(val)
            except (ValueError, TypeError):
                _reject(_('Invalid date value in domain'))
        elif field.type in NUMERIC_TYPES:
            if isinstance(val, str):
                _reject(_('Numeric fields need numeric values'))
            if isinstance(val, int) and not _INT_MIN <= val <= _INT_MAX \
                    and (field.type == 'integer' or abs(val) >= 10 ** 300):
                _reject(_('Unsupported value in domain'))
        elif field.type == 'boolean':
            if not isinstance(val, bool) and val is not None:
                _reject(_('Boolean fields need boolean values'))
        else:  # char / text / html / selection
            if not isinstance(val, (str, bool)) and val is not None:
                _reject(_('Text fields need text values'))
    return value


def parse_domain(domain, model, allowed_fields=None):
    """Parse and validate a visitor supplied domain.

    :param domain: a string (``"[('name', '=', 'x')]"``) or a list
    :param model: the (non-sudo) model the domain applies to
    :param allowed_fields: optional collection restricting the leaf fields
    :return: a normalized domain list (``[]`` when empty)
    """
    _ = model.env._
    if domain in (None, False, '', '[]'):
        return []
    if isinstance(domain, str):
        if len(domain) > MAX_DOMAIN_CHARS:
            _reject(_('Domain is too long'))
        try:
            domain = ast.literal_eval(domain.strip())
        except (ValueError, SyntaxError, TypeError, MemoryError,
                RecursionError):
            _reject(_('Invalid domain'))
    if not isinstance(domain, (list, tuple)):
        _reject(_('Invalid domain'))
    if not domain:
        return []
    if len(domain) > MAX_DOMAIN_ITEMS:
        _reject(_('Domain is too long'))

    result = []
    for item in domain:
        if isinstance(item, str):
            if item not in LOGIC_OPERATORS:
                _reject(_('Invalid domain operator %(operator)s', operator=repr(item)))
            result.append(item)
            continue
        if not isinstance(item, (list, tuple)) or len(item) != 3:
            _reject(_('Invalid domain leaf'))
        fname, operator, value = item
        if not isinstance(operator, str) or operator not in DOMAIN_OPERATORS:
            _reject(_('Operator %(operator)s is not allowed', operator=repr(operator)))
        if not isinstance(fname, str) or '.' in fname:
            _reject(_('Related (dotted) paths are not allowed in domains'))
        if allowed_fields is not None and fname not in allowed_fields:
            _reject(_('Field %(field)s is not allowed in this domain',
                      field=repr(fname)))
        field = check_field(model, fname, stored=True, purpose=_('domain field'))
        value = _check_value(model.env, field, operator, value)
        result.append((fname, operator, value))

    try:
        return expression.normalize_domain(result)
    except (ValueError, AssertionError):
        _reject(_('Invalid domain'))


def explain_domain(domain, model):
    """``False`` when :func:`parse_domain` accepts ``domain``, otherwise the
    reason in words for the person who builds the filter."""
    _ = model.env._
    try:
        parse_domain(domain, model)
        return False
    except UserError as error:
        reason = str(error)
    if isinstance(domain, str) and len(domain) <= MAX_DOMAIN_CHARS:
        try:
            domain = ast.literal_eval(domain.strip())
        except (ValueError, SyntaxError, TypeError, MemoryError, RecursionError):
            return _('The filter is not written correctly, or it depends on the current date or '
                     'user ("is within"). Use fixed values, for example "is between" two dates.')
    names = {
        'not ilike': _('does not contain'), 'not like': _('does not contain'),
        '=ilike': _('starts with / ends with'), '=like': _('starts with / ends with'),
        'child_of': _('child of'), 'parent_of': _('parent of'),
        'any': _('matches'), 'not any': _('matches none of'),
    }
    for item in domain if isinstance(domain, (list, tuple)) else ():
        if not isinstance(item, (list, tuple)) or len(item) != 3:
            continue
        fname, operator, _value = item
        if isinstance(fname, str) and '.' in fname:
            return _('"%(field)s" is a field of a linked record. Choose a field of the model itself.',
                     field=fname)
        if isinstance(operator, str) and operator in names:
            return _('The condition "%(condition)s" cannot be used on a website page. Use for '
                     'example "contains", "is in" or "is not in".', condition=names[operator])
    return reason


def to_int(value, default, minimum=None, maximum=None):
    """Convert a request value into a bounded int without raising."""
    if isinstance(value, bool):
        number = default
    elif isinstance(value, int):
        number = value
    elif isinstance(value, float) and math.isfinite(value):
        number = int(value)
    elif isinstance(value, str) and value.strip().lstrip('-').isdigit() \
            and len(value.strip()) <= 12:
        number = int(value.strip())
    else:
        number = default
    if minimum is not None:
        number = max(minimum, number)
    if maximum is not None:
        number = min(maximum, number)
    return number


def to_float(value, default):
    """Convert a request value into a finite float (``nan``/``inf`` and
    garbage fall back to ``default``)."""
    if isinstance(value, bool) or value in (None, ''):
        return default
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return default
    if not math.isfinite(number):
        return default
    return number
