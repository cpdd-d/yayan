let number = 10;
let steps = 0;
while (number > 1) {
    if (number % 2 === 0) {
        number = number - 2;
    } else {
        number = number - 1;
    }
    steps = steps + 1;
}
console.log(number, steps);
