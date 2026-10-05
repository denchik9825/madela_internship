


def generator(filename):
    with open(filename, mode="r", encoding="UTF-8") as f:
        for line in f:
            yield line.strip()

for i in generator("./input.txt"):
    print(i, end="\n")
