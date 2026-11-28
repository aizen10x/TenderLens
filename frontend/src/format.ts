export function inr(n: number | null): string {
  if (n === null) return '-';
  return '₹' + n.toLocaleString('en-IN');
}