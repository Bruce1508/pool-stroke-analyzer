import { describe, expect, it } from "vitest";
import { parse } from "./route";

describe("routes", () => {
  it("reads the list, a drill and the session from the hash", () => {
    expect(parse("")).toEqual({ name: "list" });
    expect(parse("#/")).toEqual({ name: "list" });
    expect(parse("#/drill/side-draw-ladder")).toEqual({ name: "drill", id: "side-draw-ladder" });
    expect(parse("#/session")).toEqual({ name: "session" });
    expect(parse("#/data")).toEqual({ name: "data" });
  });
  it("falls back to the list for anything else", () => {
    for (const h of ["#/drill/", "#/drill/Bad_Id", "#/drill/a/b", "#/sessions", "#drill/x"]) expect(parse(h)).toEqual({ name: "list" });
  });
});
