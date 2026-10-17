import { describe, expect, it } from "vitest";

import { errorCode, errorMessage } from "@/lib/api/client";

describe("errorMessage", () => {
  it("passes the backend's student-facing message through", () => {
    const error = { error: { code: "invalid_credentials", message: "Email or password is incorrect." } };
    expect(errorMessage(error)).toBe("Email or password is incorrect.");
    expect(errorCode(error)).toBe("invalid_credentials");
  });

  it("names the field a validation error is about instead of 'Request validation failed'", () => {
    const error = {
      error: {
        code: "validation_error",
        message: "Request validation failed",
        details: [{ loc: ["body", "email"], msg: "value is not a valid email address: An email address must have an @-sign.", type: "value_error" }],
      },
    };
    expect(errorMessage(error)).toBe("Check the email: value is not a valid email address: An email address must have an @-sign.");
  });

  it("uses the form's label for the field and strips pydantic's prefix", () => {
    const error = {
      error: {
        code: "validation_error",
        details: [{ loc: ["body", "display_name"], msg: "Value error, Name can't be blank" }],
      },
    };
    expect(errorMessage(error)).toBe("Check the name: name can't be blank.");
    const other = { error: { code: "validation_error", details: [{ loc: ["body", "exam_date"], msg: "Input should be a valid date" }] } };
    expect(errorMessage(other)).toBe("Check the exam date: input should be a valid date.");
  });

  it("falls back to plain words when there are no details or no body", () => {
    expect(errorMessage({ error: { code: "validation_error" } })).toBe(
      "Some of the details aren't valid. Check the form and try again.",
    );
    expect(errorMessage(undefined)).toBe("Something went wrong. Please try again.");
  });
});
