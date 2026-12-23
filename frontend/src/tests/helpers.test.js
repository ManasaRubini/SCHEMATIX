import { describe, it, expect } from "vitest";
import { validateEmail, getInitials, extractErrorMessage } from "../utils/helpers";

describe("Frontend utility helpers", () => {
  it("validates email addresses accurately", () => {
    expect(validateEmail("dev@schematix.ai")).toBe(true);
    expect(validateEmail("not-an-email")).toBe(false);
    expect(validateEmail("")).toBe(false);
  });

  it("computes user initials safely", () => {
    expect(getInitials("Alice Morgan")).toBe("AM");
    expect(getInitials("Manasa")).toBe("MA");
    expect(getInitials("")).toBe("U");
  });

  it("extracts readable API error messages", () => {
    expect(extractErrorMessage({ response: { data: { detail: "Invalid email or password." } } })).toBe(
      "Invalid email or password."
    );
    expect(
      extractErrorMessage({
        response: {
          data: {
            detail: "Validation failed.",
            errors: [{ field: "email", message: "value is not a valid email address" }],
          },
        },
      })
    ).toContain("email:");
    expect(extractErrorMessage({ message: "Network Error" })).toContain("Unable to reach the server");
  });
});
