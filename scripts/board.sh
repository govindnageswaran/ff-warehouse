select consensus_rank as rk, full_name, position as pos, team_code as tm,
       bye_week as bye, ranks_above_replacement as rar,
       rank_stdev as disagree, best_rank as best, worst_rank as worst
from main.mart_draft_board
where not is_rostered $FILTER
order by consensus_rank
limit 30