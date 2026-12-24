def compute(numbers):
    total = 0
    for number in numbers:
        if number % 2 == 0:
            total = total + number * number
    return total

print(compute([1, 2, 3, 4]))
