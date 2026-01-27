SELECT
    a.hadm_id,
    b.first_race,
    a.itemid,
    EXTRACT(YEAR FROM a.charttime) AS chartyear,
    EXTRACT(HOUR FROM a.charttime) AS charthour,
    TIMESTAMP_DIFF(a.charttime, adm_charttime_min.min_charttime, DAY) AS charttime_diff_days,
    SAFE_CAST(a.valuenum AS FLOAT64) as valuenum
FROM `physionet-data.mimiciv_3_1_hosp.labevents` AS a
LEFT JOIN (
    SELECT
        hadm_id,
        MIN(charttime) AS min_charttime
    FROM `physionet-data.mimiciv_3_1_hosp.labevents`
    GROUP BY hadm_id
) AS adm_charttime_min ON a.hadm_id = adm_charttime_min.hadm_id
LEFT JOIN
 (
    SELECT
        subject_id,
        (ARRAY_AGG(race ORDER BY race))[OFFSET(0)] AS first_race
    FROM `physionet-data.mimiciv_3_1_hosp.admissions`
    group by subject_id
) AS b ON a.subject_id = b.subject_id
WHERE a.hadm_id IS NOT NULL
ORDER BY a.hadm_id, a.charttime;