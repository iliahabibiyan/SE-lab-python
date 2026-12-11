import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { ProblemNotice } from "./ProblemNotice";

describe("ProblemNotice", () => {
  it("shows the code, the text and the message of each wrong field", () => {
    render(
      <ProblemNotice
        problem={{
          code: "VALIDATION_ERROR",
          detail: "Invalid or incomplete input",
          fields: { phone_number: "Phone number is not valid" },
        }}
      />,
    );
    expect(screen.getByRole("alert")).toHaveTextContent("VALIDATION_ERROR: Invalid or incomplete input");
    expect(screen.getByText("phone_number: Phone number is not valid")).toBeInTheDocument();
  });

  it("shows no list when no field is wrong", () => {
    render(<ProblemNotice problem={{ code: "CONFLICT", detail: "National code already exists", fields: {} }} />);
    expect(screen.getByRole("alert")).toHaveTextContent("CONFLICT: National code already exists");
    expect(screen.queryByRole("list")).toBeNull();
  });
});