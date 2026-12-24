def transform(items):
    result = []
    for item in items:
        if item > 2:
            result = result + [item * 2]
        else:
            result = result + [item]
    return result

print(transform([1, 3, 2, 5]))
