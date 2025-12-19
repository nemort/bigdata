import sys
from collections import Counter

def reducer():
    counter = Counter()
    
    for line in sys.stdin:
        try:
            genre, count = line.strip().split("\t", 1)
            counter[genre] += int(count)
        except ValueError:
            continue

    # Сортировка по убыванию (как в вашем Pandas примере)
    for genre, total in sorted(counter.items(), key=lambda x: x[1], reverse=True):
        print(f"{genre}\t{total}")

if __name__ == "__main__":
    reducer()
