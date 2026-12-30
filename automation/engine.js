// Identical portable JS for both hosts. Include process startup in the elapsed time.
let sum = 0;
for (let i = 0; i < 25000; i++) {
  const row = JSON.parse(JSON.stringify({ id:i, value:(i * 13) % 997 }));
  sum += row.id % 7 === 0 ? row.value : 0;
}
console.log(sum);
