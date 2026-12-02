import { describe, it, expect } from "vitest";
import { formatINR, formatINR2 } from "../src/lib/format";

describe("formatINR", () => {
  it("formats 440000 in Indian numbering", () => {
    expect(formatINR(440000)).toBe("₹4,40,000");
  });
  it("formats 1460000 as 14,60,000", () => {
    expect(formatINR(1460000)).toBe("₹14,60,000");
  });
  it("formats small amounts", () => {
    expect(formatINR(500)).toBe("₹500");
  });
  it("formats zero", () => {
    expect(formatINR(0)).toBe("₹0");
  });
});

describe("formatINR2", () => {
  it("keeps 2 decimals in Indian numbering", () => {
    expect(formatINR2(613605.08)).toBe("₹6,13,605.08");
  });
});
