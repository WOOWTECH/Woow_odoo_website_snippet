"""Keep the output of the WoOW widgets out of the stored page markup.

A block saved in a page only holds its configuration (``data-*`` attributes,
classes and the texts written around the widget).  The widget draws the rest in
the browser of each visitor, inside one *content element* that is stored empty.

``strip_rendered_content`` empties these elements in a piece of markup and
``clean_stored_content`` applies it to everything a database already holds.
The markup is cut, never parsed and written back: all other characters stay as
they are, and broken markup is handled instead of refused.
"""
import logging
import re

from markupsafe import Markup
from psycopg2.extras import Json

from odoo.tools import SQL

_logger = logging.getLogger(__name__)

# Content element of the Stat Card, Chart and Data Table blocks.
CONTENT_CLASSES = frozenset({
    'woow_stat_content', 'woow_chart_content', 'woow_data_table_content',
})
# Dynamic Content uses the element of the native dynamic snippet, which is
# only ours inside one of our blocks.
DYNAMIC_BLOCK_CLASS = 's_woow_dynamic_content'
DYNAMIC_CONTENT_CLASS = 'dynamic_snippet_template'

_MARKERS = (*sorted(CONTENT_CLASSES), DYNAMIC_BLOCK_CLASS)
_VOID_TAGS = frozenset({
    'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link',
    'meta', 'param', 'source', 'track', 'wbr',
})
_RAW_TEXT_TAGS = frozenset({'script', 'style'})

_SKIPPED = r'<!--.*?(?:-->|\Z)|<!\[CDATA\[.*?(?:\]\]>|\Z)'
_TAG = r'<(?P<close>/?)(?P<tag>[a-zA-Z][^\s/>]*)(?P<attrs>%s)>'
_QUOTED = r'''(?:[^>"']|"[^"]*"|'[^']*')*'''
_WELL_QUOTED = re.compile(_QUOTED, re.DOTALL)
_TOKEN = re.compile(_SKIPPED + '|' + _TAG % _QUOTED, re.DOTALL)
# Second pass, for a quote that is missing in an earlier tag: a tag ends at the
# first ">".  Only closed elements with complete attributes are considered.
_LOOSE_TOKEN = re.compile(_SKIPPED + '|' + _TAG % r'[^<>]*', re.DOTALL)
_ATTRIBUTE = re.compile(
    r'''([^\s"'>/=]+)(?:\s*=\s*("[^"]*"|'[^']*'|[^\s"'>]+))?''')


def _classes(attributes):
    for match in _ATTRIBUTE.finditer(attributes):
        if match[1].lower() == 'class':
            return set((match[2] or '').strip('"\'').split())
    return set()


def _rendered_ranges(markup, token, second_pass):
    """Yield the (start, end) offsets of what the content elements hold.

    An element that is not closed ends with its parent, like in a browser.
    """
    stack = []  # open elements: (tag, inside a Dynamic Content block)
    content_depth = content_start = None
    position = 0
    while match := token.search(markup, position):
        position = match.end()
        tag = match['tag'] and match['tag'].lower()
        if not tag:
            continue
        if match['close']:
            depth = next((i for i in range(len(stack) - 1, -1, -1)
                          if stack[i][0] == tag), None)
            if depth is None:
                continue  # closes nothing
            if content_depth is not None and depth <= content_depth:
                if depth == content_depth or not second_pass:
                    yield content_start, match.start()
                content_depth = None
            del stack[depth:]
            continue
        if tag in _VOID_TAGS or match['attrs'].endswith('/'):
            continue
        if tag in _RAW_TEXT_TAGS:
            end = re.compile(r'</%s' % tag, re.IGNORECASE).search(markup, position)
            position = end.start() if end else len(markup)
        classes = _classes(match['attrs']) if content_depth is None else ()
        in_block = bool(stack and stack[-1][1]) or DYNAMIC_BLOCK_CLASS in classes
        is_content = CONTENT_CLASSES.intersection(classes) \
            or (in_block and DYNAMIC_CONTENT_CLASS in classes)
        if is_content and not (second_pass and not _WELL_QUOTED.fullmatch(match['attrs'])):
            content_depth, content_start = len(stack), match.end()
        stack.append((tag, in_block))
    if content_depth is not None and not second_pass:
        yield content_start, len(markup)


def _cut(markup, token, second_pass=False):
    parts, position = [], 0
    for start, end in _rendered_ranges(markup, token, second_pass):
        if markup[start:end].strip():
            parts.append(markup[position:start])
            position = end
    return ''.join(parts) + markup[position:] if parts else markup


def strip_rendered_content(markup):
    """Return ``markup`` with the content elements of the widgets emptied.

    Accepts the values Odoo stores in views and html fields (``str``,
    ``Markup``, ``bytes`` or an empty value) and returns the same type; the
    object itself is returned when there is nothing to remove.
    """
    if not markup:
        return markup
    if isinstance(markup, bytes):
        text = markup.decode('utf-8', 'surrogateescape')
        cleaned = strip_rendered_content(text)
        return markup if cleaned is text else cleaned.encode('utf-8', 'surrogateescape')
    text = str(markup)
    if not any(marker in text for marker in _MARKERS):
        return markup
    cleaned = _cut(_cut(text, _TOKEN), _LOOSE_TOKEN, second_pass=True)
    if cleaned == text:
        return markup
    return Markup(cleaned) if isinstance(markup, Markup) else cleaned


# ----------------------------------------------------------------------
# Content that is already stored
# ----------------------------------------------------------------------

def _existing_columns(cr, names):
    """{(table, column): SQL data type} of the ``names`` that are real tables."""
    cr.execute(SQL("""
        SELECT c.table_name, c.column_name, c.data_type
          FROM information_schema.columns c
          JOIN information_schema.tables t USING (table_schema, table_name)
         WHERE c.table_schema = current_schema AND t.table_type = 'BASE TABLE'
           AND (c.table_name, c.column_name) IN %s
      ORDER BY c.table_name, c.column_name
    """, tuple(names)))
    return {(table, column): kind for table, column, kind in cr.fetchall()}


def _html_columns(env):
    """Names of the columns of all stored html fields, custom ones included.

    While this module is being upgraded, the modules that depend on more
    modules are not loaded yet: their fields are found in ``ir_model_fields``.
    """
    names = {
        (model._table, field.name)
        for model in env.registry.values() if not model._abstract and model._auto
        for field in model._fields.values()
        if field.type == 'html' and field.store and field.column_type
    }
    env.cr.execute("SELECT model, name FROM ir_model_fields WHERE ttype = 'html' AND store")
    for model_name, field_name in env.cr.fetchall():
        model = env.registry.get(model_name)
        table = model._table if model is not None else model_name.replace('.', '_')
        names.add((table, field_name))
    return names


def _marked(column, markers=_MARKERS):
    return SQL('%s::text LIKE ANY(%s)', SQL.identifier(column),
               [f'%{marker}%' for marker in markers])


def _clean_column(cr, table, column, is_json, clean=None, markers=_MARKERS):
    """Clean one column; returns the number of changed and of failed records."""
    clean = clean or strip_rendered_content
    where = _marked(column, markers)
    if (table, column) == ('ir_ui_view', 'arch_db'):
        # The untouched views of this module hold a preview, never data.  A
        # copy of a view does hold data: it also keeps the name of the file
        # (``arch_fs``), but has no external identifier.
        where = SQL("""%s AND NOT (arch_updated IS NOT TRUE AND id IN (
                           SELECT res_id FROM ir_model_data
                            WHERE model = 'ir.ui.view' AND module = 'woow_snippet_builder'))""",
                    where)
    table_sql, column_sql = SQL.identifier(table), SQL.identifier(column)
    cr.execute(SQL('SELECT id FROM %s WHERE %s ORDER BY id', table_sql, where))
    changed = failed = 0
    for [record_id] in cr.fetchall():
        try:
            with cr.savepoint(flush=False):
                cr.execute(SQL('SELECT %s FROM %s WHERE id = %s',
                               column_sql, table_sql, record_id))
                [value] = cr.fetchone()
                if is_json:  # one value per language
                    if not isinstance(value, dict):
                        continue
                    cleaned = {key: clean(text) if isinstance(text, str) else text
                               for key, text in value.items()}
                else:
                    cleaned = clean(value)
                if cleaned == value:
                    continue
                cr.execute(SQL('UPDATE %s SET %s = %s WHERE id = %s',
                               table_sql, column_sql,
                               Json(cleaned) if is_json else cleaned, record_id))
                changed += 1
        except Exception:  # noqa: BLE001 the other records must still be cleaned
            failed += 1
    return changed, failed


def _count_histories(cr):
    """Records whose editing history mentions one of the blocks.  A history is
    a chain of patches, so an entry cannot be changed on its own."""
    cr.execute("""
        SELECT table_name FROM information_schema.columns
         WHERE table_schema = current_schema AND column_name = 'html_field_history'
    """)
    total = 0
    for [table] in cr.fetchall():
        cr.execute(SQL('SELECT COUNT(*) FROM %s WHERE %s',
                       SQL.identifier(table), _marked('html_field_history')))
        total += cr.fetchone()[0]
    return total


def clean_stored_content(env):
    """Empty the content elements of the widgets in everything the database
    holds: views (pages, website copies, saved blocks, in every language, with
    their previous version) and html fields of any model.

    Can be run again at any time.  Only numbers are logged.

    :return: ``{'table.column': number of changed records}``
    """
    env.flush_all()
    result, failures = {}, 0
    columns = _html_columns(env) | {('ir_ui_view', 'arch_db'), ('ir_ui_view', 'arch_prev')}
    for (table, column), kind in _existing_columns(env.cr, columns).items():
        name = f'{table}.{column}'
        try:
            with env.cr.savepoint(flush=False):
                changed, failed = _clean_column(env.cr, table, column, kind == 'jsonb')
        except Exception as error:  # noqa: BLE001 never stop an upgrade
            _logger.warning('Rendered widget content: %s was skipped (%s)',
                            name, type(error).__name__)
            failures += 1
            continue
        failures += failed
        if changed:
            result[name] = changed
            _logger.info('Rendered widget content removed from %s: %d record(s)',
                         name, changed)
    env.invalidate_all(flush=False)
    env.registry.clear_cache('templates')
    try:
        with env.cr.savepoint(flush=False):
            histories = _count_histories(env.cr)
    except Exception as error:  # noqa: BLE001
        _logger.warning('Editing histories were not checked (%s)', type(error).__name__)
        histories = 0
    if histories:
        _logger.warning('%d record(s) have an editing history that mentions WoOW '
                        'blocks; histories are not changed', histories)
    if failures:
        _logger.warning('Rendered widget content: %d item(s) could not be cleaned', failures)
    _logger.info('Rendered widget content removed from %d record(s) in total',
                 sum(result.values()))
    return result
