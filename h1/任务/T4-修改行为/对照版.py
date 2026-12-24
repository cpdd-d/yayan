def fee(hours):
    if hours <= 2:
        return 10
    return 10 + (hours - 2) * 5

print(fee(4))
