SELECT
    l.hadm_id,
    l.subject_id,
    l.itemid AS lab_code,
    l.charttime AS charttime,
    SAFE_CAST(l.valuenum AS FLOAT64) AS value
FROM `physionet-data.mimiciv_3_1_hosp.labevents` AS l
WHERE l.hadm_id IS NOT NULL
  AND l.charttime IS NOT NULL
  AND l.valuenum IS NOT NULL
ORDER BY l.hadm_id, l.charttime, l.itemid;
