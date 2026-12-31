const MM_PER_CM = 10;
const MM_PER_FOOT = 304.8;
const GRAMS_PER_KG = 1000;
const PAISE_PER_RUPEE = 100;

export function kgToGrams(kg: number): number {
  if (!Number.isFinite(kg) || kg < 0) {
    throw new RangeError("Weight in kg must be a non-negative finite number");
  }
  return Math.round(kg * GRAMS_PER_KG);
}

export function gramsToKg(grams: number): number {
  return grams / GRAMS_PER_KG;
}

export function cmToMm(cm: number): number {
  if (!Number.isFinite(cm) || cm < 0) {
    throw new RangeError("Length in cm must be a non-negative finite number");
  }
  return Math.round(cm * MM_PER_CM);
}

export function ftToMm(feet: number): number {
  if (!Number.isFinite(feet) || feet < 0) {
    throw new RangeError("Length in feet must be a non-negative finite number");
  }
  return Math.round(feet * MM_PER_FOOT);
}

export function mmToCm(mm: number): number {
  return Number((mm / MM_PER_CM).toFixed(1));
}

export function rupeesToPaise(rupees: number): number {
  if (!Number.isFinite(rupees) || rupees < 0) {
    throw new RangeError("Amount in rupees must be a non-negative finite number");
  }
  return Math.round(rupees * PAISE_PER_RUPEE);
}

export function paiseToInr(paise: number): string {
  const rupees = paise / PAISE_PER_RUPEE;
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: rupees % 1 === 0 ? 0 : 2,
  }).format(rupees);
}

export function secondsUntilUtc(isoUtcTimestamp: string, nowMs = Date.now()): number {
  const targetMs = Date.parse(isoUtcTimestamp);
  if (Number.isNaN(targetMs)) {
    return 0;
  }
  return Math.max(0, Math.floor((targetMs - nowMs) / 1000));
}

export function formatIstDateTime(isoUtcTimestamp: string): string {
  const date = new Date(isoUtcTimestamp);
  if (Number.isNaN(date.getTime())) {
    return "--";
  }
  return new Intl.DateTimeFormat("en-IN", {
    timeZone: "Asia/Kolkata",
    day: "2-digit",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
    hour12: true,
  }).format(date);
}
