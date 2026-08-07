{% snapshot snap_player_status %}
{{
    config(
      target_schema='snapshots',
      unique_key='sleeper_id',
      strategy='check',
      check_cols=['injury_status', 'depth_chart_order', 'team_code', 'status'],
    )
}}

select 
    sleeper_id,
    team_code,
    status,
    injury_status,
    depth_chart_order
from {{ ref('stg_sleeper_players')}}

{% endsnapshot %}