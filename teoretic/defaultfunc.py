from functools import reduce
print((lambda x,y: x+y)(5,6))

lambda_func = lambda x,y: x+y

seq = (1,2,3,4,5,6)
seq2 = (7,8,9,10,11,12)
res = map(lambda_func,seq,seq2)
print(list(res))

is_even = lambda x: x % 2 == 0
seq = (1, 2, 3, 4, 5, 6, 7, 8, 9)
filtered = filter(is_even, seq)
print(list(filtered))

sentences = ["Варкалось.",
            "Хливкие шорьки пырялись по наве, и",
            "хрюкотали зелюки, как мюмзики в мове."]
wsum = lambda aсс, sentence: aсс + len(sentence.split())
number_of_words = reduce(wsum, sentences, 0)
print(number_of_words)

from itertools import combinations
from functools import partial

def is_divisible_by(divisor: int, number_pair: tuple[int, int]) -> bool:
    # Проверяем, делится ли сумма чисел в паре на делитесь
    return sum(number_pair) % divisor == 0

numbers = [1, 2, 3, 4, 5]
all_pairs = combinations(numbers, 2)  # Лениво генерируем пары

# Замораживаем делитель 2 в нашей функции фильтрации
filter_by_even_sum = partial(is_divisible_by, 2)

# Используем встроенный фильтр (он тоже ленивый!)
valid_pairs = filter(filter_by_even_sum, all_pairs)

print(list(valid_pairs))  # [(1, 3), (1, 5), (2, 4), (3, 5)]