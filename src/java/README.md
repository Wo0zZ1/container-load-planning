# План погрузки контейнерного поезда

Java 17+, Python 3.12+, SQLite 3.50.1.

## Запуск

Откройте PowerShell в корне проекта или распакованного архива. Для повторного развёртывания выберите новое имя файла БД.

```powershell
New-Item -ItemType Directory -Force src/java/out | Out-Null
$maven = 'https://repo.maven.apache.org/maven2'
Invoke-WebRequest "$maven/org/xerial/sqlite-jdbc/3.50.1.0/sqlite-jdbc-3.50.1.0.jar" -OutFile src/java/out/sqlite-jdbc.jar
Invoke-WebRequest "$maven/org/slf4j/slf4j-api/2.0.17/slf4j-api-2.0.17.jar" -OutFile src/java/out/slf4j-api.jar
$cp = 'src/java/out;src/java/out/*'
$sources = (Get-ChildItem src/java -Filter '*.java').FullName
javac --release 17 -encoding UTF-8 -d src/java/out $sources
python -c "import sqlite3; from pathlib import Path; db=sqlite3.connect('src/java/out/demo.sqlite'); db.executescript(Path('db/schema.sql').read_text(encoding='utf-8')); db.executescript(Path('db/seed.sql').read_text(encoding='utf-8')); db.close()"
java '-Dfile.encoding=UTF-8' -cp $cp Main db src/java/out/demo.sqlite 2041
```

Для поезда 2041 программа распределит 17 контейнеров, получит 24 из 25 ДФЭ (96%) и выведет ID плана. Подставьте его вместо `ID_ПЛАНА`.

```powershell
java '-Dfile.encoding=UTF-8' -cp $cp Main show src/java/out/demo.sqlite ID_ПЛАНА
python -m sqlite3 src/java/out/demo.sqlite 'SELECT count(*) FROM placement;'
```

После первого расчёта в таблице `placement` будет 17 строк. Остальные запросы для проверки находятся в `db/queries.sql`.

## Тесты

```powershell
javac --release 17 -encoding UTF-8 -cp src/java/out -d src/java/out src/java/tests/PlannerTest.java
java '-Dfile.encoding=UTF-8' -cp src/java/out PlannerTest src/java/train_2041.json
$env:KT4_JAVA = (Get-Command java.exe).Source
python src/java/tests/integration_test.py $cp
```

Должны пройти 42 проверки Java и 10 сценариев с БД. Сценарии и результаты записаны в `tests/test_cases.md`.
