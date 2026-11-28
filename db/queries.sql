PRAGMA foreign_keys = ON;
SELECT sqlite_version() AS sqlite_version;
PRAGMA integrity_check;
PRAGMA foreign_key_check;

-- Состав демонстрационного поезда. Порядок совпадает с порядком обхода Java.
SELECT tp.order_no, p.number AS platform, p.model_code, p.stops_layout
FROM train_platform AS tp
JOIN platform AS p ON p.number = tp.platform_number
WHERE tp.train_number = '2041'
ORDER BY tp.order_no;

-- Входные данные, требующие отклонения в Java.
SELECT c.number, c.gross_mass, t.max_gross_mass
FROM container AS c
JOIN container_type AS t ON t.code = c.type_code
WHERE c.gross_mass > t.max_gross_mass
ORDER BY c.number;

-- План остается в этой выборке, даже когда размещений нет.
SELECT lp.id, lp.train_number, lp.created_at, count(pl.container_number) AS placements
FROM load_plan AS lp
LEFT JOIN placement AS pl ON pl.plan_id = lp.id
GROUP BY lp.id
ORDER BY lp.created_at, lp.id;

-- Платформы, места и контейнеры сохранённых планов.
SELECT lp.id AS plan_id, tp.order_no, pl.platform_number, pl.slot_no, pl.container_number
FROM load_plan AS lp
JOIN placement AS pl ON pl.plan_id = lp.id
JOIN train_platform AS tp
    ON tp.train_number = lp.train_number AND tp.platform_number = pl.platform_number
ORDER BY lp.id, tp.order_no, pl.slot_no;

-- Контроль межтабличных условий. Для планов, рассчитанных Java, результат пуст.
SELECT pl.plan_id, pl.container_number, pl.platform_number
FROM placement AS pl
JOIN load_plan AS lp ON lp.id = pl.plan_id
JOIN train AS t ON t.number = lp.train_number
JOIN container AS c ON c.number = pl.container_number
LEFT JOIN train_platform AS tp
    ON tp.train_number = lp.train_number AND tp.platform_number = pl.platform_number
WHERE c.request_id <> t.request_id OR tp.train_number IS NULL
ORDER BY pl.plan_id, pl.container_number;

-- План запроса, которым JDBC выбирает контейнеры заявки.
EXPLAIN QUERY PLAN
SELECT number FROM container WHERE request_id = 1 ORDER BY number;
