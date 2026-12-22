import { describe, expect, it } from "vitest";
import { parse } from "./route";

describe("routes", () => {
  it("reads the list, a drill and the session from the hash", () => {
    expect(parse("")).toEqual({ name: "list" });
    expect(parse("#/")).toEqual({ name: "list" });
    expect(parse("#/drill/side-draw-ladder")).toEqual({ name: "drill", id: "side-draw-ladder" });
    expect(parse("#/session")).toEqual({ name: "session" });
    expect(parse("#/data")).toEqual({ name: "data" });
    expect(parse("#/result/1b9d6bcd-bbfd-4b2d-9b5d-ab8dfbbd4bed")).toEqual({ name: "result", id: "1b9d6bcd-bbfd-4b2d-9b5d-ab8dfbbd4bed" });
  });
  it("falls back to the list for anything else", () => {
    for (const h of ["#/drill/", "#/drill/Bad_Id", "#/drill/a/b", "#/sessions", "#drill/x", "#/result/", "#/result/not-a-uuid", "#/result/1B9D6BCD-BBFD-4B2D-9B5D-AB8DFBBD4BED"]) expect(parse(h)).toEqual({ name: "list" });
  });
});
