import { afterEach, describe, expect, it, vi } from "vitest";

import { ApiError, api, query, readCookie } from "./client";

function respond(status: number, body?: unknown) {
  return vi.fn(
    async () => new Response(body === undefined ? null : JSON.stringify(body), { status }),
  );
}

afterEach(() => {
  document.cookie = "kw_csrf=; expires=Thu, 01 Jan 1970 00:00:00 GMT";
});

describe("api client", () => {
  it("sends the CSRF cookie back as a header on unsafe requests", async () => {
    document.cookie = "kw_csrf=abc123";
    const fetchMock = respond(201, { id: 1 });
    vi.stubGlobal("fetch", fetchMock);
    await api.post("/companies", { name: "Globex" });
    const [url, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe("/api/v1/companies");
    expect(init.credentials).toBe("same-origin");
    expect((init.headers as Record<string, string>)["X-CSRF-Token"]).toBe("abc123");
    expect(init.body).toBe(JSON.stringify({ name: "Globex" }));
  });

  it("does not send the CSRF header on reads", async () => {
    const fetchMock = respond(200, []);
    vi.stubGlobal("fetch", fetchMock);
    await api.get("/stages");
    const init = (fetchMock.mock.calls[0] as unknown as [string, RequestInit])[1];
    expect((init.headers as Record<string, string>)["X-CSRF-Token"]).toBeUndefined();
  });

  it("turns error bodies into ApiError with field messages", async () => {
    vi.stubGlobal(
      "fetch",
      respond(422, {
        error: {
          code: "validation_error",
          message: "Some fields need attention",
          details: [
            { field: "title", message: "Too short" },
            { field: "title", message: "ignored second message" },
          ],
        },
      }),
    );
    const error = await api.get("/deals").catch((e: unknown) => e);
    expect(error).toBeInstanceOf(ApiError);
    expect((error as ApiError).status).toBe(422);
    expect((error as ApiError).code).toBe("validation_error");
    expect((error as ApiError).fieldErrors).toEqual({ title: "Too short" });
  });

  it("returns undefined for 204 and reports network failures", async () => {
    vi.stubGlobal("fetch", respond(204));
    await expect(api.del("/tasks/1")).resolves.toBeUndefined();
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => Promise.reject(new TypeError("offline"))),
    );
    await expect(api.get("/stages")).rejects.toMatchObject({ code: "network", status: 0 });
  });

  it("builds query strings without empty values and reads cookies", () => {
    expect(query({ q: "kopi", owner_id: null, status: "", limit: 5 })).toBe("?q=kopi&limit=5");
    expect(query({})).toBe("");
    document.cookie = "kw_csrf=a=b";
    expect(readCookie("kw_csrf")).toBe("a=b");
  });
});
