import "@testing-library/jest-dom/vitest";
import { cleanup } from "@testing-library/react";
import { afterEach } from "vitest";

// Without Vitest globals the library does not clean the page between two tests by itself.
afterEach(cleanup);