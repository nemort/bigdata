import sys
import csv


try:
    csv.field_size_limit(sys.maxsize)
except OverflowError:
    csv.field_size_limit(2147483647)

TAG_IDX = 1
VALID_GENRES = {'pop', 'rap', 'rock', 'rb', 'country', 'misc'}

def mapper():

    reader = csv.reader(sys.stdin)

    for row in reader:
        try:
            # Проверка на корректность строки
            if len(row) <= TAG_IDX:
                continue

            # Получаем жанр
            raw_tag = row[TAG_IDX]
            if not raw_tag:
                continue

            tag = raw_tag.strip().lower()

            # Фильтрация заголовка и мусора
            if tag == 'tag' or tag not in VALID_GENRES:
                continue

            # Вывод пары Key-Value
            print(f"{tag}\t1")

        except Exception:
            # Игнорируем строки, которые вызывают ошибки (битые данные)
            continue

if __name__ == "__main__":
    mapper()
