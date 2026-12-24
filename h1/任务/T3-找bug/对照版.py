def sum_to(limit):
    total = 0
    number = 1
    while number < limit:
        total = total + number
        number = number + 1
    return total

print(sum_to(5))
