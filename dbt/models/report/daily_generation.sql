select
    local_date,
    technology,
    source_group,
    is_renewable,
    generation_mwh,
    100.0 * generation_mwh / nullif(sum(generation_mwh) over (partition by local_date), 0) as share_pct
from {{ ref('generation_daily') }}
