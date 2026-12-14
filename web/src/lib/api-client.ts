export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

export async function api<T>(
  path: string,
  body?: unknown,
  signal?: AbortSignal,
  method: "GET" | "POST" | "PUT" = body === undefined ? "GET" : "POST",
): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`/api${path}`, {
      method,
      headers:
        body === undefined ? undefined : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
      credentials: "same-origin",
      cache: "no-store",
      signal,
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError")
      throw error;
    throw new Error(
      "Không kết nối được máy chủ. Kiểm tra FastAPI đang chạy rồi thử lại.",
    );
  }
  if (!response.ok) {
    if (
      ["/auth/", "/appointments", "/admin/clinic", "/research/"].some(
        (prefix) => path.startsWith(prefix),
      )
    ) {
      const data = await response.json().catch(() => null);
      throw new ApiError(
        response.status,
        typeof data?.detail === "string"
          ? data.detail
          : "Máy chủ chưa xử lý được yêu cầu. Kiểm tra lại thông tin đã nhập.",
      );
    }
    throw new ApiError(
      response.status,
      response.status === 409
        ? "Hội thoại đã thay đổi. Hãy tải lại trước khi thử tiếp."
        : `Máy chủ chưa xử lý được yêu cầu (HTTP ${response.status}). Hãy thử lại sau.`,
    );
  }
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

export const money = (value: number) =>
  new Intl.NumberFormat("vi-VN", {
    style: "currency",
    currency: "VND",
    maximumFractionDigits: 0,
  }).format(value);
export const dateLabel = (value: string) =>
  new Intl.DateTimeFormat("vi-VN", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
  }).format(new Date(`${value}T12:00:00`));
