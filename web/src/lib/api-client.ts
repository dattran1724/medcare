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
): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`/api${path}`, {
      method: body === undefined ? "GET" : "POST",
      headers:
        body === undefined ? undefined : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
      signal,
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError")
      throw error;
    throw new Error(
      "Không kết nối được máy chủ. Kiểm tra FastAPI đang chạy rồi thử lại.",
    );
  }
  if (!response.ok)
    throw new ApiError(
      response.status,
      response.status === 409
        ? "Hội thoại đã thay đổi. Hãy tải lại trước khi thử tiếp."
        : `Máy chủ chưa xử lý được yêu cầu (HTTP ${response.status}). Hãy thử lại sau.`,
    );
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
