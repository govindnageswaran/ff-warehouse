{% macro normalize_name(col) %}
    trim(regexp_replace(
        regexp_replace(lower({{ col }}), '[^a-z ]', '', 'g'),
        '\s+(jr|sr|ii|iii|iv|v)$', '', 'g'
    ))
{% endmacro %}