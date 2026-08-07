-- Warn when a completed week's fantasy points change after initial load.
-- Not an error: corrections are legitimate. But you should know.
{{ config(severity='warn') }}

select player_week_key, count(distinct fantasy_points_ppr) as versions
from {{ ref('fct_player_week') }}
group by 1
having count(distinct fantasy_points_ppr) > 1