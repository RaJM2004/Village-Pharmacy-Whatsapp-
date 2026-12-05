import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import App from "../App";
import { StatusBadge } from "../components/common/StatusBadge";
import { formatCurrency } from "../utils/format";

describe("Village One Frontend", () => {
  it("renders sign in screen for unauthenticated visitors", () => {
    render(<App />);
    expect(screen.getByText("Village One")).toBeDefined();
    expect(screen.getByText("Sign In")).toBeDefined();
  });

  it("renders status badges and formats INR currency", () => {
    render(<StatusBadge status="Approved" />);
    expect(screen.getByText("Approved")).toBeDefined();
    expect(formatCurrency(150)).toContain("150");
  });
});
