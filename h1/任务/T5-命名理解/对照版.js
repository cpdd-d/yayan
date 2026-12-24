function inspect(responseMs, retryCount) {
    if (responseMs > 3000) {
        return "逾时";
    }
    if (retryCount >= 3) {
        return "告警";
    }
    return "正常";
}

console.log(inspect(1200, 1));
console.log(inspect(3500, 0));
console.log(inspect(800, 3));
