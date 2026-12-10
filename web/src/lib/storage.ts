/** Demo-only state survives reloads in this tab. */
export function readSession<T>(key: string, fallback: T): T {
  try {
    const value = sessionStorage.getItem(`medcare:v1:${key}`);
    return value ? (JSON.parse(value) as T) : fallback;
  } catch {
    return fallback;
  }
}

export function writeSession(key: string, value: unknown) {
  try {
    sessionStorage.setItem(`medcare:v1:${key}`, JSON.stringify(value));
  } catch {
    throw new Error(
      "Trình duyệt không lưu được dữ liệu. Hãy cho phép lưu trữ và thử lại.",
    );
  }
}
