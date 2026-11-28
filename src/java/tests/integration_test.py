"""Проверки КТ4. Запуск из корня проекта описан в src/java/README.md."""

from datetime import datetime, timedelta
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[3]
CLASSPATH = sys.argv.pop(1)
REFERENCE_PLACEMENTS = [
    ('59001234', 1, 'VLGU1000010'), ('59001234', 2, 'VLGU1000025'),
    ('59001234', 3, 'VLGU1000051'), ('59001242', 1, 'VLGU1000030'),
    ('59001242', 2, 'VLGU1000046'), ('59001242', 3, 'KZNU3000020'),
    ('59001259', 1, 'KZNU3000014'), ('59001259', 2, 'KZNU3000056'),
    ('59002018', 1, 'KZNU3000035'), ('59002018', 2, 'KZNU3000077'),
    ('59002026', 1, 'KZNU3000040'), ('59002026', 2, 'KZNU3000061'),
    ('59002026', 3, 'SBRU2000038'), ('59002034', 1, 'SBRU2000017'),
    ('59002034', 2, 'SBRU2000043'), ('59003016', 1, 'SBRU2000022'),
    ('59003024', 1, 'SBRU2000059'),
]


class DatabaseTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='kt4-', dir=ROOT / 'src/java/out')
        self.addCleanup(temporary.cleanup)
        self.path = Path(temporary.name) / 'test.sqlite'
        self.connection = sqlite3.connect(self.path)
        self.addCleanup(self.connection.close)
        for script in ('schema.sql', 'seed.sql'):
            self.connection.executescript((ROOT / 'db' / script).read_text(encoding='utf-8'))

    def cli(self, command, value, expected=0):
        result = subprocess.run(
            [os.environ.get('KT4_JAVA', 'java'), '-Dfile.encoding=UTF-8', '-cp', CLASSPATH,
             'Main', command, str(self.path), value],
            cwd=ROOT, capture_output=True, encoding='utf-8', timeout=15,
        )
        self.assertEqual(expected, result.returncode, result.stdout + result.stderr)
        return result.stdout + result.stderr

    def plan_id(self, output):
        match = re.search(r'^План сохранен в БД: (\S+)$', output, re.M)
        self.assertIsNotNone(match, output)
        return match.group(1)

    def counts(self):
        return self.connection.execute(
            'SELECT (SELECT count(*) FROM load_plan), (SELECT count(*) FROM placement)'
        ).fetchone()

    def placements(self, plan_id):
        return self.connection.execute('''
            SELECT platform_number, slot_no, container_number
            FROM placement WHERE plan_id = ? ORDER BY platform_number, slot_no
        ''', (plan_id,)).fetchall()

    def test_01_reference_train(self):
        output = self.cli('db', '2041')
        plan_id = self.plan_id(output)
        self.assertEqual(REFERENCE_PLACEMENTS, self.placements(plan_id))
        self.assertEqual((1, 17), self.counts())
        self.assertIn('Проверка данных: 18 контейнеров, ошибок нет', output)
        self.assertIn('24 ДФЭ из 25, заполнение 96,0%', output)
        self.assertIn('Норма 92% выполнена', output)
        self.assertIn('59001242: 40+40 -> 40+20+20', output)
        self.assertIn('59002018: 20+20+20 -> 40+20', output)
        self.assertIn('59003024: 40 -> 20', output)
        self.assertIn('Не вошли в поезд:\n  SBRU2000064', output)
        self.assertEqual([], self.connection.execute('PRAGMA foreign_key_check').fetchall())
        print('T-01: 18 проверено; план=1, размещений=17; 24/25 ДФЭ; 96,0%; 3 перестановки', flush=True)

    def test_02_overweight_container(self):
        output = self.cli('db', '2042', 1)
        self.assertIn('TEST0000001: масса брутто 31.0 т больше допустимой', output)
        self.assertEqual((0, 0), self.counts())
        print('T-02: 31,0 > 30,48 т; код 1; планы=0, размещения=0', flush=True)

    def test_03_empty_container_list(self):
        output = self.cli('db', '2043')
        self.plan_id(output)
        self.assertIn('Проверка данных: 0 контейнеров, ошибок нет', output)
        self.assertIn('0 ДФЭ из 2, заполнение 0,0%', output)
        self.assertIn('Норма 92% не выполнена', output)
        self.assertIn('Перестановка упоров не нужна', output)
        self.assertEqual((1, 0), self.counts())
        print('T-03: 0/2 ДФЭ; 0,0%; упоры без изменений; план=1, размещений=0', flush=True)

    def test_04_train_without_platforms(self):
        self.assertIn('Train has no platforms', self.cli('db', '2044', 1))
        self.assertEqual((0, 0), self.counts())
        print('T-04: Train has no platforms; код 1; планы=0, размещения=0', flush=True)

    def test_05_unknown_train_and_plan(self):
        self.assertIn('Train not found: 2999', self.cli('db', '2999', 1))
        self.assertIn('Plan not found: missing', self.cli('show', 'missing', 1))
        self.assertEqual((0, 0), self.counts())
        print('T-05: поезд 2999 и план missing не найдены; код 1; записи не добавлены', flush=True)

    def test_06_reopen(self):
        plan_id = self.plan_id(self.cli('db', '2041'))
        output = self.cli('show', plan_id)
        self.assertIn(f'Сохраненный план {plan_id}, поезд 2041', output)
        count = 0
        for platform, slot, container in REFERENCE_PLACEMENTS:
            self.assertIn(f'{platform} / {slot}: {container}', output)
            count += 1
        self.assertIn(f'Размещений: {count}', output)
        self.assertEqual((1, 17), self.counts())
        print('T-06: второй JVM-процесс прочитал тот же идентификатор и 17 мест; записи не изменены', flush=True)

    def test_07_rollback_after_second_placement_fails(self):
        containers_before = self.connection.execute('SELECT count(*) FROM container').fetchone()
        self.connection.executescript('''
            CREATE TRIGGER fail_second_slot BEFORE INSERT ON placement
            WHEN NEW.platform_number = '59001234' AND NEW.slot_no = 2
            BEGIN SELECT RAISE(ABORT, 'KT4 forced placement failure'); END;
        ''')
        self.assertIn('KT4 forced placement failure', self.cli('db', '2041', 1))
        self.assertEqual((0, 0), self.counts())
        self.assertEqual(containers_before, self.connection.execute('SELECT count(*) FROM container').fetchone())
        print('T-07: ошибка на втором месте, план и размещения не сохранены', flush=True)

    def test_08_constraints(self):
        connection = self.connection
        self.assertEqual(1, connection.execute('PRAGMA foreign_keys').fetchone()[0])
        with self.assertRaisesRegex(sqlite3.IntegrityError, 'FOREIGN KEY'):
            connection.execute("INSERT INTO train_platform VALUES ('2041', '99999999', 9)")
        with self.assertRaisesRegex(sqlite3.IntegrityError, 'UNIQUE'):
            connection.execute("INSERT INTO train_platform VALUES ('2043', '59003024', 1)")
        with self.assertRaisesRegex(sqlite3.IntegrityError, 'CHECK'):
            connection.execute("UPDATE container SET gross_mass = 0 WHERE number = 'TEST0000001'")
        with self.assertRaisesRegex(sqlite3.IntegrityError, 'CHECK'):
            connection.execute("INSERT INTO request VALUES (2147483648, 1, 'OVER-INT', '2026-10-12')")
        connection.rollback()
        self.assertEqual((31.0,), connection.execute(
            "SELECT gross_mass FROM container WHERE number = 'TEST0000001'"
        ).fetchone())
        print('T-08: неверные FK, номер позиции, нулевая масса и ID вне int отклонены', flush=True)

    def test_09_repeated_plans(self):
        current_minute = datetime.now().replace(second=0, microsecond=0)
        # Существующие записи со старым форматом ID. Запас в одну минуту
        # исключает зависимость сценария от перехода часов на следующую минуту.
        for moment in (current_minute, current_minute + timedelta(minutes=1)):
            self.connection.execute('INSERT INTO load_plan VALUES (?, ?, ?)', (
                moment.strftime('2041-%Y%m%d%H%M'), '2041', moment.strftime('%Y-%m-%dT%H:%M'),
            ))
        self.connection.commit()
        first = self.plan_id(self.cli('db', '2041'))
        second = self.plan_id(self.cli('db', '2041'))
        self.assertNotEqual(first, second)
        self.assertEqual(REFERENCE_PLACEMENTS, self.placements(first))
        self.assertEqual(REFERENCE_PLACEMENTS, self.placements(second))
        self.assertEqual((4, 34), self.counts())
        print('T-09: 2 старых ID и 2 новых; планы=4, размещения=34', flush=True)

    def test_10_exact_limits(self):
        self.connection.executescript('''
            INSERT INTO platform_model VALUES ('TEST-20', 19, 20, 24, 1);
            INSERT INTO platform VALUES ('TEST-P20', 'TEST-20', '20');
            UPDATE train_platform SET platform_number = 'TEST-P20' WHERE train_number = '2043';
            INSERT INTO container VALUES
                ('TEST0000002', 3, '1CC', 24, 'А'),
                ('TEST0000003', 3, '1CC', 10, 'Б');
        ''')
        output = self.cli('db', '2043')
        plan_id = self.plan_id(output)
        self.assertEqual([('TEST-P20', 1, 'TEST0000002')], self.placements(plan_id))
        self.assertIn('1 ДФЭ из 1, заполнение 100,0%', output)
        self.assertIn('Перестановка упоров не нужна', output)
        self.assertIn('Не вошли в поезд:\n  TEST0000003', output)
        print('T-10: ровно 20 футов и 24 т приняты; второй контейнер отклонен; 1/1 ДФЭ', flush=True)


if __name__ == '__main__':
    unittest.main(verbosity=2)
