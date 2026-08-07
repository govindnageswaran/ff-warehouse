---
title: Draft Board
---

# Draft board

```sql board
select
    row_number() over (order by consensus_rank) as rk,
    full_name,
    position,
    team_code,
    bye_week,
    ranks_above_replacement,
    rank_stdev
from ff.draft_board
where not is_rostered
  and '${inputs.pos.value}' in ('All', position)
order by consensus_rank
```

<Dropdown name=pos title="Position" defaultValue="All">
    <DropdownOption value="All" />
    <DropdownOption value="QB" />
    <DropdownOption value="RB" />
    <DropdownOption value="WR" />
    <DropdownOption value="TE" />
</Dropdown>

<DataTable data={board} rows=25 search=true>
    <Column id=rk title="Rank" />
    <Column id=full_name title="Player" />
    <Column id=position title="Pos" />
    <Column id=team_code title="Team" />
    <Column id=bye_week title="Bye" />
    <Column id=ranks_above_replacement title="RAR" />
    <Column id=rank_stdev title="Disagreement" fmt='0.0' />
</DataTable>

**Disagreement** is the standard deviation of expert rankings. Low means
consensus; high means the experts split. Those are the picks where your own
read matters — and where value is available if you're right.

**RAR** is ranks above replacement: how many spots this player sits above the
last startable player at his position, given a 12-team league.

# Usage risers

```sql risers
select full_name, position, team_code, opp_share_l4, trend, ppr_l4, adds_24h
from ff.waiver_board
order by trend desc
```

<DataTable data={risers} rows=15 />

Sorted by usage trend, not points. High trend with **low** adds means the rest
of the fantasy world hasn't caught on yet.