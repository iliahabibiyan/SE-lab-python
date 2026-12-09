// GEN-03: an amount is a whole number of Rial together with its currency.
export function formatMoney(amount: number, currency: string): string {
  return `${new Intl.NumberFormat("en-US").format(amount)} ${currency}`;
}